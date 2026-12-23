"""Les SEULS endroits où l'agent appelle le LLM. Chaque sortie est validée."""
from ollama import chat
from pydantic import ValidationError

from orientation.schemas import Analyse, ProfilEtudiant
import json

import os

MODELE = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

CONSIGNE_ANALYSE = """Tu analyses le message d'un lycéen ou étudiant pour NEXT STEP.
Choisis un seul skill :
- formations : rechercher ou comparer des formations;
- metiers : découvrir des métiers, missions, compétences et débouchés;
- aides : aides financières étudiantes et démarches directement nécessaires pour les demander;
- parcours : orientation, poursuite d'études, réorientation et passerelles;
- suivi : gérer les formations favorites, uniquement après consentement;
- discussion : question de suivi ou échange libre lié aux études, formations, métiers et aides;
- hors_sujet : demande sans lien avec ce périmètre.
Utilise le profil, les préférences et l'historique; ne redemande pas une information déjà connue.
Réponds à l'intention actuelle sans imposer un questionnaire. Une question connexe peut changer
de skill sans réinitialiser la conversation.
Les stages, offres d'emploi, candidatures, CV, entretiens, accompagnement général à l'emploi,
alternance comme service autonome, démarches administratives générales, formation continue
et reconversion professionnelle sont hors périmètre du MVP : explique la limite et oriente vers
une ressource adaptée. Tu peux néanmoins présenter les débouchés des métiers et les aides
à l'alternance lorsqu'elles sont directement liées à une formation.
Dans profil, extrais uniquement les informations explicitement données dans le message actuel.
N'efface pas les informations du profil existant. Réponds uniquement en JSON conforme au schéma."""


def analyser(message: str, trace: list, derniere_question: str | None = None,
             profil: ProfilEtudiant | None = None, historique: list | None = None,
             memoire_durable: dict | None = None, preferences: dict | None = None,
             max_essais: int = 2) -> Analyse | None:
    """Classe la demande avec le profil connu et les derniers échanges en contexte."""
    contexte = {"profil_connu": (profil or ProfilEtudiant()).model_dump(),
                "preferences": preferences or {}, "memoire_durable": memoire_durable or {},
                "historique_recent": (historique or [])[-24:]}
    message = "CONTEXTE UTILISATEUR (informations déjà connues, ne pas redemander) :\n" + json.dumps(contexte, ensure_ascii=False) + "\n\nMESSAGE ACTUEL :\n" + message
    if derniere_question:
        message = f"(Question précédente de NEXT STEP : « {derniere_question} »)\n" + message
    for essai in range(1, max_essais + 1):
        try:
            rep = chat(model=MODELE, options={"temperature": 0},
                       format=Analyse.model_json_schema(),
                       messages=[{"role": "system", "content": CONSIGNE_ANALYSE},
                                 {"role": "user", "content": message}])
            analyse = Analyse.model_validate_json(rep.message.content)
            trace.append({"type": "llm", "role": "analyse", "essai": essai, "ok": True,
                          "skill": analyse.skill})
            return analyse
        except (ValidationError, Exception) as e:  # noqa: BLE001
            trace.append({"type": "llm", "role": "analyse", "essai": essai, "ok": False, "erreur": str(e)[:200]})
    return None


def rediger_depuis_sources(question: str, extraits: str, trace: list) -> str | None:
    """Génération du RAG : le LLM reformule UNIQUEMENT à partir des extraits fournis."""
    consigne = ("Tu es NEXT STEP. Réponds en français, en tutoyant, de façon claire et structurée. "
                "Utilise UNIQUEMENT les faits présents dans les extraits. N'ajoute aucun montant, "
                "délai, organisme, justificatif, condition ou procédure absents des extraits. "
                "Ne transforme jamais une possibilité en obligation ni un critère en décision d'éligibilité. "
                "Distingue les faits documentés des conseils pratiques. N'insère ni titre de document, "
                "ni numéro de source, ni URL, ni bibliographie dans le corps : l'application affiche "
                "les sources séparément. Si les extraits ne répondent pas à la question, dis-le clairement. "
                "Ne promets jamais qu'une aide sera obtenue.")
    try:
        rep = chat(model=MODELE, options={"temperature": 0},
                   messages=[{"role": "system", "content": consigne},
                             {"role": "user", "content": f"Question : {question}\n\nEXTRAITS :\n{extraits}"}])
        texte = rep.message.content.strip()
        # Nettoyage des attributions de sources qui apparaissent parfois malgré la consigne.
        import re
        texte = re.sub(r"(?im)^.*(?:document officiel|source consultée|basé sur les documents fournis|selon les documents fournis).*?$", "", texte)
        texte = re.sub(r"https?://\\S+", "", texte)
        texte = re.sub(r"\\n{3,}", "\\n\\n", texte).strip()
        trace.append({"type": "llm", "role": "redaction", "ok": True})
        return texte or None
    except Exception as e:  # noqa: BLE001
        trace.append({"type": "llm", "role": "redaction", "ok": False, "erreur": str(e)[:200]})
        return None


def repondre_conversation(message: str, profil: ProfilEtudiant, historique: list, trace: list,
                          memoire_durable: dict | None = None, preferences: dict | None = None) -> str | None:
    """Réponse libre mais bornée au périmètre orientation/études/emploi."""
    systeme = ("Tu es NEXT STEP, conseiller d'orientation bienveillant. Réponds en français, "
               "de façon naturelle et concise, en tutoyant. Tu peux répondre à une question de suivi "
               "sans imposer le parcours de recherche. Reste dans les thèmes études, formations, "
               "métiers, débouchés et aides financières étudiantes. Utilise le profil et "
               "l'historique fournis. Distingue les faits vérifiés des conseils généraux. N'invente "
               "pas de conditions, de chiffres, de dates ou de débouchés précis. Si une information "
               "actuelle manque, dis-le et oriente vers une source officielle. Si la demande est "
               "hors périmètre, explique brièvement ce que tu peux aider à faire.")
    contenu = {"message": message, "profil": profil.model_dump(), "preferences": preferences or {},
               "memoire_durable": memoire_durable or {}, "historique": (historique or [])[-24:]}
    try:
        rep = chat(model=MODELE, options={"temperature": 0.2},
                   messages=[{"role": "system", "content": systeme},
                             {"role": "user", "content": json.dumps(contenu, ensure_ascii=False)}])
        trace.append({"type": "llm", "role": "discussion", "ok": True})
        return rep.message.content
    except Exception as e:
        trace.append({"type": "llm", "role": "discussion", "ok": False, "erreur": str(e)[:200]})
        return None
