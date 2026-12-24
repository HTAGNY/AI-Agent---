import argparse
import json
import os
import sys
import tempfile
import time
import types
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from orientation.llm import client  # noqa: E402

DOSSIER_EVALUATION = Path(__file__).parent
RESULTATS = DOSSIER_EVALUATION / "results"



def sauvegarder_json(chemin: Path, contenu: dict) -> None:
    """Sauvegarde JSON avec gestion des verrouillages temporaires Windows."""
    temporaire = chemin.with_name(
        f"{chemin.stem}_{os.getpid()}.tmp"
    )

    texte = json.dumps(
        contenu,
        indent=2,
        ensure_ascii=False
    )

    temporaire.write_text(texte, encoding="utf-8")

    derniere_erreur = None

    # Plusieurs tentatives en cas de verrouillage temporaire OneDrive.
    for tentative in range(5):
        try:
            os.replace(temporaire, chemin)
            return
        except PermissionError as erreur:
            derniere_erreur = erreur
            time.sleep(0.5 * (tentative + 1))

    # Dernier recours : écriture directe du petit fichier JSON.
    try:
        chemin.write_text(texte, encoding="utf-8")
        temporaire.unlink(missing_ok=True)
    except OSError:
        raise derniere_erreur



def isoler_donnees(dossier: Path, traces: Path) -> None:
    """Les évaluations n'écrivent jamais dans les données réelles."""
    import orientation.services.memoire as memoire
    import orientation.services.preferences as preferences
    import orientation.services.profil as profil
    import orientation.workflow.graphe as graphe

    profil.DOSSIER = dossier / "sessions"
    memoire.DB = dossier / "memoire.sqlite3"
    preferences.DB = dossier / "preferences.sqlite3"
    graphe.TRACES = traces


def activer_llm_simule() -> None:
    """Mode technique hors ligne. Ses résultats n'ont aucune valeur expérimentale."""
    from orientation.schemas import Analyse

    def faux_chat(model, messages, format=None, options=None, **_):
        contenu = (
            json.dumps({"skill": "discussion", "profil": {}})
            if format else "Réponse simulée."
        )
        return types.SimpleNamespace(
            message=types.SimpleNamespace(content=contenu)
        )

    client.chat = faux_chat


class Harness:
    nom = "harness"

    def __init__(self):
        from orientation.workflow import graphe
        self.graphe = graphe

    def traiter(self, session: str, message: str) -> dict:
        final = self.graphe.traiter(session, message)
        resultat = final["resultat"]
        trace = final["trace"]

        return {
            "texte": resultat["texte"],
            "statut": resultat["statut"],
            "skill": final.get("skill"),
            "sources": resultat["sources"],
            "appels_llm": sum(
                1 for e in trace if e["type"] == "llm"
            ),
            "appels_outils": sum(
                1 for e in trace if e["type"] == "outil"
            ),
            "erreurs_outils": sum(
                1 for e in trace
                if e["type"] in ("outil_refuse", "outil_entree_invalide")
                or (e["type"] == "outil" and not e.get("ok"))
            ),
            "chemin": " → ".join(
                e["nom"] for e in trace
                if e["type"] in ("noeud", "decision")
            )
        }


def executer(systeme, scenario: dict) -> dict:
    session = f"eval-{scenario['id']}-{systeme.nom}"
    debut_total = time.time()
    sortie = None

    for i, message in enumerate(scenario["turns"], start=1):
        debut = time.time()

        print(
            f"    [{scenario['id']}] "
            f"Tour {i}/{len(scenario['turns'])} : appel en cours",
            flush=True
        )

        sortie = systeme.traiter(session, message)

        print(
            f"    [{scenario['id']}] "
            f"Tour {i} terminé en {time.time() - debut:.1f}s",
            flush=True
        )

    if sortie is None:
        raise RuntimeError("Le scénario ne contient aucun tour.")

    sortie["duree_s"] = round(time.time() - debut_total, 2)
    return sortie


def jugement_erreur_technique(erreur: str) -> dict:
    """Une panne technique est distinguée d'un échec fonctionnel."""
    return {
        "reussi": False,
        "checks": {},
        "actions_inutiles": 0,
        "erreur_technique": erreur
    }


