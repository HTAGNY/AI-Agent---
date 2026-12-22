"""Compare les trois méthodes de recherche. Aucun texte n'est généré ici.

    python -m premierpas.evaluation.evaluer_recherche developpement
"""
import json
import sys
from pathlib import Path

from premierpas.connaissances.recherche import Recherche
from premierpas.llm import ClientOllama


def main() -> None:
    split = sys.argv[1] if len(sys.argv) > 1 else "developpement"
    questions = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))
    questions = [q for q in questions if q["split"] == split]
    recherche = Recherche(ClientOllama())
    avec_reponse = [q for q in questions if q["fiches"]]
    print(f"{split} : {len(recherche.passages)} passages, {len(avec_reponse)} questions avec réponse")
    for methode in ("bm25", "dense", "hybride"):
        rangs = []
        for q in avec_reponse:
            trouves = [t.passage.fiche for t in recherche.chercher(q["question"], 10, methode)]
            rangs.append(next((r for r, f in enumerate(trouves, 1) if f in q["fiches"]), 99))
        print(f"{methode:8} bonne fiche 1re : {sum(r == 1 for r in rangs)}  dans les 4 : "
              f"{sum(r <= 4 for r in rangs)}  rangs {rangs}")
    print("Meilleure similarité par question (choix du seuil d'abstention) :")
    for q in questions:
        t = max(recherche.chercher(q["question"], 4), key=lambda t: t.similarite)
        print(f"  {q['id']} {t.similarite:.3f} {'avec' if q['fiches'] else 'SANS'} réponse  {t.passage.fiche:28} {q['question']}")


if __name__ == "__main__":
    main()
