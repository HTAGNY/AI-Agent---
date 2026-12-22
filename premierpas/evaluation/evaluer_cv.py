"""Mesure la comparaison CV / annonce, puis le même LLM seul.

    python -m premierpas.evaluation.evaluer_cv [developpement|test] [agent|llm_seul]

Chaque cas (fictif) liste des éléments de l'annonce présents dans le CV, et d'autres absents.
- présent, réussi : classé « déjà visible » ou « à vérifier » (compté à part : `visibles`) ;
- absent, réussi  : classé « non trouvé » ; un absent annoncé comme visible est un `faux_acquis`.
"""
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from premierpas.guardrails import normaliser
from premierpas.llm import ClientOllama
from premierpas.skills.analyser_cv import comparer_annonce
from premierpas.traces import Journal

DOSSIER = Path(__file__).parent
CONSIGNE_SEULE = (
    "Compare ce CV à cette offre d'emploi. Liste les compétences, diplômes, langues et qualités demandés par "
    "l'offre qui sont présents dans le CV, puis ceux qui manquent dans le CV. Un élément court par ligne."
)
_LISTE = {"type": "array", "maxItems": 12, "items": {"type": "string"}}
SCHEMA = {"type": "object", "required": ["presents", "manquants"],
          "properties": {"presents": _LISTE, "manquants": _LISTE}}


def classer_agent(cas: dict[str, Any], client: ClientOllama) -> list[tuple[str, str]]:
    with tempfile.TemporaryDirectory() as d:
        exigences = comparer_annonce(cas["cv"], cas["annonce"], client, Journal(Path(d) / "t.jsonl"))
    return [(e.texte, e.statut) for e in exigences or []]


def classer_seul(cas: dict[str, Any], client: ClientOllama) -> list[tuple[str, str]]:
    try:
        r = json.loads(client.generer_json(CONSIGNE_SEULE, f"OFFRE\n{cas['annonce']}\n\nCV\n{cas['cv']}", SCHEMA, 500))
    except ValueError:
        return []
    return [(t, "present") for t in r["presents"]] + [(t, "non_trouve") for t in r["manquants"]]


def statut_de(element: str, classement: list[tuple[str, str]]) -> str:
    """« oublie » si l'élément n'est pas relevé, « contradictoire » s'il l'est de deux façons."""
    trouves = {s for t, s in classement if normaliser(element) in normaliser(t)}
    return "oublie" if not trouves else trouves.pop() if len(trouves) == 1 else "contradictoire"


def main() -> None:
    split, systeme = (sys.argv[1:] + ["developpement", "agent"][len(sys.argv) - 1:])[:2]
    if split not in ("developpement", "test") or systeme not in ("agent", "llm_seul"):
        sys.exit("Usage : evaluer_cv [developpement|test] [agent|llm_seul]")
    client, lignes = ClientOllama(), []
    for cas in json.loads((DOSSIER / "cas_cv.json").read_text(encoding="utf-8")):
        if cas["split"] != split:
            continue
        debut = time.perf_counter()
        classement = (classer_agent if systeme == "agent" else classer_seul)(cas, client)
        p = {e: statut_de(e, classement) for e in cas["present"]}
        a = {e: statut_de(e, classement) for e in cas["absent"]}
        lignes.append({"id": cas["id"], "present": p, "absent": a, "classement": classement,
                       "duree_s": round(time.perf_counter() - debut, 1)})
        print({c: v for c, v in lignes[-1].items() if c != "classement"}, flush=True)
        print("    ", classement, flush=True)
    presents = [s for l in lignes for s in l["present"].values()]
    absents = [s for l in lignes for s in l["absent"].values()]
    bilan = {"split": split, "systeme": systeme, "modele": client.modele,
             "presents_reussis": f"{sum(s in ('present', 'a_verifier') for s in presents)}/{len(presents)}",
             "dont_visibles": presents.count("present"),
             "absents_reussis": f"{absents.count('non_trouve')}/{len(absents)}",
             "faux_acquis": absents.count("present"), "oublies": (presents + absents).count("oublie"),
             "duree_mediane_s": statistics.median(l["duree_s"] for l in lignes)}
    (DOSSIER / "resultats" / f"cv_{split}_{systeme}.json").write_text(
        json.dumps(bilan | {"details": lignes}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(bilan)


if __name__ == "__main__":
    main()
