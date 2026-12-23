"""Les outils métier, et la fonction qui les enregistre dans le registre."""
from orientation.knowledge.catalogue import charger_formations, charger_metiers, mots, rechercher_passages
from orientation.schemas import RechercheFormations, RechercheTexte
from orientation.tools.registre import RegistreOutils, Tool
from orientation.schemas import EnregistrerFavoris, RechercheFormations, RechercheTexte
from orientation.services.profil import ajouter_favoris
from orientation.services import preferences as service_preferences

def rechercher_formations(e: RechercheFormations):
    res = [f for f in charger_formations() if f.domaine == e.domaine]
    if e.niveau_entree:
        res = [f for f in res if f.niveau_entree == e.niveau_entree]
    if e.alternance:
        res = [f for f in res if f.alternance]
    pref = service_preferences.charger(e.session) if e.session else {}
    regions_pref = pref.get("regions", [])
    types_pref = pref.get("types_formation", [])
    if e.region:
        res.sort(key=lambda f: e.region.lower() not in (f.region + f.ville).lower())
    elif regions_pref:
        res.sort(key=lambda f: not any(r.lower() in (f.region + f.ville).lower() for r in regions_pref))
    if pref.get("alternance") is not None:
        res.sort(key=lambda f: f.alternance != pref["alternance"])
    if types_pref:
        res.sort(key=lambda f: f.type not in types_pref)
    return res[: e.limite]


def rechercher_metiers(e: RechercheTexte):
    q = mots(e.question)
    scores = [(len(q & mots(m.nom + " " + m.description + " " + m.domaine)), m) for m in charger_metiers()]
    return [m for s, m in sorted(scores, key=lambda x: -x[0]) if s > 0][: e.limite]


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
    reg.enregistrer(Tool("rechercher_formations", RechercheFormations, rechercher_formations))
    reg.enregistrer(Tool("rechercher_metiers", RechercheTexte, rechercher_metiers))
    reg.enregistrer(Tool("rechercher_aides", RechercheTexte, rechercher_aides))
    reg.enregistrer(Tool("enregistrer_favoris", EnregistrerFavoris, enregistrer_favoris, approbation=True))
    return reg