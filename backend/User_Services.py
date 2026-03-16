import sqlite3

from database import get_conn
from Auth_Services import check_account_locked, record_login_attempts, reset_login_attempts, add_session_columns
from hash import password_hash, blake_hash
# this is what you want to call to get info/make changes to backend from frontend
# Also not hashes have been added at this point 3/11

def create_user(username,password,email):
    conn = get_conn()
    cursor = conn.cursor()
    hashed_password, salt = password_hash(password)
    hashed_username = blake_hash(username)
    # this is temp code that will be chnaged later when hash is added
    try:
        cursor.execute(
            "INSERT INTO users(username,password_hash,email,salt) VALUES(?,?,?)",
            (hashed_username,hashed_password,email,salt) #replace/change later
        )
        user_id = cursor.lastrowid

        cursor.execute(
            "INSERT INTO User_stats(user_id) VALUES(?)",
            (user_id,)
        )
        cursor.execute(
            "INSERT INTO Auth (user_id) VALUES(?)",
            (user_id,)
        )
        
        conn.commit()

        add_session_columns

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
    hashed_username = blake_hash(username)
    cursor.execute(
        "SELECT * FROM users WHERE username = ?",
        (hashed_username,)
    )
    user = cursor.fetchone()
    conn.close()

    return dict(user) if user else None

# password hash insert here later
# I have it returning user info rn to confirm login but will probably chnage later
def login_user(username, password):
    conn = get_conn()
    cursor = conn.cursor()
    hashed_username = blake_hash(username)
    cursor.execute(
        "SELECT * FROM users WHERE username = ?",
        (hashed_username,)
    )
    user = cursor.fetchone()

    if not user:
        conn.close()
        return {"error": "Invalid username or password"}

    user_id = user["user_id"]
    user_salt = user["salt"]
    hashed_password = password_hash(password, user_salt)
    if check_account_locked(conn, user_id):
        conn.close()
        return {"error": "Account locked. Please try again later"}

    if user["password_hash"].strip() != hashed_password.strip():
        record_login_attempts(conn, user_id)
        conn.close()
        return {"error": "Invalid username or password"}

    reset_login_attempts(conn, user_id)
    
    # Return the user as a dictionary without the error key
    user_dict = dict(user)
    conn.close()
    return user_dict

# gets user stats with username
def get_user_stats(username):
    conn = get_conn()
    cursor = conn.cursor()
    hashed_username = blake_hash(username)
    cursor.execute(
        "SELECT User_stats.flips, User_stats.coins FROM user_stats JOIN Users ON User_stats.user_id = Users.user_id WHERE username = ?",
        (hashed_username,)
    )
    stats = cursor.fetchone()
    conn.close()
    return dict(stats) if stats else None


