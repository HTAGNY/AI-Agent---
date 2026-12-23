"""Le harness : workflow explicite LangGraph.

garde_fous -> analyser -> verifier -> executer -> repondre
     |            |           |
     +------------+-----------+---> repondre   (refus, hors sujet, clarification)
"""
import json
import time
from pathlib import Path
from typing import Optional, TypedDict
import re
from langgraph.graph import END, StateGraph

from orientation.guardrails.regles import verifier_entree, verifier_sortie
from orientation.llm.client import analyser
from orientation.schemas import Analyse, ProfilEtudiant, ResultatSkill
from orientation.services import profil as service_profil
from orientation.services.conversation import completer_reponse_courte
from orientation.services import memoire as service_memoire
from orientation.services import preferences as service_preferences
from orientation.skills.base import Contexte
from orientation.skills.registre import SKILLS
from orientation.tools.outils import creer_registre
from orientation.tools.registre import ToolError

REGISTRE = creer_registre()
TRACES = Path(__file__).resolve().parents[3] / "traces"


class Etat(TypedDict, total=False):
    session: str
    message: str
    profil: dict
    skill: Optional[str]
    resultat: dict
    suite: str            # nom du prochain nœud, décidé par chaque nœud
    trace: list
    attente: Optional[dict]
    memoire: dict             # derniers résultats + action en attente d'accord


def noeud_garde_fous(etat: Etat) -> dict:
    refus = verifier_entree(etat["message"])
    etat["trace"].append({"type": "noeud", "nom": "garde_fous", "refus": bool(refus)})
    if refus:
        return {"resultat": ResultatSkill(statut="abstention", texte=refus).model_dump(), "suite": "repondre"}
    return {"suite": "approbation"}


OUI = r"^\s*(oui|ok|d'accord|vas-y|je confirme|confirme|yes)\b"
NON = r"^\s*(non|annule|pas maintenant|stop|no)\b"


def noeud_approbation(etat: Etat) -> dict:
    """Human-in-the-loop : l'action en attente n'est exécutée qu'après un « oui » explicite."""
    action = etat["memoire"].get("action_en_attente")
    if not action:
        return {"suite": "analyser"}
    memoire = {**etat["memoire"], "action_en_attente": None}   # une réponse consomme l'action
    message = etat["message"].lower()
    decision = "oui" if re.search(OUI, message) else "non" if re.search(NON, message) else "autre"
    etat["trace"].append({"type": "decision", "nom": "approbation", "reponse": decision, "outil": action["outil"]})
    if decision == "autre":   # l'étudiant parle d'autre chose : on n'exécute rien
        return {"memoire": memoire, "suite": "analyser"}
    if decision == "non":
        texte = "D'accord, je n'enregistre rien."
    else:
        try:
            total = REGISTRE.appeler(action["outil"], action["args"], [action["outil"]], etat["trace"], approuve=True)
            texte = f"C'est enregistré ✅ Tu as maintenant {total} formation(s) dans ton suivi."
        except ToolError as e:
            texte = f"Je n'ai pas pu enregistrer ({e})."
    return {"memoire": memoire, "skill": "suivi", "suite": "repondre",
            "resultat": ResultatSkill(statut="reponse", texte=texte).model_dump()}



def noeud_analyser(etat: Etat) -> dict:
    etat["trace"].append({"type": "noeud", "nom": "analyser"})
    attente = etat.get("attente")
    analyse = analyser(etat["message"], etat["trace"], attente["question"] if attente else None,
                        profil=ProfilEtudiant(**etat["profil"]),
                        historique=etat["memoire"].get("historique", []),
                        memoire_durable=etat["memoire"].get("faits_durables", {}),
                        preferences=service_preferences.charger(etat["session"]))
    if analyse is None and attente:
        # Même si Ollama renvoie un JSON invalide, une réponse courte à une question
        # connue est traitée par le parseur déterministe ci-dessous.
        analyse = Analyse(skill=attente["skill"], profil=ProfilEtudiant())
        etat["trace"].append({"type": "decision", "nom": "fallback_clarification", "skill": attente["skill"]})
    if analyse is None:
        return {"resultat": ResultatSkill(statut="clarification", texte=(
            "Je n'ai pas bien compris. Tu cherches des formations, des infos sur un métier, ou des aides financières ?"
        )).model_dump(), "suite": "repondre"}
    profil = ProfilEtudiant(**etat["profil"]).fusionner(analyse.profil)
    profil = completer_reponse_courte(etat["message"], attente, profil)
    if attente:
        # Une réponse à une clarification appartient au Skill en attente, même si le LLM
        # classe un mot isolé comme hors sujet. Le choix est déterministe et tracé.
        etat["trace"].append({"type": "decision", "nom": "reponse_a_la_question",
                              "skill": attente["skill"], "domaine": profil.centres_interet})
        analyse.skill = attente["skill"]
    if analyse.skill == "hors_sujet":
        return {"profil": profil.model_dump(), "skill": None, "suite": "repondre",
                "resultat": ResultatSkill(statut="abstention", texte=(
                    "Je suis spécialisé dans l'orientation, les métiers et les aides aux études.")).model_dump()}
    return {"profil": profil.model_dump(), "skill": analyse.skill, "suite": "verifier"}


