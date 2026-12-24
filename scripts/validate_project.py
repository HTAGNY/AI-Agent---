"""Audit local reproductible avant livraison : JSON, catalogues, sources et tests."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"


def main():
    errors = []
    counts = {}
    for folder in (DATA / "formations", DATA / "metiers", DATA / "aides"):
        counts[folder.name] = 0
        for path in folder.glob("*.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict) and "content" in payload:
                    counts[folder.name] += 1
                elif isinstance(payload, dict):
                    items = payload.get("items", [])
                    counts[folder.name] += len(items)
                elif isinstance(payload, list):
                    counts[folder.name] += len(payload)
            except Exception as exc:
                errors.append(f"JSON invalide {path.relative_to(ROOT)}: {exc}")
    source_file = ROOT / "data" / "sources" / "sources_officielles.json"
    try:
        sources = json.loads(source_file.read_text(encoding="utf-8"))
        source_counts = {k: len(v) for k, v in sources.items() if isinstance(v, list)}
    except Exception as exc:
        source_counts = {}
        errors.append(f"Registre sources invalide: {exc}")
    print("Comptage des données:", counts)
    print("Registre des sources:", source_counts)
    if errors:
        print("ERREURS:", *errors, sep="\n- ")
        return 1
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
