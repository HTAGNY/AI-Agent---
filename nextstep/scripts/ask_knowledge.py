"""Ask NEXT STEP's local RAG knowledge base from the terminal."""
import argparse
from nextstep.knowledge.rag import RAGService
from nextstep.agent.router import detect_intent


def main():
    parser = argparse.ArgumentParser(description="Interroger la base documentaire NEXT STEP")
    parser.add_argument("question", nargs="+", help="Question à poser en français")
    args = parser.parse_args()
    question = " ".join(args.question)
    domain = detect_intent(question)
    if domain == "unknown":
        domain = "general"
    answer, sources = RAGService().answer(question, domain=domain)
    print("\nNEXT STEP\n---------\n")
    print(answer)
    if sources:
        print("\nSources consultées :")
        for source in sources:
            print(f"- {source.title} ({source.organisation}) : {source.url}")

if __name__ == "__main__":
    main()
