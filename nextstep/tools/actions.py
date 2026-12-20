"""Session-scoped action tracking backed by a local SQLite database."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

DB = Path("nextstep/data/nextstep.sqlite3")


def init_db() -> None:
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(session_id, title)
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_actions_session ON actions(session_id, id)")


def save_action(session_id: str, title: str) -> dict:
    """Save one action once per session; return its database identifier."""
    if not session_id or not title or not title.strip():
        raise ValueError("session_id et title sont obligatoires")
    init_db()
    clean_title = title.strip()
    with sqlite3.connect(DB) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO actions(session_id, title) VALUES(?, ?)",
            (session_id, clean_title),
        )
        row = conn.execute(
            "SELECT id, done FROM actions WHERE session_id=? AND title=?",
            (session_id, clean_title),
        ).fetchone()
    return {"saved": True, "id": row[0], "title": clean_title, "done": bool(row[1])}


def save_action_plan(session_id: str, titles: Iterable[str]) -> list[dict]:
    return [save_action(session_id, title) for title in titles if title and title.strip()]


def list_actions(session_id: str) -> list[dict]:
    if not session_id:
        return []
    init_db()
    with sqlite3.connect(DB) as conn:
        rows = conn.execute(
            "SELECT id, title, done, created_at FROM actions WHERE session_id=? ORDER BY id",
            (session_id,),
        ).fetchall()
    return [
        {"id": row[0], "title": row[1], "done": bool(row[2]), "created_at": row[3]}
        for row in rows
    ]


def set_action_done(session_id: str, action_id: int, done: bool = True) -> bool:
    if not session_id or not isinstance(action_id, int):
        return False
    init_db()
    with sqlite3.connect(DB) as conn:
        cursor = conn.execute(
            "UPDATE actions SET done=? WHERE id=? AND session_id=?",
            (int(done), action_id, session_id),
        )
    return cursor.rowcount == 1


def delete_action(session_id: str, action_id: int) -> bool:
    if not session_id or not isinstance(action_id, int):
        return False
    init_db()
    with sqlite3.connect(DB) as conn:
        cursor = conn.execute(
            "DELETE FROM actions WHERE id=? AND session_id=?", (action_id, session_id)
        )
    return cursor.rowcount == 1


def search_official_sources(query: str):
    from nextstep.knowledge.retriever import search_sources
    return search_sources(query)
