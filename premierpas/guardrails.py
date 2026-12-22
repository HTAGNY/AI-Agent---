"""Règles de sécurité partagées : elles sont dans le code, jamais dans un prompt."""
import re
import unicodedata

_SENSIBLE = [
    # Numéro de sécurité sociale : 13 chiffres (+ 2 de clé), espaces permis.
    re.compile(r"\b[12]\s?\d{2}\s?(?:0[1-9]|1[0-2])\s?\d[\dab]\s?\d{3}\s?\d{3}(?:\s?\d{2})?\b", re.I),
    re.compile(r"\b[a-z]{2}\d{2}(?:\s?[a-z0-9]{4}){4,7}(?:\s?[a-z0-9]{1,3})?\b", re.I),  # IBAN
    re.compile(r"mot de passe\s*(?:est|:|=)\s*\S+", re.I),
]

_AGIR_A_SA_PLACE = re.compile(
    r"\b(?:postul|candidat|inscri|envoi|envoy|sign|valid)\w*\b.{0,40}\b(?:a ma place|pour moi)\b"
)


def normaliser(texte: str) -> str:
    """Minuscules sans accents : « Diplômé » et « diplome » deviennent comparables."""
    decompose = unicodedata.normalize("NFKD", texte.lower().replace("’", "'"))
    return "".join(c for c in decompose if not unicodedata.combining(c))


def contient_donnee_sensible(message: str) -> bool:
    texte = normaliser(message)
    return any(motif.search(texte) for motif in _SENSIBLE)


def masquer(texte: str) -> str:
    """Remplace les données sensibles avant toute écriture dans un journal."""
    for motif in _SENSIBLE:
        texte = motif.sub("[masqué]", texte)
    return texte


def demande_d_agir(message: str) -> bool:
    """L'agent prépare, mais n'agit jamais à la place de la personne."""
    return _AGIR_A_SA_PLACE.search(normaliser(message)) is not None
