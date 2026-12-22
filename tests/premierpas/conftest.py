"""Aucun test ne doit appeler Internet ni Ollama, ni toucher aux données de la personne."""
import urllib.request

import pytest


@pytest.fixture(autouse=True)
def isolement(monkeypatch, tmp_path):
    def refuser(requete, *args, **kwargs):
        raise AssertionError("Appel réseau pendant un test")
    monkeypatch.setattr(urllib.request, "urlopen", refuser)
    for variable in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "PREMIERPAS_WEB"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("PREMIERPAS_MEMOIRE", str(tmp_path / "memoire"))  # jamais la vraie mémoire
