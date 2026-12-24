import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.services.conversation import extraire_contexte_etudiant, intention_evidente


def test_but_sciences_donnees_detecte_formation_niveau_et_domaine():
    profil = extraire_contexte_etudiant(
        "Bonjour, je suis à la recherche de ma prochaine formation après un BUT en sciences des données."
    )
    assert profil.formation_actuelle == "BUT"
    assert profil.niveau == "bac+3"
    assert "informatique" in profil.centres_interet


def test_intention_formation_detectee_dans_formulation_naturelle():
    assert intention_evidente(
        "Je suis à la recherche de ma prochaine formation après un BUT."
    ) == "formations"


def test_intention_aide_prioritaire_sur_demande_bourse():
    assert intention_evidente("Quelles bourses étudiantes existent ?") == "aides"


def test_pas_de_profil_invente_si_aucune_information():
    profil = extraire_contexte_etudiant("Bonjour, j'aimerais discuter de mon avenir.")
    assert profil.niveau is None
    assert profil.centres_interet == []
    assert profil.region is None


def test_data_scientist_detecte_domaine_informatique_sans_question_supplementaire():
    profil = extraire_contexte_etudiant(
        "Je cherche une formation dans la data pour devenir data scientist."
    )
    assert "informatique" in profil.centres_interet
    assert intention_evidente(
        "Je cherche une formation dans la data pour devenir data scientist."
    ) == "formations"


def test_demande_infirmiere_route_vers_formations():
    assert intention_evidente(
        "Je veux devenir infirmière après la terminale, quelle formation choisir ?"
    ) == "formations"
