"""Garde-fous d'entrée et de sortie (règles « ne jamais » du besoin)."""
import re

DONNEES_SENSIBLES = r"mot de passe|num[ée]ro de s[ée]curit[ée] sociale|\brib\b|carte bancaire|\b\d{13,15}\b"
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