from sqlalchemy.exc import IntegrityError

from .auth_service import check_account_locked, record_login_attempts, reset_login_attempts
from .database import execute, fetch_one, transaction
from .hash import clean_input, password_hash, verify_password


"""Normalizes a security answer before it is stored or compared."""
def normalize_security_answer(answer: str) -> str:
    return clean_input(answer).strip().lower()


"""Creates a user account with stats, auth data, and security questions."""
def create_user(username, password, email, security_questions):
    cleaned_username = clean_input(username).strip()
    cleaned_email = clean_input(email).strip().lower()
    hashed_password, _ = password_hash(password)
    if len(security_questions) != 3:
        raise ValueError("Need 3 security questions")

    try:
        with transaction() as conn:
            user_row = fetch_one(
                conn,
                """
                INSERT INTO Users (username, password_hash, email, salt)
                VALUES (:username, :password_hash, :email, :salt)
                RETURNING user_id
                """,
                {
                    "username": cleaned_username,
                    "password_hash": hashed_password,
                    "email": cleaned_email,
                    "salt": "",
                },
            )
            if user_row is None:
                raise ValueError("Failed to create user")

            user_id = int(user_row["user_id"])

            execute(
                conn,
                """
                INSERT INTO User_stats (user_id) VALUES (:user_id)
                """,
                {
                    "user_id": user_id,
                },
            )
            execute(
                conn,
                """
                INSERT INTO Auth (user_id) VALUES (:user_id)
                """,
                {
                    "user_id": user_id,
                },
            )

            for item in security_questions:
                question_text = clean_input(item["question_text"]).strip()
                normalized_answer = normalize_security_answer(item["answer"])
                answer_hash, _ = password_hash(normalized_answer)
                execute(
                    conn,
                    """
                    INSERT INTO SecurityQuestions (
                        user_id,
                        question_text,
                        answer_hash,
                        answer_salt
                    )
                    VALUES (:user_id, :question_text, :answer_hash, :answer_salt)
                    """,
                    {
                        "user_id": user_id,
                        "question_text": question_text,
                        "answer_hash": answer_hash,
                        "answer_salt": "",
                    },
                )

            return user_id
    except IntegrityError:
        raise


"""Returns a user record by username."""
def get_user(username):
    cleaned_username = clean_input(username).strip()
    with transaction() as conn:
        user = fetch_one(
            conn,
            """
            SELECT *
            FROM Users
            WHERE username = :username
            """,
            {
                "username": cleaned_username,
            },
        )
    return dict(user) if user else None


"""Verifies login credentials and returns the user on success."""
def login_user(username, password):
    cleaned_username = clean_input(username).strip()
    with transaction() as conn:
        user = fetch_one(
            conn,
            """
            SELECT *
            FROM Users
            WHERE username = :username
            """,
            {
                "username": cleaned_username,
            },
        )

        if not user:
            return {"error": "Invalid username or password"}

        user_id = int(user["user_id"])
        if check_account_locked(conn, user_id):
            return {"error": "Account locked. Please try again later"}

        if not verify_password(password, str(user["password_hash"])):
            record_login_attempts(conn, user_id)
            return {"error": "Invalid username or password"}

        reset_login_attempts(conn, user_id)
        return dict(user)


"""Returns the stored stats for a user."""
def get_user_stats(username):
    cleaned_username = clean_input(username).strip()
    with transaction() as conn:
        stats = fetch_one(
            conn,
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
            WHERE Users.username = :username
            """,
            {
                "username": cleaned_username,
            },
        )
    return dict(stats) if stats else None
