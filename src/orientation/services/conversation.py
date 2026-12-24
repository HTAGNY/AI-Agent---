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
    "agriculture": "agriculture", "agronomie": "agriculture", "environnement": "environnement",
    "education": "education", "enseignement": "education", "arts": "arts", "design": "arts",
    "architecture": "architecture", "tourisme": "tourisme", "langues": "langues",
    "social": "social", "travail social": "social", "paramedical": "sante", "paramédical": "sante",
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



# ---------------------------------------------------------------------------
# Compréhension déterministe de formulations courantes (complément au LLM)
# ---------------------------------------------------------------------------
import unicodedata

def _normaliser_phrase(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+ ]", " ", texte)).strip()


def extraire_contexte_etudiant(message: str) -> ProfilEtudiant:
    """Extrait les éléments explicitement mentionnés, sans inventer de préférence."""
    m = _normaliser_phrase(message)
    maj = message.strip()
    data = {}

    # Diplômes et spécialités : « après un BUT en sciences des données », etc.
    if re.search(r"\bbut\b", m):
        data["formation_actuelle"] = "BUT"
        if re.search(r"\b(apres|termine|obtenu|valide|diplome)\b", m):
            data["niveau"] = "bac+3"
    if re.search(r"\b(but|bts|licence|master)\s*(1|2|3)\b|\b[123](ere|e)? annee (de )?(but|bts|licence|master)\b", m):
        # Le parseur principal niveau_cite dans graphe affine l'année exacte.
        pass
    if re.search(r"\b(sciences? des donnees|data science|science des donnees|statistique|statistiques|data analyst|data scientist|machine learning|intelligence artificielle| ia )\b", f" {m} "):
        data["specialites"] = ["sciences des données"]
        data["centres_interet"] = ["informatique", "sciences"]
    elif re.search(r"\b(informatique|developpement|programmation|cybersecurite|intelligence artificielle)\b", m):
        data["centres_interet"] = ["informatique"]
    elif re.search(r"\b(ingenieur|ingenierie)\b", m):
        data["centres_interet"] = ["ingenierie"]

    # Domaines d'études supplémentaires : détection déterministe indépendante du LLM.
    domaines = {
        "droit": "droit", "juridique": "droit", "sante": "sante", "medecine": "sante",
        "paramedical": "sante", "commerce": "commerce", "marketing": "commerce",
        "gestion": "gestion", "finance": "finance", "banque": "finance",
        "ressources humaines": "rh", "psychologie": "psychologie",
        "communication": "communication", "sport": "sport", "staps": "sport",
        "ingenierie": "ingenierie", "agriculture": "agriculture", "agronomie": "agriculture",
        "environnement": "environnement", "education": "education", "enseignement": "education",
        "arts": "arts", "design": "arts", "architecture": "architecture",
        "tourisme": "tourisme", "langues": "langues", "social": "social", "sciences": "sciences"
    }
    for terme, domaine in domaines.items():
        if terme in m:
            data.setdefault("centres_interet", [])
            if domaine not in data["centres_interet"]:
                data["centres_interet"].append(domaine)

    if re.search(r"\bterminale\b", m):
        data["niveau"] = "terminale_generale"
    elif re.search(r"\b(bac\+?[1-5])\b", m):
        niveau = re.search(r"\bbac\+?([1-5])\b", m)
        data["niveau"] = f"bac+{niveau.group(1)}"
    elif re.search(r"\b(l3|licence 3|3e annee de but|but 3)\b", m):
        data["niveau"] = "bac+3"
    elif re.search(r"\b(m1|master 1)\b", m):
        data["niveau"] = "bac+4"
    elif re.search(r"\b(m2|master 2)\b", m):
        data["niveau"] = "bac+5"

    ville = re.search(r"\b(?:a|sur|dans la region de)\s+([A-ZÀ-Ü][A-Za-zÀ-ÿ -]{2,40})", maj)
    if ville and ville.group(1).lower() not in {"la recherche", "mon parcours"}:
        data["region"] = ville.group(1).strip()
    return ProfilEtudiant(**data)


def intention_evidente(message: str) -> str | None:
    """Route les demandes explicites avant de laisser le LLM décider."""
    m = _normaliser_phrase(message)

    # Demandes clairement hors périmètre du MVP
    hors_perimetre = [
        r"\b(formation continue|cpf|compte personnel de formation)\b",
        r"\b(france travail|demandeur d emploi|reconversion professionnelle)\b",
        r"\b(stage|offre d emploi|candidature|cv|entretien d embauche)\b",
    ]
    if any(re.search(motif, m) for motif in hors_perimetre):
        return "hors_perimetre"

    # Actualité et demandes sportives : ne pas les envoyer vers discussion.
    hors_sujet = [
        r"\b(match de foot|match de football|resultat sportif|actualite sportive)\b",
        r"\b(qui a gagne|score du match|classement du championnat)\b",
    ]
    if any(re.search(motif, m) for motif in hors_sujet):
        return "hors_sujet"

    motifs = {
        "aides": r"\b(bourses?|crous|aide financiere|aides financieres|apl|mobili jeune|logement etudiant|aide au logement)\b",
        "metiers": r"\b(metier|metiers|salaire|salaires|debouches|missions professionnelles|que fait un)\b",
        "formations": (
            r"\b(formation|formations|masters?|licences?|bts|but|infirmier|infirmiere|ifsi|kinesitherapie|kinesitherapeute|"
            r"ecole d ingenieur|parcoursup|mon master|cursus|"
            r"kinesitherapie|kinesitherapeute|medecine|infirmier|"
            r"orthophoniste|ergotherapeute|etudes de sante)\b"
        ),
        "parcours": r"\b(reorientation|reorienter|poursuite d etudes|orientation|passerelle)\b",
    }

    for skill, motif in motifs.items():
        if re.search(motif, m):
            return skill

    return None
