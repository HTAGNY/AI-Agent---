"""Agent : les nœuds du workflow décrit dans `graphe.py`.

Chaque nœud reçoit l'état et renvoie seulement ce qu'il change.
Un journal et un budget d'outils par demande.
"""
import re
from collections.abc import Callable, Iterable
from datetime import date
from pathlib import Path
from typing import Any, get_args

from pydantic import BaseModel

from premierpas.aides.situation import QUESTIONS_AIDE, lire_reponse, ne_sait_pas
from premierpas.connaissances.recherche import Recherche
from premierpas.contrats import Attente, ReponseSkill, SkillName, Source
from premierpas.graphe import FIN, LANGGRAPH, Etat, compiler
from premierpas.guardrails import contient_donnee_sensible, normaliser
from premierpas.llm import ClientLLM
from premierpas.outils import creer_registre
from premierpas.outils.emploi import Commune
from premierpas.outils.executeur import Executeur
from premierpas.outils.export import DOSSIER_EXPORTS
from premierpas.profil import QUESTIONS, Profil, champs_manquants, fusionner
from premierpas.routeur import DONNEE_SENSIBLE, Destination, lire_champ, router
from premierpas.skills.analyser_cv import QUESTIONS_CV, demander, poursuivre_cv
from premierpas.skills.explorer_emploi import choisir_commune, explorer_emploi
from premierpas.skills.info_demarche import info_demarche
from premierpas.skills.plan_action import PROPOSITION, plan_action, repondre_export
from premierpas.skills.verifier_aide import CHOIX, poursuivre, verifier_aide
from premierpas.traces import Journal
from premierpas.web import Web

ANNULE = "D'accord, on arrête là. Que puis-je faire d'autre pour toi ?"
MOTS_REPONSE_COURTE = 6  # au-delà, un message incompris est traité comme une nouvelle demande
QUESTIONS_SUIVIES = ("explorer_emploi", "analyser_cv", "plan_action")  # skills qui complètent le profil par des questions


class ReponseAgent(BaseModel):
    destination: Destination
    texte: str
    sources: list[Source] = []
    profil: Profil
    attente: Attente | None = None  # à renvoyer avec le message suivant
    trace_id: str


