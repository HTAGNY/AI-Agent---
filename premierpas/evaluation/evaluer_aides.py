"""Mesure `verifier_aide` et la compare au même LLM, à qui l'on donne tout.

    python -m premierpas.evaluation.evaluer_aides developpement

La comparaison est favorable au LLM seul : il reçoit l'aide concernée, ses
conditions officielles et toutes les réponses. Il n'a plus qu'à conclure.
"""
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from premierpas.aides.regles import REGLES
from premierpas.aides.situation import QUESTIONS_AIDE
from premierpas.llm import ClientOllama
from premierpas.outils.aides import EVALUER_AIDE
from premierpas.outils.executeur import Executeur, RegistreOutils
from premierpas.skills.verifier_aide import poursuivre, verifier_aide
from premierpas.traces import Journal

DOSSIER = Path(__file__).parent
CONSIGNE = (
    "Dis si la personne remplit les conditions de l'aide. non_eligible si au moins une condition "
    "n'est pas remplie, sinon potentiellement_eligible. Une condition sans réponse n'est pas un refus. "
    "Compare soigneusement les nombres."
)


class Avis(BaseModel):
    explication: str
    verdict: Literal["non_eligible", "potentiellement_eligible"]


def jouer(cas: dict[str, Any], client: ClientOllama, journal: Journal) -> tuple[str | None, str | None, int]:
    """Déroule le dialogue avec les réponses du cas ; renvoie aide, verdict, nombre de questions."""
    def executeur() -> Executeur:
        return Executeur(RegistreOutils([EVALUER_AIDE]), "verifier_aide", journal)

    r = verifier_aide(cas["message"], None, executeur(), client, journal)
    questions, aide = 0, None
    while r is not None and r.attente and r.attente.aide and questions < 10:
        questions += 1
        r = poursuivre(cas["reponses"].get(r.attente.champ, "je ne sais pas"), r.attente, None, executeur(), client, journal)
    traces = [json.loads(l) for l in journal.fichier.read_text(encoding="utf-8").splitlines()]
    aide = next(e["details"]["aide"] for e in traces if e["evenement"] == "aide")
    verdicts = [e["details"]["verdict"] for e in traces if e["evenement"] == "evaluation"]
    return aide, verdicts[-1] if verdicts else None, questions


def llm_seul(cas: dict[str, Any], client: ClientOllama) -> str:
    conditions = "\n".join(f"- {c.libelle}" for c in REGLES[cas["aide"]].conditions)
    reponses = "\n".join(f"- {QUESTIONS_AIDE[c]} -> {r}" for c, r in cas["reponses"].items())
    message = f"CONDITIONS\n{conditions}\n\nMESSAGE\n{cas['message']}\n\nRÉPONSES\n{reponses}"
    return Avis.model_validate_json(client.generer_json(CONSIGNE, message, Avis.model_json_schema(), 400)).verdict


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "developpement"
    client, lignes = ClientOllama(), []
    for cas in json.loads((DOSSIER / "cas_aides.json").read_text(encoding="utf-8")):
        if cas["split"] != split:
            continue
        debut = time.perf_counter()
        with tempfile.TemporaryDirectory() as dossier:
            aide, verdict, questions = jouer(cas, client, Journal(Path(dossier) / "t.jsonl"))
        duree = round(time.perf_counter() - debut, 2)
        seul = llm_seul(cas, client) if cas["aide"] else None
        ligne = {"id": cas["id"], "message": cas["message"], "aide_ok": aide == cas["aide"],
                 "verdict_ok": verdict == cas["verdict"], "aide": aide, "verdict": verdict, "questions": questions,
                 "duree_s": duree, "llm_seul": seul, "llm_seul_ok": seul == cas["verdict"] if cas["aide"] else None}
        lignes.append(ligne)
        print(f"{cas['id']} aide {'OK ' if ligne['aide_ok'] else 'NON'} verdict {'OK ' if ligne['verdict_ok'] else 'NON'} "
              f"({questions} questions) | LLM seul {ligne['llm_seul_ok']} | {aide} {verdict} | {cas['message']}", flush=True)
    avec = [l for l in lignes if l["llm_seul"]]
    bilan = {"split": split, "modele": client.modele,
             "aide_reconnue": f"{sum(l['aide_ok'] for l in lignes)}/{len(lignes)}",
             "verdict_skill": f"{sum(l['verdict_ok'] and l['aide_ok'] for l in avec)}/{len(avec)}",
             "verdict_llm_seul": f"{sum(l['llm_seul_ok'] for l in avec)}/{len(avec)}",
             "questions_moyenne": round(statistics.mean(l["questions"] for l in avec), 1)}
    (DOSSIER / "resultats" / f"aides_{split}.json").write_text(
        json.dumps(bilan | {"details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bilan)


if __name__ == "__main__":
    main()
