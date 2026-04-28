import sqlite3

from database import get_conn
from Auth_Services import (
    check_account_locked,
    record_login_attempts,
    reset_login_attempts,
    add_session_columns,
)
from hash import password_hash, blake_hash, validate, clean_input

# this is what you want to call to get info/make changes to backend from frontend
# Also not hashes have been added at this point 3/11


def normalize_security_answer(answer: str) -> str:
    return clean_input(answer).strip().lower()


def create_user(username, password, email, security_questions):
    conn = get_conn()
    cursor = conn.cursor()
    hashed_password, salt = password_hash(password)
    cleaned_username = clean_input(username)
    if len(security_questions) != 5:
        raise ValueError("Need 5 security questions")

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
            answer_hash = blake_hash(normalized_answer)

            cursor.execute(
                """
                INSERT INTO SecurityQuestions(user_id, question_text, answer_hash)
                VALUES (?, ?, ?)
                """,
                (user_id, question_text, answer_hash),
            )

        conn.commit()
        add_session_columns()
        return user_id

    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


# gets user info
def get_user(username):
    conn = get_conn()
    cursor = conn.cursor()
    cleaned_username = clean_input(username)
    cursor.execute("SELECT * FROM users WHERE username = ?", (cleaned_username,))
    user = cursor.fetchone()
    conn.close()

    return dict(user) if user else None


# password hash insert here later
# I have it returning user info rn to confirm login but will probably chnage later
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

    # Return the user as a dictionary without the error key
    user_dict = dict(user)
    conn.close()
    return user_dict


# gets user stats with username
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