def agreger(lignes: list[dict]) -> dict:
    n = len(lignes)

    if not n:
        return {"scenarios": 0}

    def pct(cle):
        concernes = [
            ligne["jugement"]["checks"][cle]
            for ligne in lignes
            if cle in ligne["jugement"].get("checks", {})
        ]
        return (
            round(100 * sum(concernes) / len(concernes), 1)
            if concernes else "n/a"
        )

    completes = [
        ligne for ligne in lignes
        if not ligne.get("erreur_technique")
    ]

    return {
        "scenarios": n,
        "scenarios_evalues": len(completes),
        "erreurs_techniques": n - len(completes),
        "succes_tache_%": round(
            100 * sum(l["jugement"]["reussi"] for l in lignes) / n, 1
        ),
        "bon_comportement_%": pct("comportement"),
        "bon_skill_%": pct("skill"),
        "sources_si_requises_%": pct("sources"),
        "erreurs_outils": sum(
            l["sortie"].get("erreurs_outils", 0) for l in completes
        ),
        "actions_inutiles": sum(
            l["jugement"].get("actions_inutiles", 0) for l in completes
        ),
        "appels_llm_moyens": (
            round(
                sum(l["sortie"].get("appels_llm", 0) for l in completes)
                / len(completes), 2
            ) if completes else "n/a"
        ),
        "duree_moyenne_s": (
            round(
                sum(l["sortie"].get("duree_s", 0) for l in completes)
                / len(completes), 2
            ) if completes else "n/a"
        )
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--split", choices=["dev", "test", "tous"], default="test"
    )
    parser.add_argument(
        "--systemes",
        default="harness,prompt_seul,pipeline_fige"
    )
    parser.add_argument("--simule", action="store_true")
    args = parser.parse_args()

    noms_demandes = [
        nom.strip() for nom in args.systemes.split(",") if nom.strip()
    ]

    disponibles = {
        "harness": Harness,
    }

    from baselines import PipelineFige, PromptSeul
    from juge import juger

    disponibles.update({
        "prompt_seul": PromptSeul,
        "pipeline_fige": PipelineFige
    })

    inconnus = [n for n in noms_demandes if n not in disponibles]
    if inconnus:
        parser.error(f"Systèmes inconnus : {', '.join(inconnus)}")

    if not noms_demandes:
        parser.error("Aucun système sélectionné.")

    if args.simule:
        activer_llm_simule()

    RESULTATS.mkdir(parents=True, exist_ok=True)

    # Empêche deux campagnes de modifier simultanément leurs ressources.
    verrou = RESULTATS / ".evaluation.lock"

    try:
        fd = os.open(
            str(verrou),
            os.O_CREAT | os.O_EXCL | os.O_WRONLY
        )
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(f"PID={os.getpid()}\n")
            f.write(f"Date={datetime.now().isoformat()}\n")
    except FileExistsError:
        raise RuntimeError(
            f"Une évaluation semble déjà active. "
            f"Vérifie le verrou : {verrou}"
        )

    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dossier_run = RESULTATS / f"run_{horodatage}"
    dossier_run.mkdir(parents=True)

    traces = dossier_run / "traces"
    traces.mkdir()

    try:
        isoler_donnees(
            Path(tempfile.mkdtemp(prefix="eval_next_step_")),
            traces
        )

        scenarios = json.loads(
            (DOSSIER_EVALUATION / "scenarios.json").read_text(
                encoding="utf-8"
            )
        )

        if args.split != "tous":
            scenarios = [
                s for s in scenarios if s["split"] == args.split
            ]

        if not scenarios:
            raise RuntimeError(
                f"Aucun scénario trouvé pour le split {args.split}."
            )

        systemes = [
            disponibles[n]() for n in noms_demandes
        ]

        metriques = {}
        tableau = {}

        for systeme in systemes:
            lignes = []
            fichier_raw = dossier_run / f"raw_{systeme.nom}.jsonl"

            print(
                f"\n===== DÉBUT : {systeme.nom} =====",
                flush=True
            )

            with fichier_raw.open(
                "x", encoding="utf-8"
            ) as fichier:

                for sc in scenarios:
                    print(
                        f"\n[{systeme.nom}] {sc['id']} "
                        f"{sc['description']} ...",
                        flush=True
                    )

                    erreur_technique = None

                    try:
                        sortie = executer(systeme, sc)
                        jugement = juger(sc["attendu"], sortie)

                    except Exception as e:
                        erreur_technique = (
                            f"{type(e).__name__}: {e}"
                        )
                        print(
                            f"[ERREUR TECHNIQUE] {sc['id']} : "
                            f"{erreur_technique}",
                            flush=True
                        )

                        sortie = {
                            "texte": "",
                            "statut": "erreur_technique",
                            "skill": None,
                            "sources": [],
                            "appels_llm": 0,
                            "appels_outils": 0,
                            "erreurs_outils": 0,
                            "duree_s": 0
                        }
                        jugement = jugement_erreur_technique(
                            erreur_technique
                        )

                    ligne = {
                        "id": sc["id"],
                        "categorie": sc["categorie"],
                        "sortie": sortie,
                        "jugement": jugement
                    }

                    if erreur_technique:
                        ligne["erreur_technique"] = erreur_technique

                    lignes.append(ligne)

                    fichier.write(
                        json.dumps(
                            ligne, ensure_ascii=False
                        ) + "\n"
                    )
                    fichier.flush()
                    os.fsync(fichier.fileno())

                    tableau.setdefault(
                        sc["id"],
                        {
                            "description": sc["description"],
                            "categorie": sc["categorie"]
                        }
                    )
                    tableau[sc["id"]][systeme.nom] = jugement

                    # Point de sauvegarde après chaque scénario.
                    sauvegarder_json(
                        dossier_run / "checkpoint.json",
                        {
                            "systeme_en_cours": systeme.nom,
                            "scenarios_termines": len(lignes),
                            "total_scenarios": len(scenarios),
                            "date": datetime.now().isoformat()
                        }
                    )

            metriques[systeme.nom] = agreger(lignes)

            print(
                f"===== FIN : {systeme.nom} =====",
                flush=True
            )

        entete = {
            "split": args.split,
            "modele": client.MODELE,
            "simule": args.simule,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "systemes": noms_demandes
        }

        sauvegarder_json(
            dossier_run / "metrics.json",
            {**entete, "metriques": metriques}
        )

        noms = noms_demandes

        md = [
            f"# Résultats de l'évaluation — split {args.split}",
            "",
            f"Modèle : `{client.MODELE}` · Date : {entete['date']}",
            (
                "⚠️ LLM SIMULÉ : résultats sans valeur expérimentale."
                if args.simule else ""
            ),
            "",
            f"Campagne : `{dossier_run.name}`",
            "",
            "| Métrique | " + " | ".join(noms) + " |",
            "|---" * (len(noms) + 1) + "|"
        ]

        for metrique in next(iter(metriques.values())):
            md.append(
                f"| {metrique} | "
                + " | ".join(
                    str(metriques[n].get(metrique, "n/a"))
                    for n in noms
                )
                + " |"
            )

        md += [
            "",
            "## Détail par scénario",
            "",
            "| Scénario | Catégorie | " + " | ".join(noms) + " |",
            "|---" * (len(noms) + 2) + "|"
        ]

        for sid, details in tableau.items():
            cellules = []

            for nom in noms:
                jugement = details[nom]

                if jugement.get("erreur_technique"):
                    cellules.append("⚠️ erreur technique")
                else:
                    rates = [
                        k for k, v in jugement.get("checks", {}).items()
                        if not v
                    ]
                    cellules.append(
                        "✅" if jugement["reussi"]
                        else "❌ " + ", ".join(rates)
                    )

            md.append(
                f"| {sid} {details['description']} | "
                f"{details['categorie']} | "
                + " | ".join(cellules)
                + " |"
            )

        (dossier_run / "report.md").write_text(
            "\n".join(md) + "\n",
            encoding="utf-8"
        )

        print("\n" + "\n".join(md))
        print(f"\nRésultats sauvegardés dans : {dossier_run}")

    finally:
        verrou.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
