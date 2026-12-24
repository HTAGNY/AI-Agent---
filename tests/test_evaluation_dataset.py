"""Contrats du jeu de scénarios d'évaluation du Domain Specific Agent Harness."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_scenarios_are_annotated_and_have_dev_test_split():
    scenarios = json.loads((ROOT / "evaluation" / "scenarios.json").read_text(encoding="utf-8"))
    assert len(scenarios) >= 20
    assert sum(s.get("split") == "dev" for s in scenarios) >= 8
    assert sum(s.get("split") == "test" for s in scenarios) >= 12
    ids = [s["id"] for s in scenarios]
    assert len(ids) == len(set(ids))
    for scenario in scenarios:
        assert scenario["split"] in {"dev", "test"}
        assert scenario["turns"] and all(isinstance(t, str) and t.strip() for t in scenario["turns"])
        assert scenario["attendu"]["comportements"]
        assert "max_outils" in scenario["attendu"]
