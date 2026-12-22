"""Outils de `explorer_emploi` : commune, marché du travail et offres.

Seuls le métier et la ville partent vers ces services, jamais le profil.
"""
import html
import os
import re
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

from premierpas.guardrails import normaliser
from premierpas.outils.executeur import Outil
from premierpas.web import Web

URL_COMMUNES = "https://geo.api.gouv.fr/communes"
URL_MARCHE = ("https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
              "france-travail-offres-emploi-territoires/records")
URL_ADZUNA = "https://api.adzuna.com/v1/api/jobs/fr/search/1"
SKILLS_EMPLOI = frozenset({"explorer_emploi", "plan_action"})


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- 1. Commune ---------------------------------------------------------------

class EntreeCommune(Strict):
    ville: str = Field(min_length=2, max_length=100)


class Commune(BaseModel):
    nom: str
    code: str               # code Insee
    departement: str
    code_departement: str
    population: int = 0


class SortieCommune(BaseModel):
    communes: list[Commune]  # vide : inconnue ; plusieurs : demander laquelle


def _nom(texte: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", normaliser(texte)).strip()


def creer_trouver_commune(web: Web) -> Outil:
    def trouver(entree: EntreeCommune) -> dict[str, Any]:
        ville = re.sub(r"\s*\d+\s*(?:er|e|eme|ème)?\s*(?:arrondissement)?$", "", entree.ville)  # « Lyon 3e »
        ville = re.sub(r"^st(e?)[-. ]+", r"Saint\1-", ville, flags=re.I)  # « St-Étienne »
        brut = web.lire("communes", URL_COMMUNES, {
            "nom": ville, "fields": "nom,code,departement,population", "boost": "population", "limit": 10})
        exactes = sorted((c for c in brut if _nom(c["nom"]) == _nom(ville)), key=lambda c: -c.get("population", 0))
        # Un homonyme compte seulement s'il est comparable en taille : Saint-Denis
        # (93 et La Réunion) oui, les villages du même nom non.
        return {"communes": [
            {"nom": c["nom"], "code": c["code"], "departement": c["departement"]["nom"],
             "code_departement": c["departement"]["code"], "population": c.get("population", 0)}
            for c in exactes if c.get("population", 0) >= exactes[0].get("population", 0) / 5
        ][:4]}

    return Outil("trouver_commune", EntreeCommune, SortieCommune, trouver, SKILLS_EMPLOI)


# --- 2. Marché du travail -----------------------------------------------------

class EntreeMarche(Strict):
    code_departement: str = Field(pattern=r"^(\d{2,3}|2[AB])$")


class SortieMarche(BaseModel):
    trimestre: str
    offres_12_mois: int
    part_cdi: int | None                 # en %
    evolution_annuelle: float | None     # en %


def creer_tendance_marche(web: Web) -> Outil:
    def tendance(entree: EntreeMarche) -> dict[str, Any]:
        code = entree.code_departement
        lignes = web.lire("marche", URL_MARCHE, {
            "select": "trimestre,nombre,cdi", "order_by": "date desc", "limit": 5,
            "where": f"code_territoire='{code}' and code_departement='{code}' and code_categorie='TOFF-CUMUL12MOIS'",
        })["results"]
        actuel = lignes[0]
        annee, trimestre = actuel["trimestre"].split("T")
        avant = next((l for l in lignes if l["trimestre"] == f"{int(annee) - 1}T{trimestre}"), None)
        return {
            "trimestre": f"T{trimestre} {annee}", "offres_12_mois": actuel["nombre"],
            "part_cdi": round(100 * actuel["cdi"] / actuel["nombre"]) if actuel["cdi"] and actuel["nombre"] else None,
            "evolution_annuelle": round(100 * (actuel["nombre"] / avant["nombre"] - 1), 1)
            if avant and avant["nombre"] else None,
        }

    return Outil("tendance_marche", EntreeMarche, SortieMarche, tendance, SKILLS_EMPLOI)


# --- 3. Offres ----------------------------------------------------------------

class EntreeOffres(Strict):
    metier: str = Field(min_length=2, max_length=100)
    ville: str = Field(min_length=2, max_length=100)


class Offre(BaseModel):
    titre: str
    entreprise: str | None
    lieu: str | None
    contrat: str | None
    publiee_le: str | None
    url: str | None
    debutant: bool  # l'annonce vise explicitement un débutant


class SortieOffres(BaseModel):
    configure: bool = True   # False : aucune clé Adzuna
    fictif: bool = False     # True en mode rejeu
    offres: list[Offre] = []
    ecartees: int = 0


_EXPERIMENTE = re.compile(
    r"\bsenior\b|\bconfirme|\bexperimente|\blead\b|\bexpert|\bprincipal\b|\bhead of\b|\bdirect(?:eur|rice)\b"
    r"|(?:minimum|au moins|plus de)\s*(?:[3-9]|1\d)\s*ans|\b(?:[3-9]|1\d)\s*(?:ans|annees)\s*(?:minimum\s*)?d'experience"
)
_HORS_CIBLE = re.compile(r"\bstage\b|\bstagiaire\b|\balternan|\bapprenti")
_DEBUTANT = re.compile(r"\bjunior\b|\bdebutant|jeunes? diplome|premier emploi|sortie d'ecole")


def _propre(texte: str | None, longueur: int = 120) -> str | None:
    """Le texte d'une annonce vient d'un inconnu : ni balise, ni retour à la ligne."""
    sans_balise = re.sub(r"<[^>]*>", "", html.unescape(texte or ""))
    return re.sub(r"\s+", " ", sans_balise).strip()[:longueur] or None


def _lien_sur(url: str | None) -> str | None:
    lien = urlparse(url or "")
    hote = lien.hostname or ""
    return url if lien.scheme == "https" and re.search(r"(^|\.)adzuna\.(fr|com|co\.uk)$", hote) else None


def trier_offres(annonces: list[dict[str, Any]], nombre: int = 5) -> tuple[list[dict[str, Any]], int]:
    """Écarte ce qui n'est pas un premier emploi ; les annonces « débutant » passent devant."""
    gardees, vues, ecartees = [], set(), 0
    for a in annonces:
        titre = _propre(a.get("title"))
        entreprise = _propre((a.get("company") or {}).get("display_name"))
        texte = normaliser(f"{titre} {_propre(a.get('description'), 1000)}")
        # Un stage est repéré dans le titre seulement : une description peut dire « après un stage ».
        if not titre or _HORS_CIBLE.search(normaliser(titre)) or _EXPERIMENTE.search(texte):
            ecartees += 1
            continue
        cle = (normaliser(titre), normaliser(entreprise or ""))
        if cle in vues:  # même annonce republiée
            continue
        vues.add(cle)
        gardees.append({
            "titre": titre, "entreprise": entreprise, "lieu": _propre((a.get("location") or {}).get("display_name")),
            "contrat": {"permanent": "CDI", "contract": "CDD ou mission"}.get(a.get("contract_type")),
            "publiee_le": (a.get("created") or "")[:10] or None, "url": _lien_sur(a.get("redirect_url")),
            "debutant": _DEBUTANT.search(texte) is not None,
        })
    gardees.sort(key=lambda o: not o["debutant"])  # tri stable : garde l'ordre de pertinence
    return gardees[:nombre], ecartees


def creer_chercher_offres(web: Web) -> Outil:
    def chercher(entree: EntreeOffres) -> dict[str, Any]:
        cles = {"app_id": os.getenv("ADZUNA_APP_ID", ""), "app_key": os.getenv("ADZUNA_APP_KEY", "")}
        rejeu = web.mode == "rejeu"
        if not rejeu and not all(cles.values()):
            return {"configure": False}
        brut = web.lire("adzuna", URL_ADZUNA, {
            "what": entree.metier.lower(), "where": entree.ville, "results_per_page": 50, "max_days_old": 30,
        }, secrets=cles, enregistrable=False)  # une annonce expire : on ne l'archive pas
        offres, ecartees = trier_offres(brut.get("results", []))
        return {"fictif": rejeu, "offres": offres, "ecartees": ecartees}

    return Outil("chercher_offres", EntreeOffres, SortieOffres, chercher, SKILLS_EMPLOI)
