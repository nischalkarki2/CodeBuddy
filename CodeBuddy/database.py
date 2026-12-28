"""CodeBuddy database helpers: SQLite + Neon PostgreSQL."""

import os
import sqlite3
from datetime import datetime, timezone
from flask import g, current_app

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DEFAULT_DB = os.path.join(BASE_DIR, "instance", "codebuddy.db")


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def is_postgres():
    return current_app.config["DATABASE"].startswith(
        ("postgres://", "postgresql://")
    )


class DatabaseConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        if not is_postgres():
            return self.connection.execute(sql, params)

        sql = sql.replace("?", "%s")

        if "INSERT OR IGNORE INTO" in sql:
            sql = sql.replace("INSERT OR IGNORE INTO", "INSERT INTO", 1)
            sql += " ON CONFLICT DO NOTHING"

        return self.connection.execute(sql, params)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def get_db():
    if "db" not in g:
        if is_postgres():
            import psycopg
            from psycopg.rows import dict_row

            connection = psycopg.connect(
                current_app.config["DATABASE"],
                row_factory=dict_row,
                connect_timeout=10,
                sslmode="require",
            )
        else:
            connection = sqlite3.connect(current_app.config["DATABASE"])
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")

        g.db = DatabaseConnection(connection)

    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    if app.config["DATABASE"].startswith(("postgres://", "postgresql://")):
        import psycopg

        conn = psycopg.connect(
            app.config["DATABASE"],
            connect_timeout=10,
            sslmode="require",
        )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "ALTER TABLE students ADD COLUMN IF NOT EXISTS guardian_email TEXT"
                )
                cur.execute(
                    "ALTER TABLE students ADD COLUMN IF NOT EXISTS "
                    "email_verified INTEGER NOT NULL DEFAULT 0"
                )
                cur.execute(
                    "CREATE UNIQUE INDEX IF NOT EXISTS idx_students_guardian_email "
                    "ON students (LOWER(guardian_email)) "
                    "WHERE guardian_email IS NOT NULL"
                )
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS email_otps (
                        id BIGSERIAL PRIMARY KEY,
                        student_id BIGINT NOT NULL
                            REFERENCES students(id) ON DELETE CASCADE,
                        purpose TEXT NOT NULL
                            CHECK (purpose IN ('signup', 'reset', 'change_email')),
                        otp_hash TEXT NOT NULL,
                        expires_at TEXT NOT NULL,
                        attempts INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT NOT NULL
                    )
                """)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return

    path = app.config["DATABASE"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        age INTEGER NOT NULL CHECK (age BETWEEN 3 AND 120),
        xp INTEGER NOT NULL DEFAULT 0 CHECK (xp >= 0),
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        level_id INTEGER NOT NULL CHECK (level_id BETWEEN 1 AND 8),
        status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed')),
        completed_at TEXT,
        UNIQUE (student_id, level_id)
    );
    CREATE TABLE IF NOT EXISTS level_answers (
        student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        level_id INTEGER NOT NULL,
        question_id TEXT NOT NULL,
        answered_at TEXT NOT NULL,
        PRIMARY KEY (student_id, question_id)
    );
    CREATE TABLE IF NOT EXISTS special_challenges (
        student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        kind TEXT NOT NULL CHECK (kind IN ('lab', 'robot')),
        challenge_id TEXT NOT NULL,
        completed_at TEXT NOT NULL,
        PRIMARY KEY (student_id, kind, challenge_id)
    );
    CREATE TABLE IF NOT EXISTS rewards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        badge_name TEXT NOT NULL,
        earned_at TEXT NOT NULL,
        UNIQUE (student_id, badge_name)
    );
    CREATE TABLE IF NOT EXISTS pet_state (
        student_id INTEGER PRIMARY KEY REFERENCES students(id) ON DELETE CASCADE,
        pet_name TEXT NOT NULL DEFAULT 'Buddy',
        energy INTEGER NOT NULL DEFAULT 50 CHECK (energy BETWEEN 0 AND 100),
        color TEXT NOT NULL DEFAULT 'blue',
        accessory TEXT NOT NULL DEFAULT 'none',
        updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS quiz_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
        score INTEGER NOT NULL CHECK (score >= 0),
        total_questions INTEGER NOT NULL CHECK (total_questions > 0),
        completed_at TEXT NOT NULL
    );
    """)

    # Authentication fields for parent/guardian email verification.
    student_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(students)")
    }

    if "guardian_email" not in student_columns:
        conn.execute("ALTER TABLE students ADD COLUMN guardian_email TEXT")

    if "email_verified" not in student_columns:
        conn.execute(
            "ALTER TABLE students ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0"
        )

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_students_guardian_email
        ON students(guardian_email COLLATE NOCASE)
        WHERE guardian_email IS NOT NULL
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS email_otps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            purpose TEXT NOT NULL CHECK (purpose IN ('signup', 'reset', 'change_email')),
            otp_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# Students

