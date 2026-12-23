"""Importe un export CSV/JSON officiel téléchargé manuellement depuis ONISEP / France Travail.

Usage : python scripts/import_catalogues_officiels.py --type formations --input chemin
Les fichiers sources volumineux ne sont pas inclus dans Git; consulter data/sources/README.md.
"""
import argparse, csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def rows(path: Path):
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            for key in ("items", "results", "data", "records"):
                if isinstance(data.get(key), list): return data[key]
        return data if isinstance(data, list) else []
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f: return list(csv.DictReader(f, delimiter=";" if ";" in f.readline() else ","))
    raise SystemExit("Format pris en charge : CSV ou JSON. Pour XML/XLSX, convertir depuis l'export officiel.")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--type", choices=["formations", "metiers"], required=True); ap.add_argument("--input", required=True); args=ap.parse_args()
    source=Path(args.input); data=rows(source)
    if not data: raise SystemExit("Aucune ligne trouvée dans le fichier source.")
    out=ROOT/"data"/"raw"/args.type; out.mkdir(parents=True, exist_ok=True)
    target=out/(source.stem+"_source.json")
    target.write_text(json.dumps({"source_file":source.name,"imported_rows":len(data),"items":data},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Import brut terminé : {len(data)} lignes -> {target.relative_to(ROOT)}")
    print("Étape suivante : mapper les champs dans le schéma métier avant de publier dans data/processed.")
if __name__ == "__main__": main()
