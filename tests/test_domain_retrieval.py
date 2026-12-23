from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from orientation.knowledge.catalogue import rechercher_passages

def test_aid_retrieval_returns_relevant_bourse_source():
    results=rechercher_passages("conditions bourse étudiante DSE",4,domaine="aides")
    assert results
    assert any("bourse" in p.titre.lower() for p in results)

def test_employment_retrieval_does_not_return_bourse_only():
    results=rechercher_passages("conseils premier emploi CV candidature",4,domaine="emploi")
    assert results
    assert not all("bourse" in p.titre.lower() for p in results)
