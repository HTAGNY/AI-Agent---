"""Stockage SQLite des préférences utilisateur, séparé du profil académique."""
import json
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[3] / "data" / "user_preferences.sqlite3"

def _connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB)
    conn.execute("CREATE TABLE IF NOT EXISTS preferences (session TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    return conn

def charger(session: str) -> dict:
    with _connect() as conn:
        row = conn.execute("SELECT payload FROM preferences WHERE session=?", (session,)).fetchone()
    return json.loads(row[0]) if row else {"domaines": [], "regions": [], "types_formation": [], "alternance": None, "mobilite": None, "budget_transport": None, "modalites": [], "domaines_exclus": [], "mots_exclus": [], "notes": ""}

def sauvegarder(session: str, preferences: dict) -> None:
    autorises = {"domaines", "regions", "types_formation", "alternance", "mobilite", "budget_transport", "modalites", "domaines_exclus", "mots_exclus", "notes"}
    propres = {k: v for k, v in preferences.items() if k in autorises}
    with _connect() as conn:
        conn.execute("INSERT INTO preferences(session,payload,updated_at) VALUES(?,?,CURRENT_TIMESTAMP) ON CONFLICT(session) DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP", (session, json.dumps(propres, ensure_ascii=False)))

def supprimer(session: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM preferences WHERE session=?", (session,))
