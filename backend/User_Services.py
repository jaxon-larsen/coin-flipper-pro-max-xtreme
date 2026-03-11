import sqlite3

from backend.database import get_conn

# this is what you want to call to get info/make changes to backend from frontend
# Also not hashes have been added at this point 3/11

def create_user(username,password,email):
    conn = get_conn()
    cursor = conn.cursor()

    # this is temp code that will be chnaged later when hash is added
    try:
        cursor.execute(
            "INSERT INTO users(username,password,email) VALUES(?,?,?)",
            (username,password,email) #replace/change later
        )
        user_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO User_stats(user_id) VALUES(?)",
            (user_id,)
        )

        cursor.execute(
            "INSERT INTO coins(user_id) VALUES(?)",
            (user_id,)
        )
        cursor.execute(
            "INSERT INTO Auth (user_id, salt) VALUES(?,?)",
            (user_id,"salt placeholder")#replace/change later
        )
        conn.commit()
        return user_id
    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

#gets user info
def get_user(username):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,)
    )
    user = cursor.fetchone()
    conn.close()

    return dict(user) if user else None

# password hash insert here later
# I have it returning user info rn to confirm login but will probably chnage later
def login_user(username,password):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (username,password)
    )
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None

# gets user stats with username
def get_user_stats(username):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT User_stats.flips, User_stats_coins, User_stats.score FROM users_stats JOIN Users ON User_stats.user_id = Users.user_id WHERE username = ?",
        (username,)
    )
    stats = cursor.fetchall()
    conn.close()
    return dict(stats) if stats else None


