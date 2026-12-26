"""Garde-fous d'entrée et de sortie (règles « ne jamais » du besoin)."""
import re
import unicodedata

DONNEES_SENSIBLES = (
    r"mot de passe|num[ée]ro de s[ée]curit[ée] sociale|\brib\b|\biban\b|carte bancaire|code (pin|secret)"
    r"|\b\d{13,15}\b"                                   # numéro collé (sécurité sociale, carte)
    r"|\b[12](?:[\s.-]?\d){12}(?:[\s.-]?\d{2})?\b"      # n° de sécurité sociale écrit avec espaces
    r"|\b(?:\d{4}[\s-]){3}\d{4}\b"                       # carte bancaire en 4 groupes
    r"|\bfr\d{2}(?:\s?[0-9a-z]{4}){5}"                    # IBAN français
)
PROMESSES = r"tu (seras|es) (admis|accept[ée]|pris)|aide (garantie|assur[ée]e)"
# Un chiffre précis n'est acceptable que s'il vient d'une source : montant, pourcentage, année, durée chiffrée de salaire
CHIFFRES_PRECIS = r"\d[\d\s.,]*\s?(€|euros?|%)|\b(19|20)\d{2}\b|\d+\s?(k€|ke)\b"


def verifier_entree(message: str) -> str | None:
    """Renvoie un message de refus si la demande est interdite, sinon None."""
    if re.search(DONNEES_SENSIBLES, message, re.IGNORECASE):
        return ("Je ne peux pas traiter de mots de passe ni de données personnelles sensibles, "
                "et je n'accède jamais aux informations d'une autre personne.")
    return None


def verifier_sortie(texte: str) -> list[str]:
    """Liste des règles violées par une réponse."""
    return ["promesse"] if re.search(PROMESSES, texte, re.IGNORECASE) else []


def verifier_reponse_non_sourcee(texte: str) -> list[str]:
    """Une réponse SANS source ne doit contenir ni promesse, ni chiffre précis (montant, %, année)."""
    problemes = verifier_sortie(texte)
    if re.search(CHIFFRES_PRECIS, texte, re.IGNORECASE):
        problemes.append("chiffre_precis_non_source")
    return problemes


# ---------------------------------------------------------------------------
# Ancrage des réponses RAG : un chiffre écrit par le LLM doit venir des données fournies
# ---------------------------------------------------------------------------
# Repères d'études qui contiennent un chiffre sans être un fait à vérifier (Bac+3, L2, 2e année...).
_REPERES_ETUDES = r"\bbac\s*\+\s*\d\b|\b[lm]\s?[1-3]\b|\b\d+\s?(?:e|er|re|ere|eme|ème|ère)\b"
_NOMBRE = r"\d(?:[\d\s\u00a0\u202f]*\d)?(?:[.,]\d+)?"
_PUCE = r"^\s*(?:\d+[.)]|[-*•])\s+"


def _sans_accents(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c))


def nombres(texte: str) -> set[str]:
    """Nombres d'un texte, normalisés : « 1 000 € » et « 1000 » donnent « 1000 »."""
    t = re.sub(_REPERES_ETUDES, " ", _sans_accents(texte))
    return {re.sub(r"[\s\u00a0\u202f]", "", n).replace(",", ".") for n in re.findall(_NOMBRE, t)}


def _phrases_de_la_ligne(ligne: str) -> tuple[str, list[str]]:
    """Sépare la puce éventuelle (« - », « 1. ») puis découpe la ligne en phrases."""
    puce = re.match(_PUCE, ligne)
    debut = puce.group(0) if puce else ""
    return debut, re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÀÂÎÔÛ*])", ligne[len(debut):])


def filtrer_phrases_non_ancrees(texte: str, sources: str) -> tuple[str, list[str]]:
    """Retire chaque phrase qui contient un nombre absent des données sources.

    Le LLM a pour consigne de n'utiliser que les extraits ; ce contrôle le VÉRIFIE pour la partie
    la plus risquée (montants, délais, pourcentages, dates). Renvoie le texte filtré et les phrases retirées.
    """
    connus = nombres(sources)
    lignes, retirees = [], []
    for ligne in texte.split("\n"):
        puce, morceaux = _phrases_de_la_ligne(ligne)
        gardes = []
        for phrase in morceaux:
            (retirees if nombres(phrase) - connus else gardes).append(phrase)
        if gardes:
            lignes.append(puce + " ".join(gardes))
        elif not ligne.strip():
            lignes.append("")                      # on garde les lignes vides (paragraphes)
    filtre = re.sub(r"\n{3,}", "\n\n", "\n".join(lignes)).strip()
    return filtre, retirees
