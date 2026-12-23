from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))

def test_memory_persists_transcript_and_facts(tmp_path, monkeypatch):
    from orientation.services import memoire
    monkeypatch.setattr(memoire, "DB", tmp_path/"memory.sqlite3")
    memoire.ajouter_tour("s1","user","Je préfère étudier en Île-de-France.")
    memoire.ajouter_tour("s1","assistant","Je le prends en compte.")
    memoire.sauvegarder_faits("s1",{"points_utilisateur":["Je préfère étudier en Île-de-France."]},"résumé")
    assert len(memoire.historique_complet("s1")) == 2
    assert memoire.charger_faits("s1")["facts"]["points_utilisateur"][0].startswith("Je préfère")
    memoire.effacer("s1")
    assert memoire.historique_complet("s1") == []

def test_registry_contains_new_domain_skills():
    from orientation.skills.registre import SKILLS
    assert {"formations", "metiers", "aides", "parcours", "discussion", "suivi"}.issubset(SKILLS)
    assert not {"administratif", "emploi", "stages", "alternance"}.intersection(SKILLS)
