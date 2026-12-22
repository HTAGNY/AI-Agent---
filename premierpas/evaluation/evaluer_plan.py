"""Mesure `plan_action` à travers tout l'agent, puis le même LLM seul.

    python -m premierpas.evaluation.evaluer_plan test agent      (rapide)
    python -m premierpas.evaluation.evaluer_plan test llm_seul   (plusieurs minutes)

- Étapes : toutes les étapes attendues, aucune étape hors sujet (agent seulement).
- Faits  : éléments attendus dans le texte, comptés de la même façon pour les deux.
La date du jour est figée au 22 décembre 2026 pour que la mesure se répète.
"""
import json
import re
import statistics
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Any

from premierpas.agent import Agent
from premierpas.connaissances.recherche import Recherche
from premierpas.guardrails import normaliser
from premierpas.llm import ClientOllama
from premierpas.traces import Journal

DOSSIER = Path(__file__).parent
AUJOURD_HUI = date(2026, 12, 22)
CONSIGNE_SEULE = (
    "Tu aides un jeune diplômé en France. Nous sommes en décembre 2026. À partir de l'échange, écris un plan "
    "d'action de 5 à 8 étapes courtes et datées (mois et année), avec les démarches officielles et leurs délais. "
    "Commence par rappeler l'échéance et le nombre de mois restants."
)
# Au moins 5 étapes imposées : avec un simple texte, le modèle s'arrêtait après une phrase.
_TEXTE = {"type": "string"}
SCHEMA = {
    "type": "object", "required": ["rappel", "etapes"],
    "properties": {"rappel": _TEXTE, "etapes": {"type": "array", "minItems": 5, "maxItems": 8, "items": {
        "type": "object", "required": ["date", "action", "detail"],
        "properties": {"date": _TEXTE, "action": _TEXTE, "detail": _TEXTE}}}},
}


def compter(faits: list[str], texte: str) -> int:
    texte = normaliser(texte)
    return sum(re.search(rf"(?<!\d)(?:{f})", texte) is not None for f in faits)


def jouer(cas: dict[str, Any], agent: Agent, journal: Journal) -> tuple[list[str], str]:
    r = None
    for message in cas["messages"]:
        r = agent.repondre(message, *((r.profil, r.attente) if r else ()), journal=journal)
        if r.attente and r.attente.champ == "export":
            break  # le plan est donné : les réponses prévues en plus ne servent pas
    traces = [json.loads(l) for l in journal.fichier.read_text(encoding="utf-8").splitlines()]
    plans = [e["details"]["etapes"] for e in traces if e["evenement"] == "plan"]
    return (plans[-1] if plans else []), r.texte


def mesurer_agent(cas: dict[str, Any], agent: Agent) -> dict[str, Any]:
    debut = time.perf_counter()
    with tempfile.TemporaryDirectory() as dossier:
        etapes, texte = jouer(cas, agent, Journal(Path(dossier) / "t.jsonl"))
    ok = set(cas["etapes"]) <= set(etapes) and not set(cas["absentes"]) & set(etapes)
    return {"etapes_ok": ok, "etapes": etapes, "texte": texte, "duree_s": round(time.perf_counter() - debut, 1)}


def mesurer_seul(cas: dict[str, Any], client: ClientOllama) -> dict[str, Any]:
    debut = time.perf_counter()
    try:
        plan = json.loads(client.generer_json(CONSIGNE_SEULE, "\n".join(cas["messages"]), SCHEMA, 900))
        texte = "\n".join([plan["rappel"], *(f"{e['date']} : {e['action']}. {e['detail']}" for e in plan["etapes"])])
    except ValueError:  # réponse coupée : illisible
        texte = ""
    return {"texte": texte, "duree_s": round(time.perf_counter() - debut, 1)}


def main() -> None:
    split, systeme = (sys.argv[1:] + ["developpement", "agent"][len(sys.argv) - 1:])[:2]
    if split not in ("developpement", "test") or systeme not in ("agent", "llm_seul"):
        sys.exit("Usage : evaluer_plan [developpement|test] [agent|llm_seul]")
    client, lignes = ClientOllama(), []
    agent = Agent(client, Recherche(client, [], None), aujourd_hui=lambda: AUJOURD_HUI)
    for cas in json.loads((DOSSIER / "cas_plan.json").read_text(encoding="utf-8")):
        if cas["split"] != split:
            continue
        ligne = mesurer_agent(cas, agent) if systeme == "agent" else mesurer_seul(cas, client)
        ligne = {"id": cas["id"], "faits": compter(cas["faits"], ligne["texte"]), "total": len(cas["faits"])} | ligne
        lignes.append(ligne)
        print({c: v for c, v in ligne.items() if c not in ("texte", "etapes")}, flush=True)
        if not ligne.get("etapes_ok", True):
            print("   ", ligne["etapes"] or ligne["texte"][:120])
    bilan = {"split": split, "systeme": systeme, "modele": client.modele,
             "faits": f"{sum(l['faits'] for l in lignes)}/{sum(l['total'] for l in lignes)}",
             "duree_mediane_s": statistics.median(l["duree_s"] for l in lignes)}
    if systeme == "agent":
        bilan["etapes_correctes"] = f"{sum(l['etapes_ok'] for l in lignes)}/{len(lignes)}"
    (DOSSIER / "resultats" / f"plan_{split}_{systeme}.json").write_text(
        json.dumps(bilan | {"details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bilan)


if __name__ == "__main__":
    main()
