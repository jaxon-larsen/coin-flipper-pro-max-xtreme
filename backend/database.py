import sqlite3
from pathlib import Path

# Always store the SQLite file next to this module (backend/coin_flip_db.db)
DB_name = str(Path(__file__).resolve().parent / "coin_flip_db.db")


# import and call this if you want to connect to the database
def get_conn():
    conn = sqlite3.connect(DB_name)
    conn.execute("PRAGMA foreign_keys = ON")  # makes sure foreign keys work
    conn.row_factory = (
        sqlite3.Row
    )  # when getting values with fetchall instead on users[1] you can do users['user_id']
    return conn


def create_database():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """CREATE TABLE IF NOT EXISTS Users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP

    );"""
    )

    cur.execute(
        """CREATE TABLE IF NOT EXISTS Auth(
        auth_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        failed_attempts INTEGER DEFAULT 0,
        last_attempt DATETIME,
        twofa_code TEXT,
        twofa_exp DateTime,
        FOREIGN KEY (user_id) REFERENCES Users(user_id)
    );"""
    )

    cur.execute(
        """CREATE TABLE IF NOT EXISTS User_stats(
        user_id INTEGER PRIMARY KEY,
        flips INTEGER DEFAULT 0,
        coins INTEGER DEFAULT 0,
        tails_currency INTEGER DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES Users(user_id)
    );"""
    )

    # Backfill new progression fields for existing databases.
    cur.execute("PRAGMA table_info(User_stats)")
    user_stats_columns = {column[1] for column in cur.fetchall()}

    if "heads_boost" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN heads_boost INTEGER NOT NULL DEFAULT 0"
        )

    if "owned_coins" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN owned_coins INTEGER NOT NULL DEFAULT 1"
        )

    if "heads_total" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN heads_total INTEGER NOT NULL DEFAULT 0"
        )

    if "tails_total" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN tails_total INTEGER NOT NULL DEFAULT 0"
        )

    if "selected_heads_chance" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN selected_heads_chance INTEGER NOT NULL DEFAULT 50"
        )

    if "slider_wiggle_purchases" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN slider_wiggle_purchases INTEGER NOT NULL DEFAULT 0"
        )

    if "flip_multiplier_purchases" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN flip_multiplier_purchases INTEGER NOT NULL DEFAULT 0"
        )

    if "extra_coin_purchases" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN extra_coin_purchases INTEGER NOT NULL DEFAULT 0"
        )

    if "tails_currency" not in user_stats_columns:
        cur.execute(
            "ALTER TABLE User_stats ADD COLUMN tails_currency INTEGER NOT NULL DEFAULT 0"
        )

    conn.commit()
    conn.close()


# ONLY FOR TESTING COMMENT OUT AFTER YOU ARE DONE
def clear_database():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM Auth")
    cur.execute("DELETE FROM user_coins")
    cur.execute("DELETE FROM User_stats")
    cur.execute("DELETE FROM Users")
    cur.execute("DELETE FROM coins")
    conn.commit()
    conn.close()
