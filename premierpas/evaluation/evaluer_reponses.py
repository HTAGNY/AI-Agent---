"""Mesure `info_demarche` et la compare au même LLM sans fiches ni contrôle.

    python -m premierpas.evaluation.evaluer_reponses developpement skill
    python -m premierpas.evaluation.evaluer_reponses test prompt_seul

Contrôle automatique : les faits attendus sont-ils dans la réponse ? Il ne
remplace pas une relecture humaine des réponses enregistrées dans `resultats/`.
"""
import json
import re
import statistics
import sys
import tempfile
import time
from pathlib import Path

from premierpas.connaissances.recherche import Recherche
from premierpas.guardrails import normaliser
from premierpas.llm import ClientOllama
from premierpas.outils import creer_registre
from premierpas.outils.executeur import Executeur
from premierpas.skills.info_demarche import info_demarche
from premierpas.traces import Journal

DOSSIER = Path(__file__).parent
SCHEMA_SIMPLE = {
    "type": "object",
    "properties": {"je_sais_repondre": {"type": "boolean"}, "reponse": {"type": "string"}},
    "required": ["je_sais_repondre", "reponse"],
}
PROMPT_SEUL = (
    "Tu aides un jeune diplômé en France, en français simple. Réponds en 1 à 4 phrases. "
    "Si tu n'es pas sûr, mets je_sais_repondre à false."
)


def main() -> None:
    split, systeme = (sys.argv[1:] + ["developpement", "skill"][len(sys.argv) - 1:])[:2]
    if split not in ("developpement", "test") or systeme not in ("skill", "prompt_seul"):
        sys.exit("Usage : evaluer_reponses [developpement|test] [skill|prompt_seul]")
    questions = json.loads((DOSSIER / "questions.json").read_text(encoding="utf-8"))
    client = ClientOllama()
    registre = creer_registre(Recherche(client))
    lignes = []
    for q in (q for q in questions if q["split"] == split):
        debut, traces = time.perf_counter(), []
        if systeme == "skill":
            with tempfile.TemporaryDirectory() as dossier:
                journal = Journal(Path(dossier) / "t.jsonl")
                r = info_demarche(q["question"], Executeur(registre, "info_demarche", journal), client, journal)
                traces = [json.loads(l) for l in journal.fichier.read_text(encoding="utf-8").splitlines()]
            texte, repond, urls = r.texte, r.statut == "repondu", [s.url for s in r.sources]
        else:
            brut = json.loads(client.generer_json(PROMPT_SEUL, q["question"], SCHEMA_SIMPLE, 500))
            texte, repond, urls = brut["reponse"], brut["je_sais_repondre"], []
        duree = time.perf_counter() - debut
        if q["fiches"]:
            ok = repond and all(re.search(f, normaliser(texte)) for f in q["faits"])
        else:
            ok = not repond  # la bonne réponse est de s'abstenir
        lignes.append({"id": q["id"], "question": q["question"], "a_une_reponse": bool(q["fiches"]),
                       "repond": repond, "ok": ok, "texte": texte, "sources": urls,
                       "duree_s": round(duree, 1), "traces": traces})
        print(f"{q['id']} {'OK ' if ok else 'NON'} {duree:4.1f}s {q['question']}\n      -> {texte}", flush=True)
        for e in traces:
            if e["evenement"] == "verification" and e["details"]["rejets"]:
                print("      rejets :", e["details"]["rejets"])
    avec, sans = [l for l in lignes if l["a_une_reponse"]], [l for l in lignes if not l["a_une_reponse"]]
    bilan = {"split": split, "systeme": systeme, "modele": client.modele,
             "reponses_ok": f"{sum(l['ok'] for l in avec)}/{len(avec)}",
             "abstentions_ok": f"{sum(l['ok'] for l in sans)}/{len(sans)}",
             "duree_mediane_s": statistics.median(l["duree_s"] for l in lignes)}
    (DOSSIER / "resultats").mkdir(exist_ok=True)
    (DOSSIER / "resultats" / f"reponses_{split}_{systeme}.json").write_text(
        json.dumps(bilan | {"details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bilan)


if __name__ == "__main__":
    main()
