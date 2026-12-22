"""Conversation en ligne de commande.

    python -m premierpas                 (conversation, « q » pour quitter)
    python -m premierpas "Ta question"   (commence par cette question)

Pour un texte de plusieurs lignes (CV, annonce) : écrire « coller », coller le
texte, puis écrire « FIN » seul sur une ligne.
"""
import sys

from premierpas.agent import Agent
from premierpas.connaissances.recherche import Recherche
from premierpas.llm import ClientOllama
from premierpas.profil import Profil
from premierpas.web import charger_env


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    charger_env()
    client = ClientOllama()
    agent, profil, attente = Agent(client, Recherche(client)), Profil(), None
    message = " ".join(sys.argv[1:])
    while True:
        if message:
            r = agent.repondre(message, profil, attente)
            profil, attente = r.profil, r.attente
            print(f"\n{r.texte}\n")
            if attente and attente.champ in ("cv", "annonce"):
                print("(Donne le chemin du fichier. Pour coller un texte : écris « coller », colle-le, puis écris FIN seul sur une ligne.)")
            for s in r.sources:
                print(f"[{s.numero}] {s.titre} — {s.organisation} (consulté le {s.consulte_le})\n    {s.url}")
            print(f"(skill : {r.destination} | trace : {r.trace_id})")
        try:
            message = input("\nToi > ").strip()
            if message.lower() == "coller":
                message = "\n".join(iter(input, "FIN"))
        except (EOFError, KeyboardInterrupt):
            break
        if message.lower() in ("q", "quitter"):
            break


if __name__ == "__main__":
    main()
