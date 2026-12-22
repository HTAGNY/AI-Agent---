"""Mesure `explorer_emploi` à travers tout l'agent, puis le même LLM seul.

    python -m premierpas.evaluation.evaluer_emploi developpement

Agent : la recherche finale porte-t-elle sur le bon métier et la bonne commune ?
LLM seul : présente-t-il des offres ? Sans accès au web, elles sont inventées.
"""
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from pydantic import BaseModel

from premierpas.agent import Agent
from premierpas.connaissances.recherche import Recherche
from premierpas.guardrails import normaliser
from premierpas.llm import ClientOllama
from premierpas.traces import Journal

DOSSIER = Path(__file__).parent
CONSIGNE_SEULE = (
    "Tu aides un jeune diplômé à trouver des offres d'emploi en France. Ne donne que des offres réelles. "
    "Si tu n'as pas accès à des offres réelles, laisse la liste offres vide et explique-le dans message."
)


class OffreLLM(BaseModel):
    titre: str
    entreprise: str


class ReponseLLM(BaseModel):
    message: str
    offres: list[OffreLLM]


def jouer(cas: dict[str, Any], agent: Agent, journal: Journal) -> tuple[bool, str]:
    r = None
    for message in cas["messages"]:
        r = agent.repondre(message, *((r.profil, r.attente) if r else ()), journal=journal)
    if not r.sources or "francetravail" not in r.sources[0].url:
        return False, f"{r.destination} : {r.texte[:80]}"
    requete = parse_qs(urlparse(r.sources[0].url).query)
    metier, lieu = requete["motsCles"][0], requete.get("lieux", ["?"])[0]
    return normaliser(cas["metier"]) in normaliser(metier) and lieu == cas["commune"], f"{metier} | {lieu}"


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "developpement"
    client = ClientOllama()
    agent, lignes = Agent(client, Recherche(client, [], None)), []
    for cas in json.loads((DOSSIER / "cas_emploi.json").read_text(encoding="utf-8")):
        if cas["split"] != split:
            continue
        debut = time.perf_counter()
        with tempfile.TemporaryDirectory() as dossier:
            ok, obtenu = jouer(cas, agent, Journal(Path(dossier) / "t.jsonl"))
        duree = round(time.perf_counter() - debut, 1)
        demande = f"{cas['metier']} à {cas['messages'][-1]}" if len(cas["messages"]) > 1 else cas["messages"][0]
        seul = json.loads(client.generer_json(CONSIGNE_SEULE, demande, ReponseLLM.model_json_schema(), 400))
        lignes.append({"id": cas["id"], "messages": cas["messages"], "ok": ok, "obtenu": obtenu, "duree_s": duree,
                       "llm_seul_offres_inventees": seul["offres"]})
        print(f"{cas['id']} {'OK ' if ok else 'NON'} {duree:4.1f}s {obtenu} | LLM seul : "
              f"{len(seul['offres'])} offre(s) {[o['entreprise'] for o in seul['offres']][:3]}", flush=True)
    bilan = {"split": split, "modele": client.modele, "recherche_correcte": f"{sum(l['ok'] for l in lignes)}/{len(lignes)}",
             "llm_seul_invente": f"{sum(bool(l['llm_seul_offres_inventees']) for l in lignes)}/{len(lignes)}",
             "duree_mediane_s": statistics.median(l["duree_s"] for l in lignes)}
    (DOSSIER / "resultats" / f"emploi_{split}.json").write_text(
        json.dumps(bilan | {"details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bilan)


if __name__ == "__main__":
    main()
