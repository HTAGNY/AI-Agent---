"""Les outils métier, et la fonction qui les enregistre dans le registre."""
from orientation.knowledge.catalogue import charger_formations, charger_metiers, mots, normaliser, rechercher_passages
from orientation.schemas import RechercheFormations, RechercheTexte
from orientation.tools.registre import RegistreOutils, Tool
from orientation.schemas import EnregistrerFavoris, Formation, Metier, Passage, RechercheFormations, RechercheTexte
from orientation.services.profil import ajouter_favoris
from orientation.services import preferences as service_preferences

def _normaliser_region(value: str) -> str:
    from orientation.knowledge.catalogue import normaliser
    return normaliser(value).replace("-", " ").strip()


def rechercher_formations(e: RechercheFormations):
    """Recherche prudente : région et niveau sont des filtres, jamais de simples bonus."""
    formations = charger_formations()
    res = [f for f in formations if f.domaine == e.domaine]
    if e.niveau_entree:
        res = [f for f in res if f.niveau_entree == e.niveau_entree]
    if e.alternance is not None:
        res = [f for f in res if f.alternance is e.alternance]
    if e.region:
        cible = _normaliser_region(e.region)
        res = [f for f in res if cible in _normaliser_region(f.region) or cible in _normaliser_region(f.ville)]
    pref = service_preferences.charger(e.session) if e.session else {}
    regions_pref = pref.get("regions", [])
    if not e.region and regions_pref:
        regions = [_normaliser_region(r) for r in regions_pref]
        res = [f for f in res if any(r in _normaliser_region(f.region) or r in _normaliser_region(f.ville) for r in regions)]
    types_pref = pref.get("types_formation", [])
    if types_pref:
        res = [f for f in res if f.type.casefold() in {t.casefold() for t in types_pref}]
    from orientation.knowledge.catalogue import normaliser
    domaines_exclus = [normaliser(str(x)) for x in pref.get("domaines_exclus", [])]
    mots_exclus = [normaliser(str(x)) for x in pref.get("mots_exclus", [])]
    res = [f for f in res if not any(x in normaliser(f.nom + " " + f.domaine) for x in domaines_exclus + mots_exclus)]
    uniques = {}
    for formation in res:
        uniques.setdefault(formation.id, formation)
    res = list(uniques.values())
    if pref.get("alternance") is not None:
        res = [f for f in res if f.alternance is pref["alternance"]]
    return res[:e.limite]


def rechercher_metiers(e: RechercheTexte):
    q = mots(e.question)
    synonymes = {
        "data": {"donnees", "analyst", "scientist", "statistique"},
        "donnees": {"data", "analyst", "scientist"},
        "scientist": {"data", "donnees", "statistique", "machine", "learning"},
        "infirmiere": {"infirmier", "soins", "patient", "hopital"},
        "infirmier": {"infirmiere", "soins", "patient", "hopital"},
        "sante": {"medical", "soins", "patient", "hopital", "infirmier", "kinesitherapeute", "aide", "soignant"},
        "medical": {"sante", "soins", "patient", "hopital"},
        "soins": {"sante", "medical", "infirmier", "infirmiere"},
        "ia": {"intelligence", "artificielle", "machine", "learning"},
        "salaire": {"remuneration", "paie", "revenu"},
        "missions": {"activites", "taches", "competences"},
        "ingenieur": {"ingenierie", "conception", "technique"},
    }
    q_etendu = set(q)
    for mot in q:
        q_etendu.update(synonymes.get(mot, set()))
    scores = []
    for metier in charger_metiers():
        termes = mots(metier.nom + " " + metier.description + " " + metier.domaine + " " + " ".join(metier.competences))
        score = len(q_etendu & termes)
        if score:
            scores.append((score, metier))
    scores.sort(key=lambda x: (-x[0], x[1].nom))
    # Si la demande est explicitement centrée sur la santé, ne pas proposer
    # un métier sans rapport simplement parce qu'il partage un mot générique.
    if {"sante", "medical", "infirmier", "infirmiere", "soins"} & q:
        scores = [(score, metier) for score, metier in scores if metier.domaine == "sante"]
    if {"scientist", "data"} <= q or "scientist" in q:
        scores = [(score, metier) for score, metier in scores
                  if "data scientist" in normaliser(metier.nom) or "data science" in normaliser(metier.description)]
    return [m for _, m in scores[:e.limite]]


def rechercher_aides(e: RechercheTexte):
    return rechercher_passages(e.question, e.limite, domaine=e.domaine or "general")

def enregistrer_favoris(e: EnregistrerFavoris):
    connues = {f.id for f in charger_formations()}
    inconnues = [i for i in e.formation_ids if i not in connues]
    if inconnues:
        raise ValueError(f"formations inconnues : {inconnues}")
    return ajouter_favoris(e.session, e.formation_ids)

def creer_registre() -> RegistreOutils:
    reg = RegistreOutils()
    reg.enregistrer(Tool("rechercher_formations", RechercheFormations, rechercher_formations, sortie=list[Formation]))
    reg.enregistrer(Tool("rechercher_metiers", RechercheTexte, rechercher_metiers, sortie=list[Metier]))
    reg.enregistrer(Tool("rechercher_aides", RechercheTexte, rechercher_aides, sortie=list[Passage]))
    reg.enregistrer(Tool("enregistrer_favoris", EnregistrerFavoris, enregistrer_favoris, approbation=True, sortie=int))
    return reg