class Agent:
    def __init__(self, client: ClientLLM, recherche: Recherche, web: Web | None = None,
                 aujourd_hui: Callable[[], date] = date.today, dossier_exports: Path = DOSSIER_EXPORTS,
                 langgraph: bool = LANGGRAPH):
        self._client = client
        self._registre = creer_registre(recherche, web, dossier_exports)
        self._aujourd_hui = aujourd_hui
        skills = {"info_demarche": self._info_demarche, "verifier_aide": self._verifier_aide,
                  "explorer_emploi": self._explorer_emploi, "analyser_cv": self._analyser_cv,
                  "plan_action": self._plan_action}
        noeuds = {"reprise": self._reprise, "routage": self._routage, "message_direct": self._message_direct,
                  "demander_info": self._demander_info, **skills, "conclusion": self._conclusion}
        suites = dict.fromkeys(["message_direct", "demander_info", *skills], "conclusion") | {
            "reprise": (self._apres_reprise, ("conclusion", "routage", *QUESTIONS_SUIVIES, "demander_info")),
            "routage": (self._apres_routage, ("message_direct", "demander_info", *get_args(SkillName))),
            "conclusion": FIN,
        }
        self._lancer = compiler(noeuds, suites, "reprise", langgraph)

    def repondre(self, message: str, profil: Profil = Profil(), attente: Attente | None = None,
                 journal: Journal | None = None) -> ReponseAgent:
        journal = journal or Journal()
        etat = self._lancer({"message": message, "profil": profil, "attente": attente,
                             "journal": journal, "reponse": None})
        r = etat["reponse"]
        return ReponseAgent(destination=etat["destination"], texte=r.texte, sources=r.sources,
                            profil=etat["profil"], attente=r.attente, trace_id=journal.trace_id)

    def _executeur(self, skill: SkillName, etat: Etat, approbations: Iterable[str] = ()) -> Executeur:
        return Executeur(self._registre, skill, etat["journal"], approbations)

    # --- Reprise : le message répond-il à la question en cours ? ---------------

    def _reprise(self, etat: Etat) -> dict[str, Any]:
        attente, message = etat.get("attente"), etat["message"]
        if attente is None:
            return {}
        if contient_donnee_sensible(message):
            return {"destination": "donnee_sensible",
                    "reponse": ReponseSkill(statut="question", texte=DONNEE_SENSIBLE, attente=attente)}
        if re.fullmatch(r"(?:stop|annule[rz]?|laisse tomber|arrete[rz]?)\W*", normaliser(message).strip()):
            return {"destination": attente.skill, "reponse": ReponseSkill(statut="repondu", texte=ANNULE)}
        suite = self._lire_reponse_en_cours(attente, etat)
        if suite is not None:
            return {"destination": attente.skill} | suite
        if attente.relance or "?" in message or len(message.split()) > MOTS_REPONSE_COURTE or attente.champ == "commune":
            return {"attente": None}  # une nouvelle demande : elle ira au routage
        question = (PROPOSITION if attente.champ == "export" else CHOIX if attente.champ == "aide"
                    else (QUESTIONS_AIDE if attente.skill == "verifier_aide" else QUESTIONS | QUESTIONS_CV)[attente.champ])
        return {"destination": attente.skill, "reponse": ReponseSkill(
            statut="question", texte=f"Je n'ai pas compris ta réponse. {question}",
            attente=attente.model_copy(update={"relance": True}))}

    def _lire_reponse_en_cours(self, attente: Attente, etat: Etat) -> dict[str, Any] | None:
        """Ce que la réponse change dans l'état ; None si elle n'est pas comprise."""
        message, profil = etat["message"], etat["profil"]
        if attente.champ == "export":
            executeur = self._executeur("plan_action", etat, [attente.faits["demande_id"]])
            reponse = repondre_export(message, attente, executeur)
            return reponse and {"reponse": reponse}
        if attente.champ == "commune":
            choix = choisir_commune(message, attente.faits["candidats"])
            return choix and {"reponse": self._chercher_emploi(etat, Commune(**choix))}
        if attente.champ in QUESTIONS_CV:
            reponse = poursuivre_cv(message, attente, profil.metier_vise or "", self._executeur("analyser_cv", etat),
                                    self._client, etat["journal"])
            return reponse and {"reponse": reponse}
        if attente.skill == "verifier_aide":
            reponse = poursuivre(message, attente, profil.age, self._executeur("verifier_aide", etat),
                                 self._client, etat["journal"])
            if reponse and attente.champ == "age" and (age := lire_reponse("age", message)):
                profil = fusionner(profil, Profil(age=age))  # l'âge resservira pour d'autres aides
            return reponse and {"reponse": reponse, "profil": profil}
        # Une information du profil : on la range, puis la skill reprend.
        if attente.skill == "plan_action" and ne_sait_pas(message):
            return {"attente": attente.model_copy(update={"inconnus": [*attente.inconnus, attente.champ]})}
        valeur = lire_champ(attente.champ, message)
        return None if valeur is None else {"profil": fusionner(profil, Profil(**{attente.champ: valeur}))}

    @staticmethod
    def _manquants(etat: Etat) -> list[str]:
        """Champs à demander, sauf ceux que la personne ne connaît pas."""
        inconnus = etat["attente"].inconnus if etat.get("attente") else []
        return [c for c in champs_manquants(etat["destination"], etat["profil"]) if c not in inconnus]

    def _apres_reprise(self, etat: Etat) -> str:
        if etat.get("reponse"):
            return "conclusion"
        if etat.get("attente") is None:
            return "routage"
        return "demander_info" if self._manquants(etat) else etat["destination"]

    # --- Routage ----------------------------------------------------------------

    def _routage(self, etat: Etat) -> dict[str, Any]:
        decision = router(etat["message"], self._client, etat["profil"])
        # Le message n'est pas journalisé : il peut contenir des informations personnelles.
        etat["journal"].noter("routage", destination=decision.destination, origine=decision.origine,
                              champs_connus=sorted(decision.profil.model_dump(exclude_none=True)),
                              nb_alertes=len(decision.alertes))
        return {"decision": decision, "destination": decision.destination, "profil": decision.profil}

    @staticmethod
    def _apres_routage(etat: Etat) -> str:
        decision = etat["decision"]
        if decision.message_agent is None:
            return decision.destination
        return "demander_info" if decision.destination in QUESTIONS_SUIVIES else "message_direct"

    @staticmethod
    def _message_direct(etat: Etat) -> dict[str, Any]:
        return {"reponse": ReponseSkill(statut="repondu", texte=etat["decision"].message_agent)}

    def _demander_info(self, etat: Etat) -> dict[str, Any]:
        champ = self._manquants(etat)[0]
        inconnus = etat["attente"].inconnus if etat.get("attente") else []
        return {"reponse": ReponseSkill(statut="question", texte=QUESTIONS[champ], attente=Attente(
            skill=etat["destination"], champ=champ, inconnus=inconnus))}

    # --- Skills -----------------------------------------------------------------

    def _info_demarche(self, etat: Etat) -> dict[str, Any]:
        return {"reponse": info_demarche(etat["message"], self._executeur("info_demarche", etat),
                                         self._client, etat["journal"])}

    def _verifier_aide(self, etat: Etat) -> dict[str, Any]:
        return {"reponse": verifier_aide(etat["message"], etat["profil"].age, self._executeur("verifier_aide", etat),
                                         self._client, etat["journal"])}

    def _chercher_emploi(self, etat: Etat, commune: Commune | None = None) -> ReponseSkill:
        profil = etat["profil"]
        return explorer_emploi(profil.metier_vise or "", profil.ville or "",
                               self._executeur("explorer_emploi", etat), etat["journal"], commune)

    def _explorer_emploi(self, etat: Etat) -> dict[str, Any]:
        return {"reponse": self._chercher_emploi(etat)}

    @staticmethod
    def _analyser_cv(etat: Etat) -> dict[str, Any]:
        return {"reponse": demander("cv")}

    def _plan_action(self, etat: Etat) -> dict[str, Any]:
        return {"reponse": plan_action(etat["profil"], f"{self._aujourd_hui():%Y-%m}",
                                       self._executeur("plan_action", etat), etat["journal"])}

    @staticmethod
    def _conclusion(etat: Etat) -> dict[str, Any]:
        r = etat["reponse"]
        etat["journal"].noter("reponse", statut=r.statut, sources=[s.url for s in r.sources])
        return {}
