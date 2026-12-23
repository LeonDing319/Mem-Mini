"""
Long-term memory: one small SQLite file per person.

    semantic     lasting facts about the person, one per row       "Has a puppy named Bobo"
    episodic     things that happened, one per row, with the time  a call summary, something seen
    core         who the person is, a new row every night          about + interests
    procedural   how to talk with this person, a new row every night  "Story first, then the facts"
    spend        tokens used by each background model call

Working memory (the call going on right now) is not in this file: it lives inside the call
and is gone at hang-up.

Each fact and episode also keeps its embedding, so it can be found by meaning.
Nothing here commits. Callers wrap their writes in `with db:`, so a job that fails half way
leaves nothing half written.
"""
import os
import sqlite3
import time

from .embed import embed


def connect(path: str) -> sqlite3.Connection:
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS semantic (
            id INTEGER PRIMARY KEY, content TEXT, kind TEXT, at REAL,
            valid INTEGER DEFAULT 1, vec BLOB
        );
        CREATE TABLE IF NOT EXISTS episodic (
            id INTEGER PRIMARY KEY, content TEXT, kind TEXT, at REAL,
            category TEXT, vec BLOB
        );
        CREATE TABLE IF NOT EXISTS core (at REAL, content TEXT);
        CREATE TABLE IF NOT EXISTS procedural (at REAL, content TEXT);
        CREATE TABLE IF NOT EXISTS spend (at REAL, step TEXT, tokens_in INTEGER, tokens_out INTEGER);
    """)
    return db


def _vec(content: str) -> bytes:
    return embed([content])[0].tobytes()


# ---------- semantic: facts ----------

def add_fact(db, content: str, kind: str) -> None:
    db.execute("INSERT INTO semantic (content, kind, at, vec) VALUES (?, ?, ?, ?)",
               (content, kind, time.time(), _vec(content)))


def update_fact(db, fact_id: int, content: str, kind: str) -> None:
    """The fact changed (the puppy has a new name): overwrite it."""
    db.execute("UPDATE semantic SET content = ?, kind = ?, at = ?, vec = ? WHERE id = ?",
               (content, kind, time.time(), _vec(content), fact_id))


def retire_facts(db, fact_ids: list[int]) -> None:
    """Outdated or merged away: kept in the file, but never read again."""
    db.executemany("UPDATE semantic SET valid = 0 WHERE id = ?", [(i,) for i in fact_ids])


def facts(db) -> list[sqlite3.Row]:
    return db.execute("SELECT * FROM semantic WHERE valid = 1 ORDER BY at").fetchall()


# ---------- episodic: things that happened ----------

def add_episode(db, content: str, kind: str, category: str | None = None) -> None:
    """kind is 'call' or 'observation'. category (bird, plant...) only for observations."""
    db.execute("INSERT INTO episodic (content, kind, at, category, vec) VALUES (?, ?, ?, ?, ?)",
               (content, kind, time.time(), category, _vec(content)))


def episodes(db, since: float = 0, kind: str | None = None) -> list[sqlite3.Row]:
    rows = db.execute("SELECT * FROM episodic WHERE at > ? ORDER BY at", (since,)).fetchall()
    return [r for r in rows if kind in (None, r["kind"])]


# ---------- core and procedural: rewritten every night ----------

def latest(db, table: str) -> sqlite3.Row | None:
    """The newest row of 'core' or 'procedural'. Older rows stay as history."""
    return db.execute(f"SELECT * FROM {table} ORDER BY at DESC LIMIT 1").fetchone()


def save(db, table: str, content: str) -> None:
    db.execute(f"INSERT INTO {table} VALUES (?, ?)", (time.time(), content))


# ---------- spend ----------

def add_spend(db, step: str, tokens_in: int, tokens_out: int) -> None:
    db.execute("INSERT INTO spend VALUES (?, ?, ?, ?)", (time.time(), step, tokens_in, tokens_out))
