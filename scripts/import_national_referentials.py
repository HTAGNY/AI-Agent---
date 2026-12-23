"""
Télécharge les exports ouverts de référence via l'API data.gouv.fr puis les transforme
en fiches documentaires RAG. À lancer depuis la racine du projet.
Les fichiers bruts restent dans data/raw; les fiches indexables vont dans data/processed/{formations,metiers}.
"""
from __future__ import annotations
import csv, io, json, os, re, sys, zipfile, hashlib
from pathlib import Path
from datetime import date
from urllib.parse import urlparse
import requests

ROOT=Path(__file__).resolve().parents[2]
RAW=ROOT/"data"/"raw"
PROCESSED=ROOT/"data"/"processed"
TODAY=date.today().isoformat()
DATASETS={
 "ideo":{"slug":"ideo-formations-initiales-en-france","domain":"formations","keywords":["json","csv","xml"]},
 "parcoursup":{"slug":"cartographie-des-formations-parcoursup","domain":"formations","keywords":["csv","json"]},
 "rome":{"slug":"repertoire-operationnel-des-metiers-et-des-emplois-rome","domain":"metiers","keywords":["csv","json","zip"]},
 "rncp":{"slug":"repertoire-national-des-certifications-professionnelles-et-repertoire-specifique","domain":"formations","keywords":["zip","csv","xml"]},
}
S=requests.Session(); S.headers.update({"User-Agent":"NEXT-STEP-student-project/0.15 (+educational open-data reuse)"})

def slugify(s):
    s=re.sub(r"[^a-zA-Z0-9_-]+","-",str(s)).strip("-").lower()
    return s[:90] or "record"

def dataset_resources(slug):
    url=f"https://www.data.gouv.fr/api/1/datasets/{slug}/"
    r=S.get(url,timeout=45); r.raise_for_status()
    data=r.json()
    return data.get("resources",[]), data

def choose_resources(resources, keywords):
    # Garde une ressource par format prioritaire, préfère la plus récente / volumineuse.
    found=[]
    for fmt in keywords:
        candidates=[]
        for r in resources:
            u=r.get("url") or ""
            title=(r.get("title") or "").lower()
            f=(r.get("format") or Path(urlparse(u).path).suffix.lstrip(".")).lower()
            if f==fmt and u.startswith("http") and not r.get("title","").lower().startswith(("documentation","dictionnaire","xsd")):
                candidates.append(r)
        if candidates:
            candidates.sort(key=lambda x:(x.get("last_modified") or x.get("created_at") or "",x.get("filesize") or 0),reverse=True)
            found.append(candidates[0])
    return found

def download(resource, dest):
    url=resource["url"]; dest.parent.mkdir(parents=True,exist_ok=True)
    with S.get(url,stream=True,timeout=(30,180)) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(1024*1024):
                if chunk: f.write(chunk)
    return dest.stat().st_size

def rows_from_file(path):
    ext=path.suffix.lower()
    if ext==".zip":
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith("/"): continue
                suf=Path(n).suffix.lower()
                if suf in (".csv",".json",".xml",".txt"):
                    tmp=io.BytesIO(z.read(n))
                    yield from rows_from_stream(tmp,suf,n)
    elif ext in (".csv",".json",".xml",".txt"):
        with path.open("rb") as f: yield from rows_from_stream(f,ext,path.name)

def rows_from_stream(stream,ext,name):
    raw=stream.read()
    if ext==".csv":
        text=raw.decode("utf-8-sig",errors="replace")
        sample=text[:10000]
        try: dialect=csv.Sniffer().sniff(sample,delimiters=";,\t|")
        except csv.Error: dialect=csv.excel
        reader=csv.DictReader(io.StringIO(text),dialect=dialect)
        for row in reader:
            yield {str(k):str(v) for k,v in row.items() if k and v not in (None,"")}
    elif ext==".json":
        try: obj=json.loads(raw.decode("utf-8-sig"))
        except Exception: return
        if isinstance(obj,dict):
            if isinstance(obj.get("results"),list): obj=obj["results"]
            elif isinstance(obj.get("items"),list): obj=obj["items"]
            else: obj=[obj]
        if isinstance(obj,list):
            for row in obj:
                if isinstance(row,dict): yield {str(k):str(v) for k,v in row.items() if v is not None}
    elif ext==".xml":
        # XML retained in raw archive; extraction is deliberately conservative.
        import xml.etree.ElementTree as ET
        try: root=ET.fromstring(raw)
        except Exception: return
        for el in root.iter():
            if len(el):
                row={c.tag.split("}")[-1]:" ".join(c.itertext()).strip() for c in el if " ".join(c.itertext()).strip()}
                if row: yield row
    elif ext==".txt":
        for line in raw.decode("utf-8-sig",errors="replace").splitlines():
            if len(line.strip())>40: yield {"texte":line.strip()}

def compact(row, max_chars=9000):
    parts=[]
    for k,v in row.items():
        val=re.sub(r"\s+"," ",str(v)).strip()
        if val: parts.append(f"{k}: {val}")
    return "\n".join(parts)[:max_chars]

def ingest():
    summary=[]
    for key,cfg in DATASETS.items():
        print(f"\n[{key}] lecture du catalogue data.gouv.fr…")
        try:
            resources,meta=dataset_resources(cfg["slug"])
            selected=choose_resources(resources,cfg["keywords"])
            if not selected:
                print("  Aucun export compatible détecté; voir le journal.")
                continue
            for res in selected:
                title=res.get("title") or key
                ext=(res.get("format") or Path(urlparse(res["url"]).path).suffix.lstrip(".") or "bin").lower()
                fname=slugify(title)+("." + ext if not ext.startswith(".") else ext)
                dest=RAW/key/fname
                if dest.exists() and dest.stat().st_size>0:
                    size=dest.stat().st_size; print(f"  déjà présent: {fname} ({size:,} octets)")
                else:
                    size=download(res,dest); print(f"  téléchargé: {fname} ({size:,} octets)")
                if ext not in ("csv","json","xml","txt","zip"): continue
                count=0
                outdir=PROCESSED/cfg["domain"]/f"ref_{key}"
                outdir.mkdir(parents=True,exist_ok=True)
                for i,row in enumerate(rows_from_file(dest)):
                    body=compact(row)
                    if len(body)<25: continue
                    ident=hashlib.sha1((key+body).encode()).hexdigest()[:16]
                    title_field=next((v for k,v in row.items() if any(t in k.lower() for t in ("intitul","libelle","nom","metier","formation","appellation")) and len(v)<250),f"{key} – enregistrement {i+1}")
                    doc={"title":str(title_field),"organisation":meta.get("organization",{}).get("name") or meta.get("owner",{}).get("name") or key,
                         "url":res["url"],"checked_on":TODAY,"content":body,
                         "dataset":key,"record_id":ident,"licence":meta.get("license","non précisée")}
                    (outdir/f"{ident}.json").write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding="utf-8")
                    count+=1
                print(f"  fiches RAG créées: {count:,}")
                summary.append({"dataset":key,"resource":title,"file":str(dest.relative_to(ROOT)),"bytes":size,"rag_records":count})
        except Exception as e:
            print(f"  ERREUR {key}: {type(e).__name__}: {e}")
            summary.append({"dataset":key,"error":str(e)})
    (ROOT/"data"/"raw"/"import_report.json").write_text(json.dumps({"date":TODAY,"results":summary},ensure_ascii=False,indent=2),encoding="utf-8")
    print("\nRapport: data/raw/import_report.json")
    print("Les exports bruts sont conservés dans data/raw; les fiches RAG dans data/processed.")
if __name__=="__main__": ingest()
