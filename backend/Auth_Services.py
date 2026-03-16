import sqlite3

from database import get_conn
from datetime import datetime, timedelta

MAX_LOGIN_ATTEMPTS = 5
LOCKED_TIME = timedelta(minutes=10)
#SESSION_DURATION = timedelta(hours = 1)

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


#session management

#patch because I dont want to delete database
def add_session_columns():
    conn = get_conn()
    cursor = conn.cursor()
    
    # Check if columns exist and add them if they don't
    cursor.execute("PRAGMA table_info(Auth)")
    columns = [column[1] for column in cursor.fetchall()]
    
    if 'session_token' not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN session_token TEXT")
    
    if 'session_expiry' not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN session_expiry DATETIME")
    
    conn.commit()
    conn.close()

def validate_session(session_token: str):
    
    if not session_token:
        return None
    
    conn = get_conn()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT Users.user_id, Users.username, Users.email, Auth.session_expiry
        FROM Users
        JOIN Auth ON Users.user_id = Auth.user_id
        WHERE Auth.session_token = ? AND Auth.session_expiry > ?
    ''', (session_token, datetime.now()))
    
    session = cursor.fetchone()
    conn.close()
    
    return dict(session) if session else None

def delete_session(session_token: str):
    
    if not session_token:
        return
    
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE Auth 
        SET session_token = NULL, session_expiry = NULL 
        WHERE session_token = ?
    ''', (session_token,))
    conn.commit()
    conn.close()

def cleanup_expired_sessions():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE Auth 
        SET session_token = NULL, session_expiry = NULL 
        WHERE session_expiry < ?
    ''', (datetime.now(),))
    conn.commit()
    rows_affected = cursor.rowcount
    conn.close()
    return rows_affected

def get_user_from_session(session_token: str):
    """Quick way to get user_id from session"""
    if not session_token:
        return None
    
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT user_id FROM Auth 
        WHERE session_token = ? AND session_expiry > ?
    ''', (session_token, datetime.now()))
    
    result = cursor.fetchone()
    conn.close()
    
    return result['user_id'] if result else None

import secrets
from datetime import datetime, timedelta


SESSION_DURATION = timedelta(hours=1)

def create_session(user_id):
    """Create a new session for a user"""
    conn = get_conn()
    cursor = conn.cursor()
    
    # Generate a secure random token
    session_token = secrets.token_urlsafe(32)
    session_expiry = datetime.now() + SESSION_DURATION
    
    # First, clear any existing session for this user
    cursor.execute('''
        UPDATE Auth 
        SET session_token = NULL, session_expiry = NULL 
        WHERE user_id = ?
    ''', (user_id,))
    
    # Create new session
    cursor.execute('''
        UPDATE Auth 
        SET session_token = ?, session_expiry = ? 
        WHERE user_id = ?
    ''', (session_token, session_expiry, user_id))
    
    conn.commit()
    conn.close()
    
    return session_token