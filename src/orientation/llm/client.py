import json
import os
import re

from pydantic import ValidationError

from orientation.schemas import Analyse, ProfilEtudiant


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

MODELE = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

# Paramètres modifiables sans toucher au code.
TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "180"))
NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
NUM_PREDICT_ANALYSE = int(os.getenv("OLLAMA_NUM_PREDICT_ANALYSE", "500"))
NUM_PREDICT_REDACTION = int(os.getenv("OLLAMA_NUM_PREDICT_REDACTION", "750"))
NUM_PREDICT_DISCUSSION = int(os.getenv("OLLAMA_NUM_PREDICT_DISCUSSION", "750"))
# Échanges récents transmis à l'analyse : assez pour une question de suivi, pas assez pour
# noyer un petit modèle sous d'anciens sujets (valeur documentée depuis la v0.11.2).
TOURS_ANALYSE = int(os.getenv("NEXTSTEP_TOURS_ANALYSE", "6"))

# Client injectable pour les tests et les simulations.
# Si chat est défini, il est prioritaire sur le client Ollama.
chat = None

# Client Ollama chargé uniquement au premier appel réel.
_ollama_client = None


# ---------------------------------------------------------------------
# Client LLM
# ---------------------------------------------------------------------

def _get_chat():
    """Retourne la fonction chat, avec chargement différé du client Ollama.

    La variable globale chat reste injectable pour les tests.
    """
    global _ollama_client

    if chat is not None:
        return chat

    if _ollama_client is None:
        from ollama import Client

        _ollama_client = Client(timeout=TIMEOUT)

    return _ollama_client.chat


def appeler_llm(**kwargs):
    """Point d'entrée commun pour tous les appels au modèle."""
    return _get_chat()(**kwargs)


# ---------------------------------------------------------------------
# Prompt d'analyse et de routage
# ---------------------------------------------------------------------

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

Comprends les formulations naturelles et implicites :
- « après un BUT en sciences des données » signifie une demande de poursuite d'études/formation,
  avec un parcours actuel BUT et un niveau Bac+3 si le diplôme est présenté comme obtenu ou terminé;
- « je cherche ma prochaine formation » est une intention formations.

Ne demande jamais si l'utilisateur cherche une formation lorsque son message le dit déjà explicitement.

