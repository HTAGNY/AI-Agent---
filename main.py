import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from orientation.workflow.graphe import traiter  # noqa: E402

session = input("Identifiant de session (ex : lucie) : ").strip() or "demo"
while True:
    message = input("\nToi : ").strip()
    if message in ("", "quit", "exit"):
        break
    final = traiter(session, message)
    r = final["resultat"]
    print(f"\nAgent [{final.get('skill')} / {r['statut']}] :\n{r['texte']}")
    for s in r["sources"]:
        print("  source :", s)
    print("  trace :", " -> ".join(e["nom"] for e in final["trace"] if e["type"] in ("noeud", "decision")))