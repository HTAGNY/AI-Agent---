import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.knowledge.catalogue import charger_formations
from orientation.services.conversation import extraire_contexte_etudiant


def test_catalogue_couvre_domaines_varies():
    formations = charger_formations()
    domaines = {f.domaine for f in formations}
    assert len(formations) >= 40
    assert {"droit", "sante", "ingenierie", "informatique", "arts",
            "architecture", "education", "agriculture", "environnement"} <= domaines


def test_catalogue_ne_presente_pas_parcours_generiques_comme_offres_verifiees():
    generiques = [f for f in charger_formations() if f.source_type == "parcours_orientation_generique"]
    assert generiques
    assert all(f.verification_requise for f in generiques)
    assert all(f.region == "National" for f in generiques)


def test_extraction_domaine_droit():
    profil = extraire_contexte_etudiant("Je souhaite faire du droit après le bac")
    assert "droit" in profil.centres_interet


def test_extraction_domaine_sante():
    profil = extraire_contexte_etudiant("Je veux faire des études de santé, plutôt paramédical")
    assert "sante" in profil.centres_interet


def test_extraction_domaines_arts_et_environnement():
    profil = extraire_contexte_etudiant("Je m'intéresse au design et à l'environnement")
    assert "arts" in profil.centres_interet
    assert "environnement" in profil.centres_interet
