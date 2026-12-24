import json
import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

from orientation.schemas import Formation, Metier, Passage

DATA = Path(__file__).resolve().parents[3] / "data" / "processed"
MOTS_VIDES = {"le","la","les","un","une","des","de","du","et","ou","a","au","aux","en","pour","par","sur","avec","je","j","ai","mon","ma","mes","est","qui","que","quoi","quel","quelle","quels","quelles","comment","peux","faire","il","elle","on","dans","ce","ces","qu","pas","ne","me","moi","tu","vous","est-ce","y","il",
            # verbes et mots très fréquents dans les questions, sans valeur pour la recherche
            "veux","voudrais","voudraient","savoir","suis","sommes","existe","existent","existe-t-il","avoir",
            "peut","peuvent","pourrais","etre","sont","mais","plus","tres","aussi","quand","dois","faut","bien","merci"}

def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c))

def mots(texte: str) -> set[str]:
    return {m for m in re.findall(r"[a-z0-9]+", normaliser(texte)) if m not in MOTS_VIDES and len(m)>2}


def racine(mot: str) -> str:
    """Racine simplifiée (6 premières lettres) : « restaurant » et « restauration » deviennent « restau »."""
    return mot[:6]


def racines(texte: str) -> set[str]:
    return {racine(m) for m in mots(texte)}

def _charger_catalogue(dossier: str, fichier: str, modele):
    chemin = DATA / dossier / fichier
    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    elements = contenu.get("items", contenu) if isinstance(contenu, dict) else contenu
    # Certains imports répètent un même identifiant (variantes ou doublons de fichiers).
    # On conserve l'enregistrement le plus informatif pour éviter les propositions répétées.
    uniques = {}
    for item in elements:
        ident = item.get("id")
        richesse = sum(bool(v) for v in item.values()) + len(str(item.get("nom", ""))) + len(str(item.get("description", "")))
        if ident not in uniques or richesse > uniques[ident][0]:
            uniques[ident] = (richesse, item)
    return [modele(**{k:v for k,v in item.items() if k in modele.model_fields})
            for _, item in uniques.values()]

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

@lru_cache(maxsize=1)
def _index():
    """Index calculé une seule fois : racines de chaque passage et poids de rareté (IDF) de chaque racine."""
    docs = charger_passages_aides()
    racines_docs = [racines(p["texte"]) for p in docs]
    racines_titres = [racines(p["titre"]) for p in docs]
    df = Counter()
    for r_texte, r_titre in zip(racines_docs, racines_titres):
        df.update(r_texte | r_titre)
    n = len(docs)
    idf = {r: math.log(1 + n / f) for r, f in df.items()}
    return docs, racines_docs, racines_titres, idf


def rechercher_passages(question: str, limite: int, seuil: float = 0.16, domaine: str = "general"):
    """Recherche lexicale pondérée (type TF-IDF simplifié).

    - Les mots RARES comptent plus que les mots fréquents : « handicap » pèse plus que « étudiant ».
    - On compare des racines : « restaurant » retrouve « restauration ».
    - Un mot présent dans le TITRE d'une fiche compte double (le titre résume le sujet).
    Le score va de 0 à 1 : part du « poids » de la question retrouvée dans le passage.
    """
    docs, racines_docs, racines_titres, idf = _index()
    q = racines(question)
    if not q:
        return []
    poids_max = max(idf.values(), default=1.0)
    poids_question = sum(idf.get(r, poids_max) for r in q)   # mot inconnu du corpus = poids maximal
    classement = []
    for p, r_texte, r_titre in zip(docs, racines_docs, racines_titres):
        if not _domain_compatible(p, domaine):
            continue
        dans_texte = q & r_texte
        dans_titre = q & r_titre
        if not (dans_texte or dans_titre):
            continue
        poids = sum(idf[r] for r in dans_texte | dans_titre) + 0.5 * sum(idf[r] for r in dans_titre)
        score = min(poids / poids_question, 1.0)
        if score >= seuil:
            classement.append((score, p))
    classement.sort(key=lambda x: x[0], reverse=True)
    # Diversité : au plus 2 paragraphes par fiche, pour ne pas remplir la réponse avec une seule source
    retenus, par_fiche = [], Counter()
    for sc, p in classement:
        if par_fiche[p["fichier"]] < 2:
            retenus.append((sc, p))
            par_fiche[p["fichier"]] += 1
        if len(retenus) == limite:
            break
    return [Passage(**{k: v for k, v in p.items() if k in Passage.model_fields}, score=round(sc, 3))
            for sc, p in retenus]


@lru_cache(maxsize=1)
def vocabulaire_du_corpus() -> frozenset:
    """Toutes les racines présentes dans les fiches (calculé une seule fois)."""
    _, racines_docs, racines_titres, _ = _index()
    return frozenset().union(*racines_docs, *racines_titres)


def mots_inconnus(question: str) -> set[str]:
    """Mots de la question dont la racine n'apparaît dans AUCUNE fiche."""
    vocab = vocabulaire_du_corpus()
    return {m for m in mots(question) if racine(m) not in vocab}
