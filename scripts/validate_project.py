"""Audit déterministe avant livraison : structure, modèle, catalogues et Skills."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from orientation.knowledge.catalogue import charger_formations, charger_metiers  # noqa: E402


def main() -> int:
    erreurs = []
    attendus = ["app/streamlit_app.py", "src/orientation/workflow/graphe.py", "README.md",
                "data/processed/formations/catalogue_formations.json",
                "data/processed/metiers/catalogue_metiers.json", "data/sources/sources_officielles.json",
                "src/orientation/skills/discussion.py", "src/orientation/skills/formations.py",
                "src/orientation/skills/metiers.py", "src/orientation/skills/aides.py",
                "src/orientation/services/memoire.py",
                "docs/sources_donnees_et_recette.md"]
    for rel in attendus:
        if not (ROOT / rel).is_file():
            erreurs.append(f"Fichier manquant : {rel}")
    client_source = (ROOT / "src/orientation/llm/client.py").read_text(encoding="utf-8")
    if 'os.getenv("OLLAMA_MODEL", "qwen2.5:3b")' not in client_source:
        erreurs.append("Le modèle par défaut n'est pas qwen2.5:3b")
    formations, metiers = charger_formations(), charger_metiers()
    if not formations:
        erreurs.append("Catalogue formations vide")
    if not metiers:
        erreurs.append("Catalogue métiers vide")
    skills_attendus = {"formations", "metiers", "aides", "suivi", "parcours", "discussion"}
    skills_disponibles = {p.stem for p in (ROOT / "src/orientation/skills").glob("*.py")}
    if not skills_attendus.issubset(skills_disponibles):
        erreurs.append(f"Fichiers de Skills manquants : {sorted(skills_attendus - skills_disponibles)}")
    try:
        json.loads((ROOT / "data/sources/sources_officielles.json").read_text(encoding="utf-8"))
    except Exception as exc:
        erreurs.append(f"Registre des sources invalide : {exc}")
    # Vérification JSON de chaque fiche documentaire.
    for f in (ROOT / "data/processed/aides").glob("*.json"):
        try:
            json.loads(f.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            erreurs.append(f"JSON invalide {f.name}: {exc}")
    if erreurs:
        print("AUDIT ÉCHOUÉ")
        print("\\n".join(f"- {e}" for e in erreurs))
        return 1
    print("AUDIT RÉUSSI")
    print("Modèle par défaut : qwen2.5:3b")
    print(f"Formations : {len(formations)} | Métiers : {len(metiers)} | Skills attendus : {len(skills_attendus)}")
    print(f"Fiches d'aides : {len(list((ROOT / 'data/processed/aides').glob('*.json')))} JSON valides")
    print("Mémoire SQLite : service présent; base créée à la première conversation")
    print("Sources et protocole de recette : documentés")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
