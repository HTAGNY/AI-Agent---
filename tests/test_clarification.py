import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.schemas import ProfilEtudiant
from orientation.services.conversation import completer_reponse_courte


def test_reponse_informatique_complete_domaine_en_attente():
    profil = completer_reponse_courte(
        "Informatique", {"skill": "formations", "question": "Quel domaine ?"}, ProfilEtudiant()
    )
    assert profil.centres_interet == ["informatique"]


def test_reponse_niveau_complete_niveau_en_attente():
    profil = completer_reponse_courte(
        "Bac+2", {"skill": "formations", "question": "Quel niveau ?"}, ProfilEtudiant()
    )
    assert profil.niveau == "bac+2"


def test_reponse_courte_hors_clarification_ne_modifie_pas_profil():
    profil = completer_reponse_courte("Informatique", None, ProfilEtudiant())
    assert profil.centres_interet == []
