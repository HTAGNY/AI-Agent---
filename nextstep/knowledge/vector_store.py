"""SQLite-backed vector store with cosine similarity (no extra dependency)."""
import json, math, sqlite3
from pathlib import Path
from typing import Iterable

class SQLiteVectorStore:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS chunks (
                id TEXT PRIMARY KEY, source_id TEXT NOT NULL, title TEXT NOT NULL,
                organisation TEXT NOT NULL, url TEXT NOT NULL, text TEXT NOT NULL,
                embedding TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
            con.execute("CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id)")

    def _connect(self):
        return sqlite3.connect(str(self.db_path))

    def upsert(self, records: Iterable[dict]) -> int:
        rows = [(r["id"], r["source_id"], r["title"], r["organisation"], r["url"],
                 r["text"], json.dumps(r["embedding"])) for r in records]
        with self._connect() as con:
            con.executemany("""INSERT INTO chunks(id,source_id,title,organisation,url,text,embedding)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                source_id=excluded.source_id,title=excluded.title,organisation=excluded.organisation,
                url=excluded.url,text=excluded.text,embedding=excluded.embedding,updated_at=CURRENT_TIMESTAMP""", rows)
        return len(rows)

    def search(self, query_embedding: list[float], limit: int = 5) -> list[dict]:
        if limit < 1:
            return []
        with self._connect() as con:
            rows = con.execute("SELECT id,source_id,title,organisation,url,text,embedding FROM chunks").fetchall()
        scored=[]
        qnorm=math.sqrt(sum(x*x for x in query_embedding))
        if not qnorm: return []
        for row in rows:
            vec=json.loads(row[6])
            if len(vec) != len(query_embedding): continue
            denom=qnorm*math.sqrt(sum(x*x for x in vec))
            score=sum(a*b for a,b in zip(query_embedding,vec))/denom if denom else 0.0
            scored.append((score, row))
        scored.sort(key=lambda x:x[0], reverse=True)
        return [{"id":r[0],"source_id":r[1],"title":r[2],"organisation":r[3],
                 "url":r[4],"text":r[5],"score":score} for score,r in scored[:limit]]

    def count(self) -> int:
        with self._connect() as con:
            return con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
