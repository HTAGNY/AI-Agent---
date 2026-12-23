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
