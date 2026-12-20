"""Ingest curated JSON knowledge documents into the local vector store."""
import json, os, hashlib
from pathlib import Path
from nextstep.knowledge.chunker import chunk_text
from nextstep.knowledge.vector_store import SQLiteVectorStore
from nextstep.llm.ollama_client import OllamaClient

DOCS_DIR = Path(__file__).with_name("documents")

def ingest_documents(client: OllamaClient | None = None, store: SQLiteVectorStore | None = None,
                     docs_dir: Path | None = None) -> dict:
    client = client or OllamaClient()
    store = store or SQLiteVectorStore(os.getenv("NEXTSTEP_DB_PATH", "nextstep/data/knowledge.sqlite3"))
    docs_dir = docs_dir or DOCS_DIR
    records=[]; source_count=0
    for path in sorted(docs_dir.glob("*.json")):
        doc=json.loads(path.read_text(encoding="utf-8"))
        required={"id","title","organisation","url","content"}
        if not required.issubset(doc):
            raise ValueError(f"Document {path.name} : champs manquants {sorted(required-set(doc))}")
        chunks=chunk_text(doc["content"])
        vectors=client.embed([f"passage: {chunk}" for chunk in chunks])
        for index,(chunk,vector) in enumerate(zip(chunks,vectors)):
            chunk_id=hashlib.sha256(f"{doc['id']}:{index}:{chunk}".encode()).hexdigest()
            records.append({"id":chunk_id,"source_id":doc["id"],"title":doc["title"],
                "organisation":doc["organisation"],"url":doc["url"],"text":chunk,"embedding":vector})
        source_count += 1
    count=store.upsert(records)
    return {"documents":source_count,"chunks_upserted":count,"total_chunks":store.count()}
