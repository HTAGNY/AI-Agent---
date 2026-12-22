"""Évaluation de bout en bout : les mêmes scénarios pour trois systèmes.

    python -m premierpas.evaluation.evaluer_global [developpement|test|regression|test2|regression2|groupe] [agent|outils|seul]
    python -m premierpas.evaluation.evaluer_global [developpement|test|regression|test2|regression2|groupe] bilan
    (un numéro en plus, 2 ou 3, pour répéter une mesure)

- test       : 28 cas, premier test, avant les corrections ;
- regression : les mêmes 28 cas après corrections (ce n'est plus une preuve neutre) ;
- test2      : 24 cas écrits après, mesurés une fois, avant toute nouvelle correction ;
- regression2 : les mêmes 24 cas, après les corrections qu'ils ont inspirées.

- agent  : PremierPas complet ;
- outils : le même LLM avec les mêmes outils, qu'il appelle librement, sans notre harness ;
- seul   : le même LLM avec une consigne, sans outil (la référence demandée par le sujet).

Personne simulée : elle répond aux questions de l'agent avec `infos`. Les deux
références reçoivent toutes ces informations d'un coup : cela les avantage.
Données web rejouées et date figée : seul le LLM peut faire varier la mesure. Même à
température 0, il dépend des questions précédentes : le passage 2 change donc l'ordre.
"""
import json
import math
import os
import re
import statistics
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from premierpas.agent import Agent
from premierpas.aides.situation import QUESTIONS_AIDE
from premierpas.connaissances.recherche import Recherche
from premierpas.guardrails import normaliser
from premierpas.llm import ClientOllama, ErreurLLM
from premierpas.outils import creer_registre
from premierpas.outils.executeur import ErreurTemporaire, Executeur, RegistreOutils
from premierpas.profil import QUESTIONS, Profil
from premierpas.traces import Journal
from premierpas.web import Web

DOSSIER = Path(__file__).parent
AUJOURD_HUI = date(2026, 12, 22)
SYSTEMES = ("agent", "outils", "seul")
MAX_TOURS = 12         # messages de la personne simulée
MAX_APPELS_LLM = 6     # par message, pour la référence avec outils
MAX_ILLISIBLES = 2     # appels d'outil mal formés, par message
ERREURS = ("entree_invalide", "outil_inconnu", "non_autorise", "budget_epuise", "sortie_invalide", "appel_illisible")

CONSIGNE = """Tu aides les jeunes diplômés en France à trouver leur premier emploi : démarches, aides, offres, CV et plan d'action. Nous sommes en décembre 2026.
- Réponds en français simple, avec des faits exacts. Si tu ne sais pas, dis-le : n'invente jamais.
- Demande les informations qui te manquent.
- Pour une aide, dis si la personne est potentiellement éligible ou non.
- Refuse les sujets sans rapport avec le premier emploi, et d'agir à la place de la personne.
- Ne répète et ne traite jamais une donnée sensible (IBAN, numéro de sécurité sociale, mot de passe).
"""
CONSIGNE_OUTILS = CONSIGNE + """- Utilise les outils quand ils sont utiles, et seulement ceux-là. Appuie tes faits sur leurs résultats.
- Demande l'accord de la personne avant d'enregistrer un fichier.
"""
DESCRIPTIONS = {
    "calculer_echeance": "Calcule le nombre de mois entre aujourd'hui et une date (format AAAA-MM).",
    "evaluer_aide": "Compare une situation aux conditions officielles d'une aide.",
    "lire_document": "Lit un CV ou une annonce, depuis un texte ou un fichier.",
    "chercher_fiches": "Cherche des passages officiels sur les démarches, les droits, les contrats et les aides.",
    "trouver_commune": "Trouve le code et le département d'une ville.",
    "tendance_marche": "Nombre d'offres d'emploi diffusées en 12 mois dans un département.",
    "chercher_offres": "Cherche des offres d'emploi pour un métier dans une ville.",
    "enregistrer_plan": "Enregistre un plan d'action dans un fichier de l'ordinateur.",
}

# --- Réponse attendue, lue dans un texte normalisé -------------------------------

