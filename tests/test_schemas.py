import pytest
from pydantic import ValidationError

from orientation.schemas import ProfilEtudiant


def test_profil_vide_est_valide():
    profil = ProfilEtudiant()
    assert profil.niveau is None
    assert profil.specialites == []


def test_moyenne_hors_limites_refusee():
    with pytest.raises(ValidationError):
        ProfilEtudiant(moyenne=25)


def test_niveau_inconnu_refuse():
    with pytest.raises(ValidationError):
        ProfilEtudiant(niveau="CM2")


def test_niveau_manquant_detecte():
    assert "niveau" in ProfilEtudiant().champs_manquants()