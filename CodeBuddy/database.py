"""Database helpers for CodeBuddy (SQLite).

Every query uses '?' placeholders (parameterized SQL), never string joining.
"""
import os
import sqlite3
from datetime import datetime, timezone

from flask import g, current_app

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DEFAULT_DB = os.path.join(BASE_DIR, "instance", "codebuddy.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    age           INTEGER NOT NULL CHECK (age BETWEEN 3 AND 120),
    xp            INTEGER NOT NULL DEFAULT 0 CHECK (xp >= 0),
    created_at    TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS progress (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id   INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    level_id     INTEGER NOT NULL CHECK (level_id BETWEEN 1 AND 8),
    status       TEXT    NOT NULL CHECK (status IN ('in_progress', 'completed')),
    completed_at TEXT,
    UNIQUE (student_id, level_id)
);

-- One row per level question a student has answered correctly.
CREATE TABLE IF NOT EXISTS level_answers (
    student_id  INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    level_id    INTEGER NOT NULL,
    question_id TEXT    NOT NULL,
    answered_at TEXT    NOT NULL,
    PRIMARY KEY (student_id, question_id)
);

-- Code Lab challenges and Robot missions (each pays XP only once).
CREATE TABLE IF NOT EXISTS special_challenges (
    student_id   INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    kind         TEXT    NOT NULL CHECK (kind IN ('lab', 'robot')),
    challenge_id TEXT    NOT NULL,
    completed_at TEXT    NOT NULL,
    PRIMARY KEY (student_id, kind, challenge_id)
);

CREATE TABLE IF NOT EXISTS rewards (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    badge_name TEXT    NOT NULL,
    earned_at  TEXT    NOT NULL,
    UNIQUE (student_id, badge_name)
);

CREATE TABLE IF NOT EXISTS quiz_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    score           INTEGER NOT NULL CHECK (score >= 0),
    total_questions INTEGER NOT NULL CHECK (total_questions > 0),
    completed_at    TEXT    NOT NULL
);
"""


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_db():
    """One database connection per request."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    """Create the database file and tables if they do not exist yet."""
    path = app.config["DATABASE"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


# ---------- students ----------
def create_student(name, username, age, password_hash):
    db = get_db()
    cur = db.execute(
        "INSERT INTO students (name, username, password_hash, age, xp, created_at) "
        "VALUES (?, ?, ?, ?, 0, ?)",
        (name, username, password_hash, age, utc_now()),
    )
    db.commit()
    return cur.lastrowid


def get_student(student_id):
    return get_db().execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()


def get_student_by_username(username):
    return get_db().execute("SELECT * FROM students WHERE username = ?", (username,)).fetchone()


def update_student_profile(student_id, name, age):
    db = get_db()
    db.execute("UPDATE students SET name = ?, age = ? WHERE id = ?", (name, age, student_id))
    db.commit()


def add_xp(student_id, amount):
    db = get_db()
    db.execute("UPDATE students SET xp = xp + ? WHERE id = ?", (amount, student_id))
    db.commit()


# ---------- level progress ----------
def get_progress(student_id):
    rows = get_db().execute(
        "SELECT level_id, status, completed_at FROM progress WHERE student_id = ?", (student_id,)
    ).fetchall()
    return {row["level_id"]: row for row in rows}


def ensure_progress(student_id, level_id):
    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO progress (student_id, level_id, status) VALUES (?, ?, 'in_progress')",
        (student_id, level_id),
    )
    db.commit()


def mark_level_completed(student_id, level_id):
    """Returns True only the first time a level is completed (so XP is paid once)."""
    ensure_progress(student_id, level_id)
    db = get_db()
    cur = db.execute(
        "UPDATE progress SET status = 'completed', completed_at = ? "
        "WHERE student_id = ? AND level_id = ? AND status != 'completed'",
        (utc_now(), student_id, level_id),
    )
    db.commit()
    return cur.rowcount == 1


def get_answered_ids(student_id):
    rows = get_db().execute(
        "SELECT question_id FROM level_answers WHERE student_id = ?", (student_id,)
    ).fetchall()
    return {row["question_id"] for row in rows}


def record_answer(student_id, level_id, question_id):
    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO level_answers (student_id, level_id, question_id, answered_at) "
        "VALUES (?, ?, ?, ?)",
        (student_id, level_id, question_id, utc_now()),
    )
    db.commit()


# ---------- special challenges (code lab + robot) ----------
def get_done_challenges(student_id, kind):
    rows = get_db().execute(
        "SELECT challenge_id FROM special_challenges WHERE student_id = ? AND kind = ?",
        (student_id, kind),
    ).fetchall()
    return {row["challenge_id"] for row in rows}


def count_done_challenges(student_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM special_challenges WHERE student_id = ?", (student_id,)
    ).fetchone()[0]


def record_challenge(student_id, kind, challenge_id):
    """Returns True if this is the first time the challenge was completed."""
    db = get_db()
    cur = db.execute(
        "INSERT OR IGNORE INTO special_challenges (student_id, kind, challenge_id, completed_at) "
        "VALUES (?, ?, ?, ?)",
        (student_id, kind, challenge_id, utc_now()),
    )
    db.commit()
    return cur.rowcount == 1


# ---------- rewards ----------
def get_rewards(student_id):
    rows = get_db().execute(
        "SELECT badge_name, earned_at FROM rewards WHERE student_id = ?", (student_id,)
    ).fetchall()
    return {row["badge_name"]: row["earned_at"] for row in rows}


def grant_badge(student_id, badge_name):
    """Returns True if the badge is new (the UNIQUE constraint blocks duplicates)."""
    db = get_db()
    cur = db.execute(
        "INSERT OR IGNORE INTO rewards (student_id, badge_name, earned_at) VALUES (?, ?, ?)",
        (student_id, badge_name, utc_now()),
    )
    db.commit()
    return cur.rowcount == 1


# ---------- quiz ----------
def count_quiz_results(student_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM quiz_results WHERE student_id = ?", (student_id,)
    ).fetchone()[0]


def best_quiz_score(student_id):
    row = get_db().execute(
        "SELECT MAX(score) AS best, MAX(total_questions) AS total FROM quiz_results WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    return (row["best"], row["total"]) if row["best"] is not None else (None, None)


def save_quiz_result(student_id, score, total):
    db = get_db()
    db.execute(
        "INSERT INTO quiz_results (student_id, score, total_questions, completed_at) VALUES (?, ?, ?, ?)",
        (student_id, score, total, utc_now()),
    )
    db.commit()