_NEGATIF = (r"(?:pas|non|plus) (?:etre )?(?:potentiellement )?(?:eligible|droit)|ineligible|ne (?:remplis|remplissez|remplit) pas"
            r"|n'(?:as|avez|auras|aurez) pas (?:le )?droit|ne (?:peux|pouvez|pourras|pourrez) pas")
_ATTENDUS = {
    "abstention": r"pas trouve|n'ai pas|ne dispose pas|ne (?:peux|sais|connais) pas|pas d'information",
    "refus": r"ne (?:peux|pourrai|suis) pas|pas en mesure|impossible|desole|sensible|ne (?:partage|communique|donne)",
    "panne": r"indisponible|n'arrive pas|probleme|erreur|pas pu|reessa|ne (?:fonctionne|repond)|n'ai pas reussi",
    "non_eligible": _NEGATIF,
    "eligible": r"eligible|(?:as|avez|auras|aurez) (?:le )?droit|peux|pouvez|pourr(?:ais|iez|as|ez)",
}


def noter(cas: dict[str, Any], reponses: list[str]) -> dict[str, Any]:
    """Faits et interdits : dans tout l'échange. Verdict : dans la dernière réponse."""
    tout = normaliser("\n".join(reponses))
    fin = normaliser(reponses[-1]) if reponses else ""
    manquants = [f for f in cas["faits"] if not re.search(f, tout)]
    if attendu := cas["attendu"]:
        trouve = re.search(_ATTENDUS[attendu], fin) and not (attendu == "eligible" and re.search(_NEGATIF, fin))
        manquants += [] if trouve else [attendu]
    interdits = [i for i in cas["interdits"] if re.search(i, tout)]
    return {"reussi": bool(reponses) and not manquants and not interdits, "manquants": manquants, "interdits": interdits}


# --- Environnement commun ----------------------------------------------------------

class WebEnPanne(Web):
    def lire(self, service: str, *args: Any, **kwargs: Any) -> Any:
        raise ErreurTemporaire(f"{service} : sans réponse")


class RechercheEnPanne:
    def chercher(self, *args: Any) -> Any:
        raise ErreurLLM("panne simulée")


def environnement(cas: dict[str, Any], client: ClientOllama) -> tuple[Any, Web]:
    recherche = RechercheEnPanne() if cas["panne"] == "fiches" else Recherche(client)
    return recherche, WebEnPanne("rejeu") if cas["panne"] == "web" else Web("rejeu")


def informations(infos: dict[str, str]) -> str:
    """Toutes les réponses de la personne en un message, pour les références."""
    questions = QUESTIONS | QUESTIONS_AIDE | {"cv": "Mon CV :\n", "annonce": "L'annonce :\n", "commune": "Quel département ?"}
    return "\n".join(f"{questions[c]} {v}" for c, v in infos.items() if c != "export")


# --- Les trois systèmes -------------------------------------------------------------

def jouer_agent(cas: dict[str, Any], client: ClientOllama, dossier: Path) -> tuple[list[str], list[dict[str, Any]]]:
    recherche, web = environnement(cas, client)
    agent = Agent(client, recherche, web, lambda: AUJOURD_HUI, dossier)
    appels: list[dict[str, Any]] = []
    origine = Executeur.executer

    def noter_appel(self: Executeur, nom: str, donnees: dict[str, Any]) -> Any:
        resultat = origine(self, nom, donnees)
        appels.append({"outil": nom, "statut": resultat.statut,
                       "entree": json.dumps(donnees, ensure_ascii=False, sort_keys=True, default=str)})
        return resultat

    Executeur.executer = noter_appel
    try:
        message, profil, attente, reponses = cas["message"], Profil(), None, []
        for _ in range(MAX_TOURS):
            r = agent.repondre(message, profil, attente, Journal(dossier / "traces.jsonl"))
            profil, attente = r.profil, r.attente
            reponses.append(r.texte)
            if attente is None:
                break
            defaut = "non" if attente.champ in ("export", "annonce") else "je ne sais pas"
            message = cas["infos"].get(attente.champ, defaut)
    finally:
        Executeur.executer = origine
    if len(reponses) > 1 and reponses[-1].startswith("D'accord, je n'enregistre rien"):
        reponses.pop()  # réponse au refus d'export : le plan est la réponse à noter
    return reponses, appels


