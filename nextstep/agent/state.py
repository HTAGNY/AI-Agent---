"""SQLite persistence for a conversation's minimal learner profile."""
import json
import os
import sqlite3
from pathlib import Path
from nextstep.models import UserProfile

DB = Path(os.getenv("NEXTSTEP_STATE_DB", "nextstep/data/nextstep.sqlite3"))

def init_state_store():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS learner_state (
            session_id TEXT PRIMARY KEY, age_band TEXT, situation TEXT, goals_json TEXT, skills_json TEXT
        )""")
        columns = {row[1] for row in con.execute("PRAGMA table_info(learner_state)")}
        if "profile_json" not in columns:
            con.execute("ALTER TABLE learner_state ADD COLUMN profile_json TEXT")

def save_profile(session_id: str, profile: UserProfile):
    init_state_store()
    payload = json.dumps(profile.model_dump(), ensure_ascii=False)
    with sqlite3.connect(DB) as con:
        con.execute("""INSERT INTO learner_state
        (session_id, age_band, situation, goals_json, skills_json, profile_json)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(session_id) DO UPDATE SET age_band=excluded.age_band,
        situation=excluded.situation, goals_json=excluded.goals_json,
        skills_json=excluded.skills_json, profile_json=excluded.profile_json""",
        (session_id, profile.age_band, profile.situation, json.dumps(profile.goals),
         json.dumps(profile.skills), payload))

def load_profile(session_id: str):
    init_state_store()
    with sqlite3.connect(DB) as con:
        row = con.execute(
            "SELECT profile_json, age_band, situation, goals_json, skills_json "
            "FROM learner_state WHERE session_id=?", (session_id,)
        ).fetchone()
    if not row:
        return None
    if row[0]:
        return UserProfile(**json.loads(row[0]))
    return UserProfile(age_band=row[1], situation=row[2], goals=json.loads(row[3]), skills=json.loads(row[4]))
