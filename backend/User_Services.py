import sqlite3

from database import get_conn
from Auth_Services import check_account_locked, record_login_attempts, reset_login_attempts
from authenticator import password_hash

# this is what you want to call to get info/make changes to backend from frontend
# Also not hashes have been added at this point 3/11

def create_user(username,password,email):
    conn = get_conn()
    cursor = conn.cursor()

    # this is temp code that will be chnaged later when hash is added
    hashed_password, salt = password_hash(password)

    try:
        cursor.execute(
            "INSERT INTO users(username,password_hash,email, salt) VALUES(?,?,?,?)",
            (username,hashed_password,email, salt) #replace/change later
        )
        user_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO User_stats(user_id) VALUES(?)",
            (user_id,)
        )

        cursor.execute(
            "INSERT INTO user_coins(user_id, coin_id, quantity) VALUES(?,?,?)",
            (user_id,1,1)
        )
        """
        cursor.execute(
            "INSERT INTO Auth (user_id, salt) VALUES(?,?)",
            (user_id,"salt placeholder")#replace/change later
        )"""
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
        "SELECT * FROM users WHERE username = ?",
        (username,)
    )
    user = cursor.fetchone()

    #username wrong
    if not user:
        conn.close()
        return {"error": "Wrong username or password"}

    user_id = user["user_id"]

    # locked status
    if check_account_locked(conn, user_id):
        conn.close()
        return {"error":"Account locked try again later"}
    user_salt = user["salt"]
    hashed_password = password_hash(password, user_salt)
    # password
    if user["password_hash"] != hashed_password:
        record_login_attempts(conn, user_id)
        conn.close()
        return {"error": "Wrong username or password"}

    reset_login_attempts(conn, user_id)
    
    conn.close()
    return dict(user) if user else None # chnage to sucess message after testing

# gets user stats with username
def get_user_stats(username):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT User_stats.flips, User_stats.coins, User_stats.score FROM user_stats JOIN Users ON User_stats.user_id = Users.user_id WHERE username = ?",
        (username,)
    )
    stats = cursor.fetchone()
    conn.close()
    return dict(stats) if stats else None


