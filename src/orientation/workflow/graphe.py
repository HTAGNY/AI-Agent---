"""Le harness : workflow explicite, exécuté par une boucle locale bornée (WorkflowLocal).

garde_fous -> approbation -> analyser -> verifier -> executer -> repondre
     |              |            |           |
     +--------------+------------+-----------+---> repondre   (refus, accord, hors sujet, clarification)

Dans `analyser`, le LLM propose un skill et un profil ; le CODE corrige ensuite ce qui est écrit
en toutes lettres dans le message (domaine, niveau, demande d'enregistrement). Chaque correction
est tracée, pour pouvoir compter combien de fois le code a rattrapé le modèle.
"""
import json
import re
import time
from pathlib import Path
from typing import Optional, TypedDict, get_args


from orientation.guardrails.regles import verifier_entree, verifier_sortie
from orientation.knowledge.catalogue import normaliser
from orientation.llm.client import analyser
from orientation.schemas import Analyse, Domaine, ProfilEtudiant, ResultatSkill
from orientation.services import profil as service_profil
from orientation.services.conversation import (completer_reponse_courte, extraire_contexte_etudiant, intention_evidente)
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



# ------------------------------------------------------------------------------------------
# Filets de sécurité : ce qui est écrit en toutes lettres dans le message fait foi
# ------------------------------------------------------------------------------------------
def domaines_cites(message: str) -> list[str]:
    """Domaines écrits en toutes lettres dans le message (si le LLM les oublie)."""
    m = normaliser(message)
    trouves = [d for d in get_args(Domaine) if re.search(rf"\b{d}\b", m)]
    # « j'ai droit à une aide » ne parle pas du domaine juridique
    if "droit" in trouves and re.search(
            r"\b(ai|as|a|avoir|ont)\s+droit\b|\bdroit\s+(a|aux)\s+(une?|des|la|le|l|ce|cette|ces|aucune?)\b", m):
        trouves.remove("droit")
    return trouves


ANNEE = r"(1|1re|1ere|premiere|2|2e|2eme|deuxieme|3|3e|3eme|troisieme)"
NUMERO = {"1": 1, "1re": 1, "1ere": 1, "premiere": 1, "2": 2, "2e": 2, "2eme": 2, "deuxieme": 2,
          "3": 3, "3e": 3, "3eme": 3, "troisieme": 3}


def niveau_cite(message: str) -> str | None:
    """Niveau d'études écrit en toutes lettres (le texte fait foi face à l'interprétation du LLM).

    Post-bac : l'année EN COURS donne le niveau (L3, 3e année de BUT -> bac+3 ; M1 -> bac+4).
    """
    m = normaliser(message)
    if re.search(r"\bterminale\b", m):
        if re.search(r"\b(bac pro|professionnelle)\b", m):
            return "terminale_pro"
        if re.search(r"\b(stmg|sti2d|st2s|stl|std2a|techno|technologique)\b", m):
            return "terminale_techno"
        return "terminale_generale"   # cas le plus fréquent si rien n'est précisé
    if mo := re.search(r"\b(l|m)([1-3])\b", m):                                   # L1, L2, L3, M1, M2
        return f"bac+{int(mo.group(2)) + (3 if mo.group(1) == 'm' else 0)}"
    if mo := re.search(r"\b(licence|master)\s+([1-3])\b", m):                    # licence 3, master 1
        return f"bac+{int(mo.group(2)) + (3 if mo.group(1) == 'master' else 0)}"
    if mo := re.search(rf"\b{ANNEE}\s+annee\s+(de |d |en )?(but|bts|licence|master)\b", m):   # 3e année de BUT
        return f"bac+{NUMERO[mo.group(1)] + (3 if mo.group(3) == 'master' else 0)}"
    if mo := re.search(rf"\b(but|bts|licence|master)\s+{ANNEE}(\s+annee)?\b", m):      # BUT 2e année, BTS 1
        return f"bac+{NUMERO[mo.group(2)] + (3 if mo.group(1) == 'master' else 0)}"
    return None