def create_student(name, username, age, password_hash, guardian_email=None):
    db = get_db()
    if is_postgres():
        cur = db.execute(
            """INSERT INTO students
            (name, username, password_hash, age, xp, created_at, guardian_email)
            VALUES (?, ?, ?, ?, 0, ?, ?) RETURNING id""",
            (name, username, password_hash, age, utc_now(), guardian_email),
        )
        new_id = cur.fetchone()["id"]
    else:
        cur = db.execute(
            """INSERT INTO students
            (name, username, password_hash, age, xp, created_at, guardian_email)
            VALUES (?, ?, ?, ?, 0, ?, ?)""",
            (name, username, password_hash, age, utc_now(), guardian_email),
        )
        new_id = cur.lastrowid
    db.commit()
    return new_id


def get_student(student_id):
    return get_db().execute(
        "SELECT * FROM students WHERE id = ?", (student_id,)
    ).fetchone()


def get_student_by_username(username):
    if is_postgres():
        return get_db().execute(
            "SELECT * FROM students WHERE LOWER(username) = LOWER(?)",
            (username,),
        ).fetchone()
    return get_db().execute(
        "SELECT * FROM students WHERE username = ?", (username,)
    ).fetchone()


def update_student_profile(student_id, name, age):
    db = get_db()
    db.execute(
        "UPDATE students SET name = ?, age = ? WHERE id = ?",
        (name, age, student_id),
    )
    db.commit()


def add_xp(student_id, amount):
    db = get_db()
    db.execute(
        "UPDATE students SET xp = xp + ? WHERE id = ?",
        (amount, student_id),
    )
    db.commit()


# Progress