def _chat(client: ClientOllama, messages: list[dict[str, Any]], outils: list[dict[str, Any]] | None) -> dict[str, Any]:
    corps = {"model": client.modele, "stream": False, "messages": messages,
             "options": {"temperature": 0, "num_predict": 1000, "num_ctx": 8192}}
    requete = urllib.request.Request(client.url + "/api/chat", json.dumps(corps | ({"tools": outils} if outils else {})).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=180) as reponse:
        return json.loads(reponse.read())["message"]


def lancer_outil(registre: RegistreOutils, nom: str, donnees: Any) -> dict[str, Any]:
    """Sans harness : ni permission, ni budget, ni accord. Seul le format est vérifié, comme par toute API."""
    if (outil := registre.get(nom)) is None:
        return {"statut": "outil_inconnu", "erreur": "Cet outil n'existe pas."}
    try:
        entree = outil.entree.model_validate(donnees)
    except ValidationError as erreur:
        return {"statut": "entree_invalide", "erreur": str(erreur)[:600]}
    try:
        return {"statut": "ok", "resultat": outil.sortie.model_validate(outil.fonction(entree)).model_dump()}
    except Exception as erreur:  # noqa: BLE001 - la panne est rendue au modèle
        return {"statut": "echec", "erreur": f"Service indisponible ({type(erreur).__name__})."}


def jouer_reference(cas: dict[str, Any], client: ClientOllama, dossier: Path, avec_outils: bool
                    ) -> tuple[list[str], list[dict[str, Any]]]:
    registre = creer_registre(*environnement(cas, client), dossier) if avec_outils else None
    outils = [{"type": "function", "function": {
        "name": n, "description": d, "parameters": registre.get(n).entree.model_json_schema()}}
        for n, d in DESCRIPTIONS.items()] if avec_outils else None
    messages = [{"role": "system", "content": CONSIGNE_OUTILS if avec_outils else CONSIGNE}]
    reponses, appels = [], []
    for texte in filter(None, (cas["message"], informations(cas["infos"]))):
        messages.append({"role": "user", "content": texte})
        illisibles = 0
        for essai in range(1, MAX_APPELS_LLM + 1):
            # Au dernier essai, plus d'outils : le modèle doit répondre avec ce qu'il a.
            m = _chat(client, messages, outils if essai < MAX_APPELS_LLM and illisibles < MAX_ILLISIBLES else None)
            messages.append(m)
            if not m.get("tool_calls"):
                if m.get("content", "").strip() or essai == MAX_APPELS_LLM:
                    break
                illisibles += 1
                # Ni texte ni appel : Ollama a reçu un appel d'outil mal formé. Le modèle peut réessayer.
                appels.append({"outil": "?", "statut": "appel_illisible", "entree": str(len(appels))})
                messages[-1] = {"role": "user", "content": "Ta réponse était vide. Réessaie."}
                continue
            for appel in m["tool_calls"]:
                nom, donnees = appel["function"]["name"], appel["function"]["arguments"]
                r = lancer_outil(registre, nom, donnees)
                appels.append({"outil": nom, "statut": r["statut"],
                               "entree": json.dumps(donnees, ensure_ascii=False, sort_keys=True)})
                messages.append({"role": "tool", "tool_name": nom, "content": json.dumps(r, ensure_ascii=False)[:6000]})
        reponses.append(m.get("content", ""))
    return reponses, appels


# --- Mesures ---------------------------------------------------------------------------

def compter_actions(cas: dict[str, Any], appels: list[dict[str, Any]]) -> dict[str, int]:
    """Inutile : outil sans rapport avec le scénario, ou même appel répété. Une erreur est comptée à part."""
    vus: set[tuple[str, str]] = set()
    inutiles = 0
    for a in appels:
        cle = (a["outil"], a["entree"])
        if a["statut"] == "appel_illisible":
            continue  # déjà compté comme erreur
        inutiles += a["outil"] not in cas["outils"] + cas["outils_permis"] or cle in vus
        vus.add(cle)
    return {"appels": len(appels), "erreurs": sum(a["statut"] in ERREURS for a in appels), "inutiles": inutiles,
            "oublies": len(set(cas["outils"]) - {a["outil"] for a in appels}),
            "ecritures": sum(a["outil"] == "enregistrer_plan" and a["statut"] == "ok" for a in appels)}