Ton rôle se limite à CLASSER la demande et à EXTRAIRE le profil : tu ne rédiges aucune réponse
(le code s'en charge). Le skill correspond à l'intention du MESSAGE ACTUEL ; une question connexe
peut changer de skill sans réinitialiser la conversation.

Les stages, offres d'emploi, candidatures, CV, entretiens, accompagnement général à l'emploi,
alternance comme service autonome, démarches administratives générales, formation continue
et reconversion professionnelle sont hors périmètre : classe-les en hors_sujet.

Tu peux néanmoins présenter les débouchés des métiers et les aides à l'alternance
lorsqu'elles sont directement liées à une formation.

Dans profil, extrais uniquement les informations explicitement données dans le message actuel.
N'efface pas les informations du profil existant.

Réponds uniquement en JSON conforme au schéma."""


# ---------------------------------------------------------------------
# Analyse de la demande
# ---------------------------------------------------------------------

def analyser(
    message: str,
    trace: list,
    derniere_question: str | None = None,
    profil: ProfilEtudiant | None = None,
    historique: list | None = None,
    memoire_durable: dict | None = None,
    preferences: dict | None = None,
    max_essais: int = 2,
) -> Analyse | None:
    """Classe la demande avec le profil connu et les derniers échanges en contexte."""

    # memoire_durable n'est plus transmise : elle répète le profil et les préférences déjà envoyés.
    contexte = {
        "profil_connu": (profil or ProfilEtudiant()).model_dump(),
        "preferences": preferences or {},
        "historique_recent": (historique or [])[-TOURS_ANALYSE:],
    }

    message_complet = (
        "CONTEXTE UTILISATEUR (informations déjà connues, ne pas redemander) :\n"
        + json.dumps(contexte, ensure_ascii=False)
        + "\n\nMESSAGE ACTUEL :\n"
        + message
    )

    if derniere_question:
        message_complet = (
            f"(Question précédente de NEXT STEP : « {derniere_question} »)\n"
            + message_complet
        )

    for essai in range(1, max_essais + 1):
        try:
            rep = appeler_llm(
                model=MODELE,
                options={
                    "temperature": 0,
                    "num_ctx": NUM_CTX,
                    "num_predict": NUM_PREDICT_ANALYSE,
                },
                format=Analyse.model_json_schema(),
                messages=[
                    {"role": "system", "content": CONSIGNE_ANALYSE},
                    {"role": "user", "content": message_complet},
                ],
            )

            analyse = Analyse.model_validate_json(rep.message.content)

            trace.append({
                "type": "llm",
                "role": "analyse",
                "essai": essai,
                "ok": True,
                "skill": analyse.skill,
            })

            return analyse

        except (ValidationError, Exception) as e:
            trace.append({
                "type": "llm",
                "role": "analyse",
                "essai": essai,
                "ok": False,
                "erreur": str(e)[:200],
            })
            # Un délai dépassé ou un serveur injoignable ne se règle pas en renvoyant la même
            # requête : on passe tout de suite au routage de secours (attente maximale : 1 délai).
            if not isinstance(e, ValidationError) and re.search(
                    r"timed? ?out|timeout|connect|refused|unreachable", str(e), re.IGNORECASE):
                break

    return None


# ---------------------------------------------------------------------
# Rédaction à partir des sources RAG
# ---------------------------------------------------------------------

def rediger_depuis_sources(
    question: str,
    extraits: str,
    trace: list,
) -> str | None:
    """Génération RAG : le LLM reformule uniquement à partir des extraits fournis."""

    consigne = (
        "Tu es NEXT STEP. Réponds en français, en tutoyant, "
        "de façon claire et structurée. "
        "Utilise UNIQUEMENT les faits présents dans les extraits. "
        "N'ajoute aucun montant, délai, organisme, justificatif, condition "
        "ou procédure absents des extraits. "
        "Ne transforme jamais une possibilité en obligation ni un critère "
        "en décision d'éligibilité. "
        "Distingue les faits documentés des conseils pratiques. "
        "N'insère ni titre de document, ni numéro de source, ni URL, "
        "ni bibliographie dans le corps : l'application affiche les sources séparément. "
        "Si les extraits ne répondent pas à la question, dis-le clairement. "
        "Ne promets jamais qu'une aide sera obtenue."
    )

    try:
        rep = appeler_llm(
            model=MODELE,
            options={
                "temperature": 0.1,
                "num_ctx": NUM_CTX,
                "num_predict": NUM_PREDICT_REDACTION,
            },
            messages=[
                {"role": "system", "content": consigne},
                {
                    "role": "user",
                    "content": f"Question : {question}\n\nEXTRAITS :\n{extraits}",
                },
            ],
        )

        texte = rep.message.content.strip()

        # Nettoyage des attributions de sources qui apparaissent parfois
        # malgré les consignes données au modèle.
        texte = re.sub(
            r"(?im)^.*(?:document officiel|source consultée|"
            r"basé sur les documents fournis|selon les documents fournis).*?$",
            "",
            texte,
        )
        texte = re.sub(r"https?://\S+", "", texte)
        texte = re.sub(r"\n{3,}", "\n\n", texte).strip()

        trace.append({
            "type": "llm",
            "role": "redaction",
            "ok": True,
        })

        return texte or None

    except Exception as e:
        trace.append({
            "type": "llm",
            "role": "redaction",
            "ok": False,
            "erreur": str(e)[:200],
        })

        return None


# ---------------------------------------------------------------------
# Discussion libre
# ---------------------------------------------------------------------

def repondre_conversation(
    message: str,
    profil: ProfilEtudiant,
    historique: list,
    trace: list,
    memoire_durable: dict | None = None,
    preferences: dict | None = None,
) -> str | None:
    """Réponse libre mais bornée au périmètre orientation/études/emploi."""

    systeme = (
        "Tu es NEXT STEP, conseiller d'orientation bienveillant. "
        "Réponds en français, de façon naturelle et concise, en tutoyant. "
        "Tu peux répondre à une question de suivi sans imposer le parcours de recherche. "
        "Reste dans les thèmes études, formations, métiers, débouchés et aides financières étudiantes. "
        "Utilise le profil et l'historique fournis. "
        "Distingue les faits vérifiés des conseils généraux. "
        "N'invente pas de conditions, de chiffres, de dates ou de débouchés précis. "
        "Si une information actuelle manque, dis-le et oriente vers une source officielle. "
        "Si la demande est hors périmètre, explique brièvement ce que tu peux aider à faire."
    )

    contenu = {
        "message": message,
        "profil": profil.model_dump(),
        "preferences": preferences or {},
        "memoire_durable": memoire_durable or {},
        "historique": (historique or [])[-24:],
    }

    try:
        rep = appeler_llm(
            model=MODELE,
            options={
                "temperature": 0.2,
                "num_ctx": NUM_CTX,
                "num_predict": NUM_PREDICT_DISCUSSION,
            },
            messages=[
                {"role": "system", "content": systeme},
                {
                    "role": "user",
                    "content": json.dumps(contenu, ensure_ascii=False),
                },
            ],
        )

        texte = rep.message.content.strip()

        trace.append({
            "type": "llm",
            "role": "discussion",
            "ok": True,
        })

        return texte or None

    except Exception as e:
        trace.append({
            "type": "llm",
            "role": "discussion",
            "ok": False,
            "erreur": str(e)[:200],
        })

        return None