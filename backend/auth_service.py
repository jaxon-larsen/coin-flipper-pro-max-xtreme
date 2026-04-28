import secrets

from database import get_conn
from datetime import datetime, timedelta


MAX_LOGIN_ATTEMPTS = 5
LOCKED_TIME = timedelta(minutes=10)


"""Records a failed login attempt for a user."""
def record_login_attempts(conn, user_id):
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE Auth SET failed_attempts = failed_attempts+1, last_attempt = ? WHERE user_id = ?",
        (datetime.now(), user_id)
    )
    conn.commit()


"""Clears the failed login counter for a user."""
def reset_login_attempts(conn, user_id):
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE Auth SET failed_attempts = 0 WHERE user_id = ?",
        (user_id,)
    )
    conn.commit()


"""Checks whether a user is still inside the lockout window."""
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


"""Adds session columns for older databases that do not have them yet."""
def add_session_columns():
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("PRAGMA table_info(Auth)")
    columns = [column[1] for column in cursor.fetchall()]
    
    if 'session_token' not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN session_token TEXT")
    
    if 'session_expiry' not in columns:
        cursor.execute("ALTER TABLE Auth ADD COLUMN session_expiry DATETIME")
    
    conn.commit()
    conn.close()

"""Deletes the session token for the current session."""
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

"""Removes expired sessions from the database."""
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

"""Returns the user id for a valid session token."""
def get_user_from_session(session_token: str):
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

RESET_TOKEN_DURATION = timedelta(minutes=15)
SESSION_DURATION = timedelta(hours=1)

"""Creates a new session token for a user."""
def create_session(user_id):
    conn = get_conn()
    cursor = conn.cursor()

    session_token = secrets.token_urlsafe(32)
    session_expiry = datetime.now() + SESSION_DURATION

    cursor.execute('''
        UPDATE Auth 
        SET session_token = NULL, session_expiry = NULL 
        WHERE user_id = ?
    ''', (user_id,))

    cursor.execute('''
        UPDATE Auth 
        SET session_token = ?, session_expiry = ? 
        WHERE user_id = ?
    ''', (session_token, session_expiry, user_id))
    
    conn.commit()
    conn.close()
    
    return session_token

"""Creates a short-lived password reset token and selects a security question."""
def create_password_reset_token(user_id: int):
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT security_question_id
        FROM SecurityQuestions
        WHERE user_id = ?
        ORDER BY RANDOM()
        LIMIT 1
    """, (user_id,))
    question_row = cursor.fetchone()

    if not question_row:
        conn.close()
        raise ValueError("No security questions found for user")

    reset_token = secrets.token_urlsafe(32)
    reset_expiry = (datetime.now() + RESET_TOKEN_DURATION).isoformat()

    cursor.execute("""
        UPDATE Auth
        SET reset_token = ?, reset_expiry = ?, reset_question_id = ?
        WHERE user_id = ?
    """, (
        reset_token,
        reset_expiry,
        question_row["security_question_id"],
        user_id,
    ))

    conn.commit()
    conn.close()

    return reset_token

"""Looks up the active reset question for a reset token."""
def get_reset_question_by_token(token: str):
    if not token:
        return None

    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            Auth.user_id,
            Auth.reset_expiry,
            Auth.reset_question_id,
            SecurityQuestions.question_text
        FROM Auth
        JOIN SecurityQuestions
            ON SecurityQuestions.security_question_id = Auth.reset_question_id
        WHERE Auth.reset_token = ?
    """, (token,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    if not row["reset_expiry"] or datetime.now() > datetime.fromisoformat(row["reset_expiry"]):
        return {"error": "Token expired"}

    return dict(row)

"""Clears the active password reset state for a user."""
def clear_password_reset_token(user_id: int):
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE Auth
        SET reset_token = NULL,
            reset_expiry = NULL,
            reset_question_id = NULL
        WHERE user_id = ?
    """, (user_id,))

    conn.commit()
    conn.close()

"""Finds a user by email address."""
def get_user_by_email(email: str):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT user_id, username, email
        FROM Users
        WHERE email = ?
    """, (email,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None
