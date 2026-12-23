"""Interprétation déterministe des réponses courtes aux questions de clarification."""
import re
from orientation.schemas import ProfilEtudiant

DOMAINES_ALIASES = {
    "informatique": "informatique", "developpement": "informatique", "développement": "informatique",
    "code": "informatique", "droit": "droit", "juridique": "droit", "sante": "sante", "santé": "sante",
    "medical": "sante", "médical": "sante", "commerce": "commerce", "rh": "rh",
    "ressources humaines": "rh", "gestion": "gestion", "finance": "finance",
    "ingenierie": "ingenierie", "ingénierie": "ingenierie", "psychologie": "psychologie",
    "communication": "communication", "sciences": "sciences", "sport": "sport",
}


def completer_reponse_courte(message: str, attente: dict | None, profil: ProfilEtudiant) -> ProfilEtudiant:
    """Interprète les réponses courtes aux clarifications sans dépendre du LLM."""
    if not attente:
        return profil
    texte = message.strip().lower()
    normalise = re.sub(r"[^a-zà-ÿ0-9+ ]", " ", texte)
    normalise = re.sub(r"\s+", " ", normalise).strip()
    # Une réponse telle que « informatique » répond directement à la question de domaine.
    if attente.get("skill") in {"formations", "alternance", "parcours"}:
        for alias, domaine in DOMAINES_ALIASES.items():
            if normalise == alias or normalise in {f"je m interesse a {alias}", f"{alias} m interesse"}:
                return profil.model_copy(update={"centres_interet": list(dict.fromkeys(profil.centres_interet + [domaine]))})
    niveaux = {"terminale": "terminale_generale", "terminale generale": "terminale_generale",
               "terminale technologique": "terminale_techno", "terminale pro": "terminale_pro",
               "bac+1": "bac+1", "bac+2": "bac+2", "bac+3": "bac+3", "bac+4": "bac+4", "bac+5": "bac+5"}
    if attente.get("skill") in {"formations", "alternance", "parcours"} and normalise in niveaux:
        return profil.model_copy(update={"niveau": niveaux[normalise]})
    return profil

