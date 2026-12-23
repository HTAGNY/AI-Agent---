from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_registre_limite_aux_skills_du_mvp():
    from orientation.skills.registre import SKILLS
    assert {"formations", "metiers", "aides", "parcours", "discussion", "suivi"} == set(SKILLS)
    assert not {"emploi", "stages", "alternance", "administratif"} & set(SKILLS)


def test_prompt_de_routage_annonce_les_limites_du_mvp():
    from orientation.llm.client import CONSIGNE_ANALYSE
    assert "hors périmètre" in CONSIGNE_ANALYSE
    assert "formations" in CONSIGNE_ANALYSE and "metiers" in CONSIGNE_ANALYSE and "aides" in CONSIGNE_ANALYSE
