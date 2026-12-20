import re
def detect_intent(message: str) -> str:
    t = message.lower()
    if any(x in t for x in ["numéro de sécurité sociale", "mot de passe", "rib", "coordonnées bancaires"]):
        return "unknown"
    if re.search(r"\b\d{13,15}\b", t):
        return "unknown"
    if ("inscription" in t or "inscrire" in t or "inscris" in t) and "france travail" in t: return "administrative"
    employment = ["premier emploi", "emploi", "travail", "cdi", "cv", "candidature", "alternance", "entretien", "lettre", "offre", "recruteur", "job", "postule", "postuler"]
    planning = ["organiser", "prioriser", "priorité", "plan d'action", "suivre mes démarches", "plan pour"]
    social = ["aide au logement", "aide logement", "apl", "rsa", "caf", "allocation", "aides", "éligible", "ressources", "mission locale"]
    administrative = ["démarche", "carte vitale", "inscription", "document", "administratif", "impôt", "refaire", "france travail", "déménag", "nouvelle adresse", "changement d'adresse", "emménag"]
    if any(x in t for x in employment): return "employment"
    if any(x in t for x in planning): return "planning"
    if any(x in t for x in social): return "social_support"
    if any(x in t for x in administrative): return "administrative"
    return "unknown"
