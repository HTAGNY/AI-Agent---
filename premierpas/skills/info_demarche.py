"""Skill `info_demarche` : répondre à une question générale, avec des sources.

1. Chercher des passages officiels ; aucun passage proche -> abstention.
2. Le LLM rédige des phrases, chacune rattachée à UN passage numéroté.
3. Le code vérifie chaque phrase ; aucune phrase valable -> abstention.
4. Il vérifie aussi que la réponse a la forme demandée : un montant pour « combien
   coûte », une durée pour « combien de temps ». Sinon, second essai avec les seuls
   passages qui ont cette forme, puis abstention.
"""
import re

from pydantic import BaseModel, Field, ValidationError

from premierpas.connaissances.recherche import mots
from premierpas.contrats import ReponseSkill, Source
from premierpas.guardrails import normaliser
from premierpas.llm import ClientLLM, ErreurLLM
from premierpas.outils.executeur import Executeur
from premierpas.outils.fiches import PassageTrouve
from premierpas.traces import Journal

MAX_ESSAIS = 2
PART_MOTS_COMMUNS = 0.6  # part des mots d'une phrase présents dans sa source
PART_AUTRE_SOURCE = 0.8  # plus strict si le LLM s'est trompé de numéro

ABSTENTION = (
    "Je n'ai pas trouvé de réponse fiable dans mes fiches officielles, et je préfère ne pas "
    "inventer. Tu peux chercher sur service-public.gouv.fr ou te faire aider gratuitement "
    "dans un espace France Services."
)
PANNE = "Je n'arrive pas à consulter mes fiches pour le moment. Réessaie dans un instant."

CONSIGNE = """Tu réponds à un jeune diplômé en France, en français simple.
Utilise UNIQUEMENT les passages numérotés fournis. N'ajoute rien de toi-même.

- phrases : 1 à 4 phrases courtes et complètes. La première répond directement à la question. source est le numéro du passage d'où vient la phrase.
- Recopie exactement les nombres, durées et montants, avec leurs conditions.
- repond_a_la_question : true si tes phrases donnent l'information demandée, false si les passages parlent d'autre chose.
"""


class Phrase(BaseModel):
    texte: str = Field(min_length=1)
    source: int


class Redaction(BaseModel):
    # L'ordre compte : le modèle écrit d'abord, puis juge ce qu'il a écrit. Dans
    # l'ordre inverse, ou si la liste peut être vide, qwen2.5:3b s'abstient toujours.
    phrases: list[Phrase] = Field(min_length=1, max_length=4)
    repond_a_la_question: bool


def _nombres(texte: str) -> set[str]:
    """« 1 162,80 » et « 1162,80 » donnent le même nombre."""
    colle = re.sub(r"(?<=\d)[\s\u202f\u00a0](?=\d{3}\b)", "", texte)
    return set(re.findall(r"\d+(?:[.,]\d+)?", colle))


# (question, ce que la réponse doit contenir), sur des textes normalisés.
_FORMES = [
    (r"combien (?:ca )?(?:coute|gagne|touche|recoi|vaut|paye|paie)|combien (?:s'eleve|est paye)|combien d'(?:argent|euros)"
     r"|\b(?:montant|tarif|prix|cout)\b", r"€|euros?\b|gratuit|\d ?%"),
    (r"combien de (?:temps|jours?|semaines?|mois|annees?|heures?)|quelle (?:est la )?duree|quel (?:est le )?delai",
     r"\d+ (?:jours?|semaines?|mois|ans?|annees?|heures?)\b"),
    (r"\boblig", r"\boblig|\bimpos|pas (?:necessaire|forcement)|\bdoi(?:t|vent) etre\b"),
]


def forme_attendue(question: str) -> str | None:
    texte = normaliser(question)
    return next((reponse for demande, reponse in _FORMES if re.search(demande, texte)), None)


def verifier_phrase(phrase: Phrase, passages: list[PassageTrouve], part_min: float = PART_MOTS_COMMUNS) -> str | None:
    """Renvoie la raison du rejet, ou None si la phrase est appuyée par sa source."""
    if not 1 <= phrase.source <= len(passages):
        return "source inexistante"
    passage = passages[phrase.source - 1]
    contenu = f"{passage.titre} {passage.section} {passage.texte}"
    if inconnus := _nombres(phrase.texte) - _nombres(contenu):
        return f"nombre absent de la source : {', '.join(sorted(inconnus))}"
    mots_phrase = set(mots(phrase.texte))
    if not mots_phrase:
        return "phrase vide de sens"
    if len(mots_phrase & set(mots(contenu))) / len(mots_phrase) < part_min:
        return "trop éloignée de la source"
    return None


