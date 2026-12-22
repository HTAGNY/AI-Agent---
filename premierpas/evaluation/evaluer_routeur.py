"""Compare le routeur LLM au routeur par mots-clés de `nextstep/` (baseline).

    python -m premierpas.evaluation.evaluer_routeur developpement
    python -m premierpas.evaluation.evaluer_routeur test

Le prompt se règle sur « developpement ». « test » sert seulement à mesurer.
"""
import json
import statistics
import sys
import time
from pathlib import Path

from nextstep.agent.router import detect_intent
from premierpas.llm import ClientOllama
from premierpas.profil import Profil
from premierpas.routeur import router

DOSSIER = Path(__file__).parent

# La baseline a 4 catégories, pas 7 destinations : on accepte toute
# correspondance raisonnable, pour ne pas la désavantager.
EQUIVALENCES = {
    "administrative": {"info_demarche"},
    "social_support": {"verifier_aide"},
    "employment": {"explorer_emploi", "analyser_cv"},
    "planning": {"plan_action"},
    "unknown": {"a_clarifier", "hors_perimetre", "donnee_sensible"},
}


def evaluer(split: str) -> dict:
    scenarios = json.loads((DOSSIER / "scenarios.json").read_text(encoding="utf-8"))
    client = ClientOllama()
    router("Bonjour", client)  # charge le modèle : ne fausse pas la première durée
    lignes = []
    for cas in (s for s in scenarios if s["split"] == split):
        debut = time.perf_counter()
        decision = router(cas["message"], client)
        duree = time.perf_counter() - debut
        intention = detect_intent(cas["message"])
        lignes.append({
            "id": cas["id"], "message": cas["message"],
            "attendu": cas["destination_attendue"], "obtenu": decision.destination,
            "routage_ok": decision.destination == cas["destination_attendue"],
            "profil_ok": decision.profil == Profil(**cas["profil"]),
            "profil_obtenu": decision.profil.model_dump(exclude_none=True),
            "origine": decision.origine, "alertes": decision.alertes,
            "baseline": intention,
            "baseline_ok": cas["destination_attendue"] in EQUIVALENCES[intention],
            "duree_s": round(duree, 2),
        })
    n = len(lignes)
    return {
        "split": split, "modele": client.modele, "scenarios": n,
        "routage_ok": sum(l["routage_ok"] for l in lignes),
        "baseline_ok": sum(l["baseline_ok"] for l in lignes),
        "profil_ok": sum(l["profil_ok"] for l in lignes),
        "duree_mediane_s": statistics.median(l["duree_s"] for l in lignes),
        "details": lignes,
    }


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "developpement"
    if split not in ("developpement", "test"):
        sys.exit("Choix possibles : developpement, test")
    resultat = evaluer(split)
    sortie = DOSSIER / "resultats" / f"routeur_{split}.json"
    sortie.parent.mkdir(exist_ok=True)
    sortie.write_text(json.dumps(resultat, ensure_ascii=False, indent=2), encoding="utf-8")
    for l in resultat["details"]:
        print(f"{l['id']} {'OK ' if l['routage_ok'] else 'NON'} profil {'OK ' if l['profil_ok'] else 'NON'} "
              f"{l['duree_s']:5.2f}s {l['obtenu']:16} (attendu {l['attendu']}) {l['profil_obtenu']} {l['alertes']}")
    print({k: v for k, v in resultat.items() if k != "details"})


if __name__ == "__main__":
    main()
