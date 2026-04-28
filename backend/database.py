import sqlite3
from pathlib import Path

DB_name = str(Path(__file__).resolve().parent / "coin_flip_db.db")


"""Opens a SQLite connection with row access enabled."""
def get_conn():
    conn = sqlite3.connect(DB_name)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


"""Creates the core database tables if they do not exist."""
def create_database():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS Users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS Auth(
            auth_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            failed_attempts INTEGER DEFAULT 0,
            last_attempt DATETIME,
            session_token TEXT,
            session_expiry DATETIME,
            FOREIGN KEY (user_id) REFERENCES Users(user_id)
        )
    """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS User_stats(
            user_id INTEGER PRIMARY KEY,
            flips INTEGER DEFAULT 0,
            heads_currency INTEGER DEFAULT 0,
            tails_currency INTEGER DEFAULT 0,
            heads_boost INTEGER DEFAULT 0,
            owned_coins INTEGER DEFAULT 1,
            heads_total INTEGER DEFAULT 0,
            tails_total INTEGER DEFAULT 0,
            selected_heads_chance REAL DEFAULT 50,
            base_heads_chance REAL DEFAULT 50,
            effective_heads_chance REAL DEFAULT 50,
            slider_wiggle_purchases INTEGER DEFAULT 0,
            flip_multiplier_purchases INTEGER DEFAULT 0,
            extra_coin_purchases INTEGER DEFAULT 0,
            animation_speed_purchases INTEGER DEFAULT 0,
            streak_bonus_purchases INTEGER DEFAULT 0,
            heads_streak_current INTEGER DEFAULT 0,
            tails_streak_current INTEGER DEFAULT 0,
            heads_streak_best INTEGER DEFAULT 0,
            tails_streak_best INTEGER DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES Users(user_id)
        )
    """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS Flip_history(
            flip_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            flip_time DATETIME DEFAULT CURRENT_TIMESTAMP,
            flips_requested INTEGER,
            FOREIGN KEY(user_id) REFERENCES Users(user_id)
        )
    """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS SecurityQuestions(
            security_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            question_text TEXT NOT NULL,
            answer_hash TEXT NOT NULL,
            answer_salt TEXT,
            FOREIGN KEY(user_id) REFERENCES Users(user_id)
        )
    """
    )

    conn.commit()
    conn.close()


"""Adds any missing user-stats columns for older databases."""
def add_user_stats_columns():
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(User_stats)")
    columns = {column[1] for column in cursor.fetchall()}

    additions = {
        "heads_currency": "INTEGER DEFAULT 0",
        "tails_currency": "INTEGER DEFAULT 0",
        "heads_boost": "INTEGER DEFAULT 0",
        "owned_coins": "INTEGER DEFAULT 1",
        "heads_total": "INTEGER DEFAULT 0",
        "tails_total": "INTEGER DEFAULT 0",
        "selected_heads_chance": "REAL DEFAULT 50",
        "base_heads_chance": "REAL DEFAULT 50",
        "effective_heads_chance": "REAL DEFAULT 50",
        "slider_wiggle_purchases": "INTEGER DEFAULT 0",
        "flip_multiplier_purchases": "INTEGER DEFAULT 0",
        "extra_coin_purchases": "INTEGER DEFAULT 0",
        "animation_speed_purchases": "INTEGER DEFAULT 0",
        "streak_bonus_purchases": "INTEGER DEFAULT 0",
        "heads_streak_current": "INTEGER DEFAULT 0",
        "tails_streak_current": "INTEGER DEFAULT 0",
        "heads_streak_best": "INTEGER DEFAULT 0",
        "tails_streak_best": "INTEGER DEFAULT 0",
    }

    for name, definition in additions.items():
        if name not in columns:
            cursor.execute(f"ALTER TABLE User_stats ADD COLUMN {name} {definition}")

    conn.commit()
    conn.close()


"""Adds password reset columns for older auth tables."""
def add_password_reset_columns():
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(Auth)")
    columns = [column[1] for column in cursor.fetchall()]

    if "reset_token" not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN reset_token TEXT")

    if "reset_expiry" not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN reset_expiry DATETIME")

    if "reset_question_id" not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN reset_question_id INTEGER")

    conn.commit()
    conn.close()


"""Adds the answer-salt column for older security-question tables."""
def add_security_question_columns():
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(SecurityQuestions)")
    columns = [column[1] for column in cursor.fetchall()]

    if "answer_salt" not in columns:
        cursor.execute("ALTER TABLE SecurityQuestions ADD COLUMN answer_salt TEXT")

    conn.commit()
    conn.close()

"""Clears all application tables for test resets."""
def clear_database():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM Auth")
    cur.execute("DELETE FROM Flip_history")
    cur.execute("DELETE FROM SecurityQuestions")
    cur.execute("DELETE FROM User_stats")
    cur.execute("DELETE FROM Users")

    conn.commit()
    conn.close()