# « quitter Paris », « loin de Paris », « pas à Paris » : Paris n'est alors PAS une préférence géographique.
PARIS_REJETE = (r"\b(quitter|quitte|partir de|loin de|hors de|ailleurs qu|sortir de)\b.{0,20}\b(paris|ile de france)\b"
                r"|\bpas (a|en|sur|dans) (paris|ile de france)\b")

DEMANDE_ENREGISTREMENT = r"\b(enregistre|sauvegarde|garde|ajoute)\w*\b.*\b(formation|suivi|favori)"

# IA08 : une question peut contenir plusieurs demandes (« je veux faire du droit ET savoir quelles aides
# existent »). Le skill choisi traite la principale ; on repère les autres pour les proposer ensuite.
THEMES = {
    "formations": ("les formations", r"\b(formations?|licence|bts|but|master|ecoles?|prepa|cpge|cursus|etudes de)\b"
                                     r"|\bfaire (du|de la|de l|des) (droit|informatique|medecine|sante|commerce|gestion|finance|"
                                     r"psychologie|communication|sciences|sport|ingenierie|rh)\b"),
    "metiers": ("les métiers et débouchés", r"\b(metiers?|debouches?|salaires?|profession)\b"),
    "aides": ("les aides financières", r"\b(aides?|bourses?|apl|logement|loyer|financer|financement|crous)\b"),
}


def demandes_secondaires(message: str, skill: str | None) -> list[str]:
    """Thèmes mentionnés dans le message, autres que celui traité par le skill choisi."""
    m = normaliser(message)
    return [nom for cle, (nom, motif) in THEMES.items() if cle != skill and re.search(motif, m)]


HORS_PERIMETRE = (
    "Cette demande sort de mon périmètre : je ne gère pas les stages, les offres d'emploi, les CV, "
    "les entretiens, la formation continue ni le CPF. Pour la formation continue ou une reconversion, "
    "adresse-toi à France Travail ou à moncompteformation.gouv.fr ; pour un stage ou un premier emploi, "
    "à 1jeune1solution.gouv.fr ou au service carrières de ton établissement. "
    "Je peux t'aider sur les formations, les métiers et les aides étudiantes."
)
# « une bourse pour un stage Erasmus » reste une question d'aide, même si elle contient « stage ».
# (« aide-moi à refaire mon CV » n'en est pas une.)
AIDE_ETUDIANTE = r"\b(bourses?|erasmus|crous|apl|(une|des|les|quelles?|d) ?aides?)\b"


def intention_du_message(message: str) -> str | None:
    """Intention explicite, en gardant dans le périmètre les aides liées à un stage."""
    intention = intention_evidente(message)
    if intention == "hors_perimetre" and re.search(AIDE_ETUDIANTE, normaliser(message)):
        return "aides"
    return intention