def get_progress(student_id):
    rows = get_db().execute(
        "SELECT level_id, status, completed_at FROM progress WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    return {row["level_id"]: row for row in rows}


def ensure_progress(student_id, level_id):
    db = get_db()
    db.execute(
        """INSERT OR IGNORE INTO progress
        (student_id, level_id, status) VALUES (?, ?, 'in_progress')""",
        (student_id, level_id),
    )
    db.commit()


def mark_level_completed(student_id, level_id):
    ensure_progress(student_id, level_id)
    db = get_db()
    cur = db.execute(
        """UPDATE progress SET status = 'completed', completed_at = ?
        WHERE student_id = ? AND level_id = ? AND status != 'completed'""",
        (utc_now(), student_id, level_id),
    )
    db.commit()
    return cur.rowcount == 1


def get_answered_ids(student_id):
    rows = get_db().execute(
        "SELECT question_id FROM level_answers WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    return {row["question_id"] for row in rows}


def record_answer(student_id, level_id, question_id):
    db = get_db()
    db.execute(
        """INSERT OR IGNORE INTO level_answers
        (student_id, level_id, question_id, answered_at)
        VALUES (?, ?, ?, ?)""",
        (student_id, level_id, question_id, utc_now()),
    )
    db.commit()


# Challenges

def get_done_challenges(student_id, kind):
    rows = get_db().execute(
        """SELECT challenge_id FROM special_challenges
        WHERE student_id = ? AND kind = ?""",
        (student_id, kind),
    ).fetchall()
    return {row["challenge_id"] for row in rows}


def count_done_challenges(student_id):
    row = get_db().execute(
        """SELECT COUNT(*) AS total FROM special_challenges
        WHERE student_id = ?""",
        (student_id,),
    ).fetchone()
    return row["total"]


def record_challenge(student_id, kind, challenge_id):
    db = get_db()
    cur = db.execute(
        """INSERT OR IGNORE INTO special_challenges
        (student_id, kind, challenge_id, completed_at)
        VALUES (?, ?, ?, ?)""",
        (student_id, kind, challenge_id, utc_now()),
    )
    db.commit()
    return cur.rowcount == 1


# Rewards

def get_rewards(student_id):
    rows = get_db().execute(
        "SELECT badge_name, earned_at FROM rewards WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    return {row["badge_name"]: row["earned_at"] for row in rows}


def grant_badge(student_id, badge_name):
    db = get_db()
    cur = db.execute(
        """INSERT OR IGNORE INTO rewards
        (student_id, badge_name, earned_at) VALUES (?, ?, ?)""",
        (student_id, badge_name, utc_now()),
    )
    db.commit()
    return cur.rowcount == 1


# Quiz

def count_quiz_results(student_id):
    row = get_db().execute(
        "SELECT COUNT(*) AS total FROM quiz_results WHERE student_id = ?",
        (student_id,),
    ).fetchone()
    return row["total"]


def best_quiz_score(student_id):
    row = get_db().execute(
        """SELECT MAX(score) AS best, MAX(total_questions) AS total
        FROM quiz_results WHERE student_id = ?""",
        (student_id,),
    ).fetchone()
    return (row["best"], row["total"]) if row["best"] is not None else (None, None)


def save_quiz_result(student_id, score, total):
    db = get_db()
    db.execute(
        """INSERT INTO quiz_results
        (student_id, score, total_questions, completed_at)
        VALUES (?, ?, ?, ?)""",
        (student_id, score, total, utc_now()),
    )
    db.commit()





# Virtual Pet

def get_pet_state(student_id):
    db = get_db()
    db.execute(
        """INSERT INTO pet_state (student_id, updated_at)
        VALUES (?, ?)
        ON CONFLICT (student_id) DO NOTHING""",
        (student_id, utc_now()),
    )
    db.commit()
    return db.execute(
        "SELECT * FROM pet_state WHERE student_id = ?",
        (student_id,),
    ).fetchone()


def update_pet_name(student_id, pet_name):
    db = get_db()
    db.execute(
        """UPDATE pet_state
        SET pet_name = ?, updated_at = ?
        WHERE student_id = ?""",
        (pet_name, utc_now(), student_id),
    )
    db.commit()



def add_pet_energy(student_id, amount=5):
    """Increase pet energy without allowing it to exceed 100."""
    get_pet_state(student_id)
    db = get_db()
    db.execute(
        """UPDATE pet_state
        SET energy = CASE
            WHEN energy + ? > 100 THEN 100
            ELSE energy + ?
        END,
        updated_at = ?
        WHERE student_id = ?""",
        (amount, amount, utc_now(), student_id),
    )
    db.commit()


def is_integrity_error(error):
    if isinstance(error, sqlite3.IntegrityError):
        return True
    if is_postgres():
        import psycopg
        return isinstance(error, psycopg.IntegrityError)
    return False


# Parent/guardian email verification and password-reset helpers

def get_student_by_guardian_email(email):
    return get_db().execute(
        "SELECT * FROM students WHERE LOWER(guardian_email) = LOWER(?)",
        (email.strip(),),
    ).fetchone()


def create_email_otp(student_id, purpose, otp_hash, expires_at):
    db = get_db()
    db.execute(
        "DELETE FROM email_otps WHERE student_id = ? AND purpose = ?",
        (student_id, purpose),
    )
    db.execute(
        """INSERT INTO email_otps
        (student_id, purpose, otp_hash, expires_at, attempts, created_at)
        VALUES (?, ?, ?, ?, 0, ?)""",
        (student_id, purpose, otp_hash, expires_at, utc_now()),
    )
    db.commit()


def get_email_otp(student_id, purpose):
    return get_db().execute(
        """SELECT * FROM email_otps
        WHERE student_id = ? AND purpose = ?
        ORDER BY id DESC LIMIT 1""",
        (student_id, purpose),
    ).fetchone()


def increment_email_otp_attempts(otp_id):
    db = get_db()
    db.execute(
        "UPDATE email_otps SET attempts = attempts + 1 WHERE id = ?",
        (otp_id,),
    )
    db.commit()


def delete_email_otp(student_id, purpose):
    db = get_db()
    db.execute(
        "DELETE FROM email_otps WHERE student_id = ? AND purpose = ?",
        (student_id, purpose),
    )
    db.commit()


def verify_guardian_email(student_id):
    db = get_db()
    db.execute(
        "UPDATE students SET email_verified = 1 WHERE id = ?",
        (student_id,),
    )
    db.commit()


def update_student_password(student_id, password_hash):
    db = get_db()
    db.execute(
        "UPDATE students SET password_hash = ? WHERE id = ?",
        (password_hash, student_id),
    )
    db.commit()
