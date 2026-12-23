import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

from functools import lru_cache


from orientation.schemas import Formation, Metier, Passage

DATA = Path(__file__).resolve().parents[3] / "data" / "processed"
MOTS_VIDES = {"le","la","les","un","une","des","de","du","et","ou","a","au","aux","en","pour","par","sur","avec","je","j","ai","mon","ma","mes","est","qui","que","quoi","quel","quelle","quels","quelles","comment","peux","faire","il","elle","on","dans","ce","ces","qu","pas","ne","me","moi","tu","vous","est-ce","y","il"}

def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c))

def mots(texte: str) -> set[str]:
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in MOTS_VIDES and len(m)>2}

def _charger_catalogue(dossier: str, fichier: str, modele):
    chemin = DATA / dossier / fichier
    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    elements = contenu.get("items", contenu) if isinstance(contenu, dict) else contenu
    return [modele(**{k:v for k,v in item.items() if k in modele.model_fields}) for item in elements]

def charger_formations():
    return _charger_catalogue("formations","catalogue_formations.json",Formation)

def charger_metiers():
    return _charger_catalogue("metiers","catalogue_metiers.json",Metier)

def charger_passages_aides():
    """Charge les fiches documentaires des trois domaines avec provenance."""
    passages=[]
    for domaine in ("aides", "formations", "metiers"):
        dossier = DATA / domaine
        if not dossier.exists():
            continue
        for fichier in sorted(dossier.glob("*.json")):
            fiche=json.loads(fichier.read_text(encoding="utf-8"))
            if not isinstance(fiche, dict) or not fiche.get("content"):
                continue
            for paragraphe in fiche["content"].split("\n\n"):
                passages.append({"titre":fiche.get("title", fichier.stem),
                    "organisme":fiche.get("organisation", "Source à vérifier"),
                    "url":fiche.get("url", ""), "verifie_le":fiche.get("checked_on", ""),
                    "texte":paragraphe, "fichier":fichier.stem, "domaine":domaine})
    return passages

DOMAINES = {
 "aides": {"bourse","crous","logement","apl","als","mobili","cej","aide","aides","apprenti","alternance","ressources","financiere","financier","etudiant"},
 "emploi": {"emploi","travail","cv","candidature","entretien","recrutement","premier","job","lettre","motivation","stage","alternance","competence"},
 "administratif": {"demarche","administratif","demenagement","adresse","inscription","france","travail","caf","impot","impots","carte","identite","dossier","justificatif"}
}
def _domain_compatible(p, domaine):
    if domaine in (None,"general"): return True
    if p.get("domaine") == domaine: return True
    f=p["fichier"]
    if domaine=="aides":
        return p.get("domaine") == "aides" or any(x in f for x in ("bourse","dse","aids","housing","mobili","cej","apprentice","alternance"))
    if domaine in ("formations", "metiers"):
        return p.get("domaine") == domaine
    if domaine=="emploi":
        return any(x in f for x in ("first_job","guidance","alternance","cej","apprentice"))
    if domaine=="administratif":
        return any(x in f for x in ("moving","dse","france_services","bourse","student_aids","apprentice","mobili"))
    return True

def rechercher_passages(question: str, limite: int, seuil: float=0.16, domaine: str="general"):
    """Recherche lexicale hybride : recouvrement, termes rares et expressions exactes.
    Le score n'est pas présenté comme une similarité vectorielle.
    """
    q=mots(question)
    if not q: return []
    docs=charger_passages_aides()
    df=Counter()
    for p in docs:
        df.update(q & mots(p["titre"]+" "+p["texte"]))
    ranked=[]
    for p in docs:
        if not _domain_compatible(p,domaine): continue
        terms=mots(p["titre"]+" "+p["texte"])
        overlap=q & terms
        if not overlap: continue
        coverage=len(overlap)/len(q)
        rarity=sum(1/(1+df[t]) for t in overlap)/len(q)
        phrase=0.08 if normaliser(question).strip() in normaliser(p["texte"]) else 0
        score=0.78*coverage+0.22*rarity+phrase
        if score>=seuil:
            ranked.append((score,p))
    ranked.sort(key=lambda x:x[0],reverse=True)
    return [Passage(**{k:v for k,v in p.items() if k in Passage.model_fields},score=round(sc,3))
            for sc,p in ranked[:limite]]

@lru_cache(maxsize=1)
def vocabulaire_du_corpus() -> frozenset:
    """Tous les mots présents dans les fiches (calculé une seule fois, puis gardé en mémoire)."""
    vocab = set()
    for p in charger_passages_aides():
        vocab |= mots(p["titre"] + " " + p["texte"])
    return frozenset(vocab)


def mots_inconnus(question: str) -> set[str]:
    """Mots de la question qui n'apparaissent dans AUCUNE fiche."""
    return mots(question) - vocabulaire_du_corpus()