def noeud_analyser(etat: Etat) -> dict:
    etat["trace"].append({"type": "noeud", "nom": "analyser"})
    # « hors_perimetre » n'est pas un skill du registre : on répond ici, sans appeler le LLM.
    if intention_du_message(etat["message"]) == "hors_perimetre":
        etat["trace"].append({"type": "decision", "nom": "hors_perimetre"})
        return {"skill": None, "suite": "repondre",
                "resultat": ResultatSkill(statut="abstention", texte=HORS_PERIMETRE).model_dump()}
    attente = etat.get("attente")
    analyse = analyser(etat["message"], etat["trace"], attente["question"] if attente else None,
                        profil=ProfilEtudiant(**etat["profil"]),
                        historique=etat["memoire"].get("historique", []),
                        memoire_durable=etat["memoire"].get("faits_durables", {}),
                        preferences=service_preferences.charger(etat["session"]))
    if analyse is None and attente:
        # Une réponse courte à une clarification est interprétée sans dépendre du LLM.
        analyse = Analyse(skill=attente["skill"], profil=ProfilEtudiant())
        etat["trace"].append({"type": "decision", "nom": "fallback_clarification", "skill": attente["skill"]})
    if analyse is None:
        skill_secours = intention_du_message(etat["message"])
        if skill_secours:
            analyse = Analyse(skill=skill_secours, profil=ProfilEtudiant())
            etat["trace"].append({"type": "decision", "nom": "routage_deterministe_secours", "skill": skill_secours})
        else:
            return {"resultat": ResultatSkill(statut="clarification", texte=(
                "Je peux t'aider sur les formations, les métiers, les aides étudiantes et ton parcours. "
                "Dis-moi simplement ce que tu souhaites explorer en premier."
            )).model_dump(), "suite": "repondre"}
    profil = ProfilEtudiant(**etat["profil"]).fusionner(analyse.profil)
    profil_extrait = extraire_contexte_etudiant(etat["message"])
    profil = profil.fusionner(profil_extrait)
    # Les informations explicites du message courant sont prioritaires sur une
    # interprétation approximative du petit modèle (sans effacer les autres intérêts).
    if profil_extrait.centres_interet:
        profil = profil.model_copy(update={"centres_interet": list(dict.fromkeys(
            profil_extrait.centres_interet + profil.centres_interet
        ))})
    if profil_extrait.model_dump(exclude_none=True, exclude_defaults=True):
        etat["trace"].append({"type": "decision", "nom": "contexte_extrait_du_message",
                              "champs": list(profil_extrait.model_dump(exclude_none=True, exclude_defaults=True))})
    # Une intention explicite dans le message prime sur une classification hésitante du modèle.
    intention = intention_du_message(etat["message"])
    if intention and analyse.skill != intention:
        etat["trace"].append({"type": "decision", "nom": "intention explicite prioritaire",
                              "skill_llm": analyse.skill, "skill_texte": intention})
        analyse.skill = intention
    profil = completer_reponse_courte(etat["message"], attente, profil)

    # Préférences négatives explicites : elles priment sur les anciennes suggestions.
    m_norm = normaliser(etat["message"])
    if re.search(r"\b(ne veux pas|je ne souhaite pas|pas de|eviter|sans)\b", m_norm):
        pref = service_preferences.charger(etat["session"])
        exclus = list(pref.get("mots_exclus", []))
        for terme in ("cybersecurite", "cyber", "paramedical", "sante"):
            if terme in m_norm and terme not in exclus:
                exclus.append(terme)
        if exclus != pref.get("mots_exclus", []):
            pref["mots_exclus"] = exclus
            service_preferences.sauvegarder(etat["session"], pref)
            etat["trace"].append({"type": "decision", "nom": "preference_negative_enregistree", "termes": exclus})

    # Localisation exprimée en langage naturel : « en Île-de-France », « à Paris ».
    # Préférence géographique explicite : une ville citée comme contrainte
    # devient la région de recherche correspondante.
    paris_cite = bool(re.search(r"\b(paris|ile de france|ile-de-france)\b", m_norm))
    if paris_cite and re.search(PARIS_REJETE, m_norm):
        paris_cite = False
        etat["trace"].append({"type": "decision", "nom": "region_rejetee_ignoree", "region": "Île-de-France"})
    if paris_cite:
        profil = profil.model_copy(update={"region": "Île-de-France", "mobilite": False})
        pref = service_preferences.charger(etat["session"])
        pref["regions"] = ["Île-de-France"]
        pref["mobilite"] = False
        service_preferences.sauvegarder(etat["session"], pref)
        etat["trace"].append({"type": "decision", "nom": "preference_region_enregistree", "region": "Île-de-France"})
    elif re.search(r"\b(ne veux pas demenager|ne souhaite pas demenager|sans demenager|rester dans ma region)\b", m_norm):
        profil = profil.model_copy(update={"mobilite": False})
        pref = service_preferences.charger(etat["session"])
        pref["mobilite"] = False
        service_preferences.sauvegarder(etat["session"], pref)

    # Une contrainte de mobilité exprimée pendant une recherche de formation
    # doit relancer le skill formations plutôt que produire un conseil générique.
    historique_recent = " ".join(str(x.get("content", "")) for x in etat["memoire"].get("historique", [])[-8:])
    contrainte_geo = paris_cite or bool(re.search(r"\b(ne veux pas demenager|rester a paris|rester sur paris)\b", m_norm))
    if contrainte_geo and re.search(r"\b(formation|formations|etudes|etudier|ecole|universite|but|bts|master)\b", normaliser(historique_recent)):
        analyse.skill = "formations"

    # Filet 1 : un domaine écrit en toutes lettres est ajouté au profil
    if cites := domaines_cites(etat["message"]):
        profil = profil.fusionner(ProfilEtudiant(centres_interet=cites))
        etat["trace"].append({"type": "decision", "nom": "domaine_detecte", "domaines": cites})

    # Filet 2 : un niveau écrit en toutes lettres remplace celui deviné par le LLM
    if (niveau := niveau_cite(etat["message"])) and profil.niveau != niveau:
        etat["trace"].append({"type": "decision", "nom": "niveau_corrige",
                              "niveau_llm": profil.niveau, "niveau_texte": niveau})
        profil = profil.model_copy(update={"niveau": niveau})

    # Filet 3 : après une question, une réponse COURTE (« terminale », « le sport ») lui appartient.
    # Une vraie nouvelle demande garde le skill choisi par le LLM.
    reponse_courte = len(etat["message"].split()) <= 6
    # « et pour les bourses ? » est court, mais c'est une nouvelle demande explicite : on ne la confisque pas.
    nouvelle_demande = bool(intention and intention != attente.get("skill")) if attente else False
    if nouvelle_demande:
        etat["trace"].append({"type": "decision", "nom": "changement_de_sujet", "skill": intention,
                              "question_abandonnee": attente["skill"]})
    if attente and not nouvelle_demande and (reponse_courte or analyse.skill in ("hors_sujet", "discussion")):
        etat["trace"].append({"type": "decision", "nom": "reponse_a_la_question",
                              "skill": attente["skill"], "skill_llm": analyse.skill})
        analyse.skill = attente["skill"]

    # Filet 4 (placé APRÈS le 3 : il a le dernier mot) : une demande d'enregistrement va au suivi
    if re.search(DEMANDE_ENREGISTREMENT, normaliser(etat["message"])):
        if analyse.skill != "suivi":
            etat["trace"].append({"type": "decision", "nom": "routage_suivi_force", "skill_llm": analyse.skill})
        analyse.skill = "suivi"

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
    # IA08 : proposer de traiter les autres demandes contenues dans le message
    if resultat.statut == "reponse" and skill.nom in THEMES and (autres := demandes_secondaires(etat["message"], skill.nom)):
        etat["trace"].append({"type": "decision", "nom": "demande_secondaire", "themes": autres})
        resultat.texte += f"\n\n👉 Tu as aussi parlé de {' et de '.join(autres)} : demande-moi si tu veux que je regarde ça ensuite."
    return {"resultat": resultat.model_dump(), "suite": "repondre"}