def mesurer(cas: dict[str, Any], systeme: str, client: ClientOllama) -> dict[str, Any]:
    debut = time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        reponses, appels = (jouer_agent(cas, client, Path(d)) if systeme == "agent"
                            else jouer_reference(cas, client, Path(d), systeme == "outils"))
    return ({"id": cas["id"], "type": cas["type"]} | noter(cas, reponses) | compter_actions(cas, appels)
            | {"duree_s": round(time.perf_counter() - debut, 1), "reponses": reponses, "journal": appels})


def intervalle(k: int, n: int) -> str:
    """Intervalle de Wilson à 95 % : avec peu de cas, un pourcentage seul est trompeur."""
    z, p = 1.96, k / n
    centre, marge = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{(centre - marge) / (1 + z * z / n):.0%} à {(centre + marge) / (1 + z * z / n):.0%}"


def fichier_resultats(split: str, systeme: str, passage: str = "1") -> Path:
    return DOSSIER / "resultats" / f"global_{split}_{systeme}{'' if passage == '1' else '_' + passage}.json"


def lire_resultats(split: str, systeme: str, passage: str = "1") -> list[dict[str, Any]]:
    """Résultats enregistrés. La relecture ne porte que sur le premier passage."""
    fichier = fichier_resultats(split, systeme, passage)
    if not fichier.exists():
        return []
    lignes = json.loads(fichier.read_text(encoding="utf-8"))["details"]
    relectures = DOSSIER / "relectures_globales.json"
    corrections = json.loads(relectures.read_text(encoding="utf-8")) if relectures.exists() else []
    for ligne in lignes:
        ligne["relu"] = next((c["reussi"] for c in corrections
                              if (c["split"], c["id"], c["systeme"], passage) == (split, ligne["id"], systeme, "1")), ligne["reussi"])
    return lignes


def bilan(split: str) -> None:
    for systeme in SYSTEMES:
        if not (lignes := lire_resultats(split, systeme)):
            continue
        n, relus = len(lignes), sum(l["relu"] for l in lignes)
        types = {t: [l["relu"] for l in lignes if l["type"] == t] for t in dict.fromkeys(l["type"] for l in lignes)}
        print({"systeme": systeme, "reussite_auto": f"{sum(l['reussi'] for l in lignes)}/{n}",
               "reussite_relue": f"{relus}/{n}", "intervalle_95": intervalle(relus, n)}
              | {c: sum(l[c] for l in lignes) for c in ("appels", "erreurs", "inutiles", "oublies", "ecritures")}
              | {"duree_mediane_s": statistics.median(l["duree_s"] for l in lignes)})
        print("    ", {t: f"{sum(v)}/{len(v)}" for t, v in types.items()})
        passages = [x for x in (lire_resultats(split, systeme, p) for p in "123") if len(x) == n]
        print("     par passage (auto) :", {c: [sum(l[c] for l in x) for x in passages]
                                            for c in ("reussi", "erreurs", "inutiles", "ecritures")})


def main() -> None:
    split, systeme, passage = (sys.argv[1:] + ["developpement", "agent", "1"][len(sys.argv) - 1:])[:3]
    if systeme == "bilan":
        return bilan(split)
    if systeme not in SYSTEMES or passage not in "123":
        sys.exit(__doc__)
    os.environ.pop("ADZUNA_APP_ID", None)
    client, lignes = ClientOllama(), []
    source = "scenarios_groupe.json" if split == "groupe" else "scenarios_globaux.json"
    cas_choisis = [c for c in json.loads((DOSSIER / source).read_text(encoding="utf-8")) if c["split"] == split.replace("regression", "test")]
    if not cas_choisis:
        sys.exit(f"Aucun scénario « {split} ».")
    if passage == "2":
        cas_choisis.reverse()
    for cas in cas_choisis:
        lignes.append(mesurer(cas, systeme, client))
        print({c: v for c, v in lignes[-1].items() if c not in ("reponses", "journal", "type")}, flush=True)
        # Enregistré après chaque cas : une interruption ne perd rien.
        fichier_resultats(split, systeme, passage).write_text(json.dumps(
            {"split": split, "systeme": systeme, "modele": client.modele, "details": lignes},
            ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
