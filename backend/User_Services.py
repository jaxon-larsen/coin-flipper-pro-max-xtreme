import sqlite3

from database import get_conn
from Auth_Services import (
    check_account_locked,
    record_login_attempts,
    reset_login_attempts,
)
from hash import password_hash, clean_input


"""Normalizes a security answer before it is stored or compared."""
def normalize_security_answer(answer: str) -> str:
    return clean_input(answer).strip().lower()


"""Creates a user account with stats, auth data, and security questions."""
def create_user(username, password, email, security_questions):
    conn = get_conn()
    cursor = conn.cursor()
    hashed_password, salt = password_hash(password)
    cleaned_username = clean_input(username)
    if len(security_questions) != 3:
        raise ValueError("Need 3 security questions")

    try:
        cursor.execute(
            "INSERT INTO Users(username,password_hash,email,salt) VALUES(?,?,?,?)",
            (cleaned_username, hashed_password, email, salt),  # replace/change later
        )
        user_id = cursor.lastrowid

        cursor.execute("INSERT INTO User_stats(user_id) VALUES(?)", (user_id,))
        cursor.execute("INSERT INTO Auth (user_id) VALUES(?)", (user_id,))

        for item in security_questions:
            question_text = item["question_text"].strip()
            normalized_answer = normalize_security_answer(item["answer"])
            answer_hash, answer_salt = password_hash(normalized_answer)

            cursor.execute(
                """
                INSERT INTO SecurityQuestions(user_id, question_text, answer_hash, answer_salt)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, question_text, answer_hash, answer_salt),
            )

        conn.commit()
        return user_id

    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

"""Returns a user record by username."""
def get_user(username):
    conn = get_conn()
    cursor = conn.cursor()
    cleaned_username = clean_input(username)
    cursor.execute("SELECT * FROM users WHERE username = ?", (cleaned_username,))
    user = cursor.fetchone()
    conn.close()

    return dict(user) if user else None

"""Verifies login credentials and returns the user on success."""
def login_user(username, password):
    conn = get_conn()
    cursor = conn.cursor()
    cleaned_username = clean_input(username)
    cursor.execute("SELECT * FROM users WHERE username = ?", (cleaned_username,))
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

    if user["password_hash"] != hashed_password:
        record_login_attempts(conn, user_id)
        conn.close()
        return {"error": "Invalid username or password"}

    reset_login_attempts(conn, user_id)

    user_dict = dict(user)
    conn.close()
    return user_dict


"""Returns the stored stats for a user."""
def get_user_stats(username):
    conn = get_conn()
    cursor = conn.cursor()
    cleaned_username = clean_input(username)
    cursor.execute(
        """
        SELECT
            User_stats.flips,
            User_stats.heads_currency,
            User_stats.tails_currency,
            User_stats.heads_total,
            User_stats.tails_total,
            User_stats.owned_coins
        FROM User_stats
        JOIN Users ON User_stats.user_id = Users.user_id
        WHERE username = ?
        """,
        (cleaned_username,),
    )
    stats = cursor.fetchone()
    conn.close()
    return dict(stats) if stats else None
