import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.knowledge.catalogue import charger_formations, charger_metiers  # noqa: E402
from orientation.services import preferences  # noqa: E402


def test_catalogues_separes_et_chargeables():
    assert len(charger_formations()) >= 1
    assert len(charger_metiers()) >= 1



def test_preferences_persistantes(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "DB", tmp_path / "preferences.sqlite3")
    preferences.sauvegarder("test-session", {"regions": ["Occitanie"], "alternance": True, "champ_inconnu": "ignore"})
    resultat = preferences.charger("test-session")
    assert resultat["regions"] == ["Occitanie"]
    assert resultat["alternance"] is True
    assert "champ_inconnu" not in resultat


def test_catalogues_sans_identifiants_dupliques():
    formations = charger_formations()
    metiers = charger_metiers()
    assert len({x.id for x in formations}) == len(formations)
    assert len({x.id for x in metiers}) == len(metiers)


def test_filtre_alternance_non_respecte_quand_false(tmp_path, monkeypatch):
    from orientation.tools import outils
    monkeypatch.setattr(outils.service_preferences, "DB", tmp_path / "preferences.sqlite3")
    resultats = outils.rechercher_formations(
        outils.RechercheFormations(domaine="psychologie", alternance=False, limite=5)
    )
    assert resultats
    assert all(not f.alternance for f in resultats)


def test_region_is_a_strict_filter(monkeypatch):
    from orientation.tools import outils
    resultats = outils.rechercher_formations(
        outils.RechercheFormations(domaine="informatique", region="Île-de-France", niveau_entree="bac+3", limite=5)
    )
    assert all("Île-de-France" in f.region or "Île-de-France" in f.ville for f in resultats)
    assert not any(f.ville == "Toulouse" for f in resultats)


def test_preferences_negatives_excluent_les_formations(tmp_path, monkeypatch):
    from orientation.tools import outils
    monkeypatch.setattr(outils.service_preferences, "DB", tmp_path / "preferences.sqlite3")
    outils.service_preferences.sauvegarder("s1", {"mots_exclus": ["cybersecurite"]})
    resultats = outils.rechercher_formations(
        outils.RechercheFormations(domaine="informatique", session="s1", limite=5)
    )
    assert all("cyber" not in f.nom.casefold() for f in resultats)


def test_catalogue_metiers_contient_des_metiers_de_sante():
    from orientation.tools.outils import rechercher_metiers
    from orientation.schemas import RechercheTexte
    resultats = rechercher_metiers(RechercheTexte(question="Quels métiers dans la santé ?", limite=5))
    assert resultats
    assert all(m.domaine == "sante" for m in resultats)


def test_recherche_data_scientist_ne_propose_pas_developpeur_generique():
    from orientation.tools.outils import rechercher_metiers
    from orientation.schemas import RechercheTexte
    resultats = rechercher_metiers(RechercheTexte(question="data scientist", limite=5))
    assert resultats
    assert all("data scientist" in m.nom.casefold() for m in resultats)