def trouver_source(phrase: Phrase, passages: list[PassageTrouve]) -> tuple[int | None, str | None]:
    """Numéro du passage qui appuie la phrase, ou la raison du rejet.

    Le LLM écrit parfois une phrase juste avec un mauvais numéro : on cherche alors
    un autre passage qui l'appuie. Une phrase sans appui reste rejetée.
    """
    raison = verifier_phrase(phrase, passages)
    if raison is None:
        return phrase.source, None
    for numero in range(1, len(passages) + 1):
        if verifier_phrase(phrase.model_copy(update={"source": numero}), passages, PART_AUTRE_SOURCE) is None:
            return numero, None
    return None, raison


def _rediger(question: str, passages: list[PassageTrouve], client: ClientLLM, journal: Journal) -> Redaction | None:
    contexte = "\n\n".join(f"[{i}] {p.titre} — {p.section}\n{p.texte}" for i, p in enumerate(passages, 1))
    for essai in range(1, MAX_ESSAIS + 1):
        try:
            brut = client.generer_json(CONSIGNE, f"PASSAGES\n{contexte}\n\nQUESTION\n{question}",
                                       Redaction.model_json_schema(), max_tokens=500)
            return Redaction.model_validate_json(brut)
        except (ErreurLLM, ValidationError) as erreur:
            journal.noter("redaction_echouee", essai=essai, erreur=type(erreur).__name__)
    return None


def _phrases_valables(question: str, passages: list[PassageTrouve], client: ClientLLM,
                      journal: Journal) -> list[tuple[Phrase, PassageTrouve]] | None:
    """Phrases appuyées par leur source ; None si le LLM n'a rien pu rédiger."""
    redaction = _rediger(question, passages, client, journal)
    if redaction is None:
        return None
    gardees, rejets = [], []
    for phrase in redaction.phrases if redaction.repond_a_la_question else []:
        numero, raison = trouver_source(phrase, passages)
        if numero is None:
            rejets.append({"phrase": phrase.texte, "source": phrase.source, "raison": raison})
        else:
            gardees.append((phrase, passages[numero - 1]))
    journal.noter("verification", repond_a_la_question=redaction.repond_a_la_question,
                  gardees=len(gardees), rejets=rejets)
    return gardees


def info_demarche(question: str, executeur: Executeur, client: ClientLLM, journal: Journal) -> ReponseSkill:
    resultat = executeur.executer("chercher_fiches", {"question": question})
    if not resultat.ok:
        return ReponseSkill(statut="erreur", texte=PANNE)
    passages = [PassageTrouve(**p) for p in resultat.donnees["passages"]]
    journal.noter("passages", trouves=[
        {"numero": i, "fiche": p.fiche, "section": p.section, "similarite": p.similarite}
        for i, p in enumerate(passages, 1)
    ])
    if not passages:
        return ReponseSkill(statut="abstention", texte=ABSTENTION)

    gardees = _phrases_valables(question, passages, client, journal)
    if gardees and (forme := forme_attendue(question)):
        def convient(texte: str) -> bool:
            return re.search(forme, normaliser(texte)) is not None

        if not any(convient(phrase.texte) for phrase, _ in gardees):
            utiles = [p for p in passages if convient(p.texte)]
            journal.noter("forme_absente", passages_utiles=len(utiles))
            gardees = _phrases_valables(question, utiles, client, journal) if utiles else []
            if gardees and not any(convient(phrase.texte) for phrase, _ in gardees):
                gardees = []
    if gardees is None:
        return ReponseSkill(statut="erreur", texte=PANNE)
    if not gardees:
        return ReponseSkill(statut="abstention", texte=ABSTENTION)

    # Une source par page web, numérotée dans l'ordre où elle apparaît.
    numeros: dict[str, int] = {}
    sources, morceaux = [], []
    for phrase, p in gardees:
        if p.url not in numeros:
            numeros[p.url] = len(numeros) + 1
            sources.append(Source(numero=numeros[p.url], titre=p.titre, organisation=p.organisation,
                                  url=p.url, consulte_le=p.consulte_le))
        morceaux.append(f"{phrase.texte.strip()} [{numeros[p.url]}]")
    return ReponseSkill(statut="repondu", texte=" ".join(morceaux), sources=sources)
