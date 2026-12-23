"""Mémoire persistante de NEXT STEP : transcript complet et faits utiles par session.
Le transcript complet est conservé localement; seule une fenêtre récente est envoyée au LLM.
"""
import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB = Path(__file__).resolve().parents[3] / "data" / "nextstep_memory.sqlite3"

def _connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("""CREATE TABLE IF NOT EXISTS turns (
        id INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT NOT NULL,
        role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)""")
    conn.execute("""CREATE INDEX IF NOT EXISTS idx_turns_session_id ON turns(session, id)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS memory (
        session TEXT PRIMARY KEY, facts TEXT NOT NULL DEFAULT '{}',
        summary TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL)""")
    return conn

def ajouter_tour(session: str, role: str, content: str) -> None:
    if role not in {"user", "assistant"} or not content:
        return
    with _connect() as conn:
        conn.execute("INSERT INTO turns(session,role,content,created_at) VALUES(?,?,?,?)",
                     (session, role, content, datetime.now(timezone.utc).isoformat()))

def historique(session: str, limite: int = 24) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT role,content FROM turns WHERE session=? ORDER BY id DESC LIMIT ?",
                            (session, limite)).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]

def historique_complet(session: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT role,content,created_at FROM turns WHERE session=? ORDER BY id",
                            (session,)).fetchall()
    return [{"role": r, "content": c, "created_at": t} for r, c, t in rows]

def charger_faits(session: str) -> dict:
    with _connect() as conn:
        row = conn.execute("SELECT facts,summary FROM memory WHERE session=?", (session,)).fetchone()
    return {"facts": json.loads(row[0]), "summary": row[1]} if row else {"facts": {}, "summary": ""}

def sauvegarder_faits(session: str, facts: dict, summary: str = "") -> None:
    payload = json.dumps(facts, ensure_ascii=False)
    with _connect() as conn:
        conn.execute("""INSERT INTO memory(session,facts,summary,updated_at) VALUES(?,?,?,?)
        ON CONFLICT(session) DO UPDATE SET facts=excluded.facts,summary=excluded.summary,updated_at=excluded.updated_at""",
        (session, payload, summary, datetime.now(timezone.utc).isoformat()))

def effacer(session: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM turns WHERE session=?", (session,))
        conn.execute("DELETE FROM memory WHERE session=?", (session,))
