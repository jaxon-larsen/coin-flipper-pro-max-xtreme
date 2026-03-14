import sqlite3

from database import get_conn
from datetime import datetime, timedelta

MAX_LOGIN_ATTEMPTS = 5
LOCKED_TIME = timedelta(minutes=10)

# record login attempts
def record_login_attempts(conn, user_id):
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE Auth SET failed_attempts = failed_attempts+1, last_attempt = ? WHERE user_id = ?",
        (datetime.now(), user_id)
    )
    conn.commit()
# reset_login_attempts
def reset_login_attempts(conn, user_id):
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE Auth SET failed_attempts = 0 WHERE user_id = ?",
        (user_id,)
    )
    conn.commit()

    

# lock account
def check_account_locked(conn, user_id):
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT failed_attempts, last_attempt FROM Auth WHERE user_id = ?",
        (user_id,)
    )
    result = cursor.fetchone()

    if result is None:
        return False
    
    attempts, last_attempt = result

    if attempts >= MAX_LOGIN_ATTEMPTS:
        last_attempt = datetime.fromisoformat(last_attempt)
        if datetime.now() - last_attempt < LOCKED_TIME:
            return True
        
    return False

# generate 2fa
# verify 2fa