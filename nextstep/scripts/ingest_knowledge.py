from nextstep.knowledge.ingest import ingest_documents

if __name__ == "__main__":
    result=ingest_documents()
    print("Ingestion terminée :")
    for key,value in result.items(): print(f"- {key}: {value}")
