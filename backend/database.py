import sqlite3

DB_name = 'coin_flip_db.db'

# import and call this if you want to connect to the database
def get_conn():
    conn = sqlite3.connect(DB_name)
    conn.execute("PRAGMA foreign_keys = ON")# makes sure foreign keys work
    conn.row_factory = sqlite3.Row # when getting values with fetchall instead on users[1] you can do users['user_id']
    return conn

def create_database():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute('''CREATE TABLE IF NOT EXISTS Users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP

    );''')

    cur.execute('''CREATE TABLE IF NOT EXISTS Auth(
        auth_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        failed_attempts INTEGER DEFAULT 0,
        last_attempt DATETIME,
        twofa_code TEXT,
        twofa_exp DateTime,
        FOREIGN KEY (user_id) REFERENCES Users(user_id)
    );''')

    cur.execute('''CREATE TABLE IF NOT EXISTS coins(
        coin_id INTEGER PRIMARY KEY AUTOINCREMENT,
        coin_name TEXT,
        probability INTEGER

    );''')

    cur.execute('''CREATE TABLE IF NOT EXISTS user_coins(
        user_id INTEGER,
        coin_id INTEGER,
        quantity TINYINT,
        FOREIGN KEY(user_id) REFERENCES Users(user_id),
        FOREIGN KEY(coin_id) REFERENCES coins(coin_id)
    );''')

    cur.execute('''CREATE TABLE IF NOT EXISTS User_stats(
        user_id INTEGER PRIMARY KEY,
        flips INTEGER DEFAULT 0,
        coins INTEGER DEFAULT 0,
        score INTEGER DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES Users(user_id)
    );''')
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
