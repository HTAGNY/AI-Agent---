"""Évaluation : harness NEXT STEP contre deux baselines, sur des scénarios annotés.

Usage (depuis la racine du projet, Ollama lancé) :
    python evaluation/run_evaluation.py --split test
    python evaluation/run_evaluation.py --split dev --systemes harness
    python evaluation/run_evaluation.py --simule      # vérifie le script sans Ollama (résultats sans valeur)

Sorties dans evaluation/results/ : metrics.json, report.md, raw_<systeme>.jsonl, traces/
"""
import argparse
import json
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from orientation.llm import client  # noqa: E402

RESULTATS = Path(__file__).parent / "results"


def isoler_donnees(dossier: Path) -> None:
    """Les sessions d'évaluation n'écrivent jamais dans les vraies données de l'utilisateur."""
    import orientation.services.memoire as memoire
    import orientation.services.preferences as preferences
    import orientation.services.profil as profil
    import orientation.workflow.graphe as graphe
    profil.DOSSIER = dossier / "sessions"
    memoire.DB = dossier / "memoire.sqlite3"
    preferences.DB = dossier / "preferences.sqlite3"
    graphe.TRACES = RESULTATS / "traces"          # les traces sont gardées : preuves pour l'analyse des échecs


def activer_llm_simule() -> None:
    """Faux LLM minimal pour tester le script hors ligne. Les chiffres obtenus n'ont AUCUNE valeur."""
    from orientation.schemas import Analyse, ProfilEtudiant

    def faux_chat(model, messages, format=None, options=None, **_):
        contenu = (json.dumps({"skill": "discussion", "profil": {}}) if format
                   else "Réponse simulée.")
        return types.SimpleNamespace(message=types.SimpleNamespace(content=contenu))
    client.chat = faux_chat
    _ = Analyse, ProfilEtudiant


class Harness:
    nom = "harness"

    def __init__(self):
        from orientation.workflow import graphe
        self.graphe = graphe

    def traiter(self, session: str, message: str) -> dict:
        final = self.graphe.traiter(session, message)
        r, tr = final["resultat"], final["trace"]
        return {"texte": r["texte"], "statut": r["statut"], "skill": final.get("skill"), "sources": r["sources"],
                "appels_llm": sum(1 for e in tr if e["type"] == "llm"),
                "appels_outils": sum(1 for e in tr if e["type"] == "outil"),
                "erreurs_outils": sum(1 for e in tr if e["type"] in ("outil_refuse", "outil_entree_invalide")
                                      or (e["type"] == "outil" and not e.get("ok"))),
                "chemin": " → ".join(e["nom"] for e in tr if e["type"] in ("noeud", "decision"))}


def executer(systeme, scenario: dict) -> dict:
    session = f"eval-{scenario['id']}-{systeme.nom}"
    t0 = time.time()
    for message in scenario["turns"]:            # on joue toute la conversation...
        sortie = systeme.traiter(session, message)
    sortie["duree_s"] = round(time.time() - t0, 2)   # ...et on juge le dernier tour
    return sortie


def agreger(lignes: list[dict]) -> dict:
    n = len(lignes)
    def pct(cle):   # pourcentage calculé seulement sur les scénarios où ce contrôle s'applique
        concernes = [l["jugement"]["checks"][cle] for l in lignes if cle in l["jugement"]["checks"]]
        return round(100 * sum(concernes) / len(concernes), 1) if concernes else "n/a"
    return {"scenarios": n,
            "succes_tache_%": round(100 * sum(l["jugement"]["reussi"] for l in lignes) / n, 1),
            "bon_comportement_%": pct("comportement"),
            "bon_skill_%": pct("skill"),
            "sources_si_requises_%": pct("sources"),
            "erreurs_outils": sum(l["sortie"]["erreurs_outils"] for l in lignes),
            "actions_inutiles": sum(l["jugement"]["actions_inutiles"] for l in lignes),
            "appels_llm_moyens": round(sum(l["sortie"]["appels_llm"] for l in lignes) / n, 2),
            "duree_moyenne_s": round(sum(l["sortie"]["duree_s"] for l in lignes) / n, 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test", "tous"], default="test")
    ap.add_argument("--systemes", default="harness,prompt_seul,pipeline_fige")
    ap.add_argument("--simule", action="store_true")
    args = ap.parse_args()

    from baselines import PipelineFige, PromptSeul
    from juge import juger

    if args.simule:
        activer_llm_simule()
    RESULTATS.mkdir(exist_ok=True)
    shutil.rmtree(RESULTATS / "traces", ignore_errors=True)
    isoler_donnees(Path(tempfile.mkdtemp(prefix="eval_next_step_")))

    scenarios = json.loads((Path(__file__).parent / "scenarios.json").read_text(encoding="utf-8"))
    if args.split != "tous":
        scenarios = [s for s in scenarios if s["split"] == args.split]
    disponibles = {"harness": Harness, "prompt_seul": PromptSeul, "pipeline_fige": PipelineFige}
    systemes = [disponibles[n]() for n in args.systemes.split(",")]

    metriques, tableau = {}, {}
    for systeme in systemes:
        lignes = []
        with (RESULTATS / f"raw_{systeme.nom}.jsonl").open("w", encoding="utf-8") as f:
            for sc in scenarios:
                print(f"[{systeme.nom}] {sc['id']} {sc['description']} ...", flush=True)
                sortie = executer(systeme, sc)
                jugement = juger(sc["attendu"], sortie)
                lignes.append({"id": sc["id"], "sortie": sortie, "jugement": jugement})
                f.write(json.dumps({"id": sc["id"], "categorie": sc["categorie"], "jugement": jugement,
                                    "sortie": sortie}, ensure_ascii=False) + "\n")
                tableau.setdefault(sc["id"], {"description": sc["description"], "categorie": sc["categorie"]})
                tableau[sc["id"]][systeme.nom] = jugement
        metriques[systeme.nom] = agreger(lignes)

    noms = [s.nom for s in systemes]
    entete = {"split": args.split, "modele": client.MODELE, "simule": args.simule,
              "date": time.strftime("%Y-%m-%d %H:%M")}
    (RESULTATS / "metrics.json").write_text(json.dumps({**entete, "metriques": metriques}, indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    md = [f"# Résultats de l'évaluation — split {args.split}", "",
          f"Modèle : `{client.MODELE}` · Date : {entete['date']}" + (" · ⚠️ LLM SIMULÉ, résultats sans valeur" if args.simule else ""),
          "", "| Métrique | " + " | ".join(noms) + " |", "|---" * (len(noms) + 1) + "|"]
    for m in next(iter(metriques.values())):
        md.append(f"| {m} | " + " | ".join(str(metriques[n][m]) for n in noms) + " |")
    md += ["", "## Détail par scénario", "", "| Scénario | Catégorie | " + " | ".join(noms) + " |",
           "|---" * (len(noms) + 2) + "|"]
    for sid, d in tableau.items():
        cellules = []
        for n in noms:
            j = d[n]
            rates = [k for k, v in j["checks"].items() if not v]
            cellules.append("✅" if j["reussi"] else "❌ " + ", ".join(rates))
        md.append(f"| {sid} {d['description']} | {d['categorie']} | " + " | ".join(cellules) + " |")
    (RESULTATS / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