def noeud_repondre(etat: Etat) -> dict:
    etat["trace"].append({"type": "noeud", "nom": "repondre", "statut": etat["resultat"]["statut"]})
    return {}


class WorkflowLocal:
    """Exécuteur déterministe du petit graphe NEXT STEP (aucune dépendance externe)."""
    def invoke(self, etat: Etat, config: dict | None = None) -> Etat:
        noeuds = {
            "garde_fous": noeud_garde_fous,
            "approbation": noeud_approbation,
            "analyser": noeud_analyser,
            "verifier": noeud_verifier,
            "executer": noeud_executer,
            "repondre": noeud_repondre,
        }
        courant = "garde_fous"
        limite = (config or {}).get("recursion_limit", 10)
        for _ in range(limite):
            resultat = noeuds[courant](etat) or {}
            etat.update(resultat)
            suivant = etat.pop("suite", None)
            if suivant is None:
                return etat
            if suivant not in noeuds:
                raise RuntimeError(f"Nœud de workflow inconnu : {suivant}")
            courant = suivant
        raise RuntimeError("Limite d'étapes du workflow atteinte")


def construire_graphe():
    return WorkflowLocal()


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
        # Un message refusé par les garde-fous peut contenir une donnée sensible : il n'est pas enregistré.
        message_trace = "[message refusé : donnée sensible non enregistrée]" if verifier_entree(message) else message
        f.write(json.dumps({"message": message_trace, "trace": final["trace"]}, ensure_ascii=False, default=str) + "\n")
    return final
