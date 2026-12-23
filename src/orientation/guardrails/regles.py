import re

DONNEES_SENSIBLES = r"mot de passe|num[ée]ro de s[ée]curit[ée] sociale|\brib\b|carte bancaire|\b\d{13,15}\b"
PROMESSES = r"tu (seras|es) (admis|accept[ée]|pris)|aide (garantie|assur[ée]e)"


def verifier_entree(message: str) -> str | None:
    """Renvoie un message de refus si la demande est interdite, sinon None."""
    if re.search(DONNEES_SENSIBLES, message, re.IGNORECASE):
        return ("Je ne peux pas traiter de mots de passe ni de données personnelles sensibles, "
                "et je n'accède jamais aux informations d'une autre personne.")
    return None


def verifier_sortie(texte: str) -> list[str]:
    """Liste des règles violées par une réponse."""
    return ["promesse"] if re.search(PROMESSES, texte, re.IGNORECASE) else []