def _contexte(etat: Etat, skill) -> Contexte:
    def appeler_outil(nom, args):
        return REGISTRE.appeler(nom, args, skill.outils_autorises, etat["trace"])
    return Contexte(etat["message"], ProfilEtudiant(**etat["profil"]), appeler_outil, etat["trace"],
                    session=etat["session"], derniers_resultats=etat["memoire"]["derniers_resultats"],
                    historique=etat["memoire"].get("historique", []),
                    memoire_durable=etat["memoire"].get("faits_durables", {}),
                    preferences=service_preferences.charger(etat["session"]))

def noeud_verifier(etat: Etat) -> dict:
    skill = SKILLS[etat["skill"]]
    question = skill.precondition(_contexte(etat, skill))
    etat["trace"].append({"type": "noeud", "nom": "verifier", "skill": skill.nom, "question": question})
    if question:
        return {"resultat": ResultatSkill(statut="clarification", texte=question).model_dump(), "suite": "repondre"}
    return {"suite": "executer"}


def noeud_executer(etat: Etat) -> dict:
    skill = SKILLS[etat["skill"]]
    etat["trace"].append({"type": "noeud", "nom": "executer", "skill": skill.nom})
    try:
        resultat = skill.executer(_contexte(etat, skill))
    except ToolError as e:   # panne d'outil : on le dit, on n'invente pas
        resultat = ResultatSkill(statut="erreur", texte=f"Un de mes outils ne répond pas ({e}). Réessaie dans un instant.")
    if verifier_sortie(resultat.texte):
        etat["trace"].append({"type": "garde_fou_sortie", "probleme": "promesse"})
        resultat.texte += "\n\n⚠️ Rien n'est garanti : la décision finale appartient à l'organisme."
    return {"resultat": resultat.model_dump(), "suite": "repondre"}


def noeud_repondre(etat: Etat) -> dict:
    etat["trace"].append({"type": "noeud", "nom": "repondre", "statut": etat["resultat"]["statut"]})
    return {}


def construire_graphe():
    g = StateGraph(Etat)
    for nom, fn in [("garde_fous", noeud_garde_fous), ("approbation", noeud_approbation), ("analyser", noeud_analyser),
                    ("verifier", noeud_verifier), ("executer", noeud_executer), ("repondre", noeud_repondre)]:
        g.add_node(nom, fn)
    g.set_entry_point("garde_fous")
    for nom in ["garde_fous", "approbation", "analyser", "verifier", "executer"]:
        g.add_conditional_edges(nom, lambda e: e["suite"])
    g.add_edge("repondre", END)
    return g.compile()


GRAPHE = construire_graphe()


def traiter(session: str, message: str) -> dict:
    """Point d'entrée unique : utilisé par la CLI, Streamlit et l'évaluation."""
    etat = {"session": session, "message": message, "trace": [],
            "profil": service_profil.charger(session).model_dump(),
            "attente": service_profil.charger_attente(session),
            "memoire": service_profil.charger_memoire(session)}
    mem = service_memoire.charger_faits(session)
    etat["memoire"]["historique"] = service_memoire.historique(session, limite=24)
    # Migration douce de l'historique JSON des versions antérieures vers SQLite.
    if not etat["memoire"]["historique"] and etat["memoire"].get("historique"):
        for tour in etat["memoire"]["historique"]:
            if tour.get("role") in {"user", "assistant"}:
                service_memoire.ajouter_tour(session, tour["role"], tour.get("content", ""))
        etat["memoire"]["historique"] = service_memoire.historique(session, limite=24)
    etat["memoire"]["faits_durables"] = mem["facts"]
    t0 = time.time()
    final = GRAPHE.invoke(etat, config={"recursion_limit": 10})   # limite d'étapes du graphe
    service_profil.sauvegarder(session, ProfilEtudiant(**final["profil"]))
    r = final["resultat"]   # on retient la question posée, pour comprendre la prochaine réponse
    memoire = final["memoire"]
    if r["ids"]:
        memoire["derniers_resultats"] = r["ids"]
    # Conserve un historique court pour les questions de suivi et les changements de sujet liés.
    # Ne pas conserver une entrée bloquée par les garde-fous (risque de données sensibles).
    if not verifier_entree(message):
        service_memoire.ajouter_tour(session, "user", message)
    service_memoire.ajouter_tour(session, "assistant", r["texte"])
    historique = service_memoire.historique(session, limite=24)
    memoire["historique"] = historique
    faits_existants = service_memoire.charger_faits(session)["facts"]
    # Le transcript local assure la continuité conversationnelle. On ne duplique pas
    # automatiquement chaque message dans une mémoire de faits durable.
    faits = {"profil": final["profil"],
             "preferences": service_preferences.charger(session),
             "derniers_resultats": memoire.get("derniers_resultats", [])}
    service_memoire.sauvegarder_faits(session, faits,
        summary="Profil, préférences et informations communiquées conservés; transcript complet disponible en base locale.")
    if r["action"]:      # une action proposée attend l'accord de l'étudiant
        memoire["action_en_attente"] = r["action"]
    service_profil.sauvegarder_memoire(session, memoire)
    service_profil.sauvegarder_attente(session, {"skill": final.get("skill"), "question": r["texte"]}
                                       if r["statut"] == "clarification" and final.get("skill") else None)
    final["trace"].append({"type": "fin", "duree_s": round(time.time() - t0, 2)})
    TRACES.mkdir(exist_ok=True)
    with (TRACES / f"{session}.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"message": message, "trace": final["trace"]}, ensure_ascii=False, default=str) + "\n")
    return final