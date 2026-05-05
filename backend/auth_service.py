import base64
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from .database import execute, fetch_one, transaction

MAX_LOGIN_ATTEMPTS = 5
LOCKED_TIME = timedelta(minutes=10)
SESSION_DURATION = timedelta(hours=1)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_session_secret() -> str:
    return os.getenv("SESSION_SECRET", "local-dev-session-secret")


def _build_session_token() -> str:
    raw_token = secrets.token_urlsafe(32)
    signature = hmac.new(
        _get_session_secret().encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).decode("utf-8").rstrip("=")
    return f"{raw_token}.{encoded_signature}"


def _coerce_datetime(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value)).astimezone(timezone.utc)


"""Records a failed login attempt for a user."""
def record_login_attempts(conn, user_id: int):
    execute(
        conn,
        """
        UPDATE Auth
        SET failed_attempts = failed_attempts + 1,
            last_attempt = :last_attempt
        WHERE user_id = :user_id
        """,
        {
            "last_attempt": utcnow(),
            "user_id": user_id,
        },
    )


"""Clears the failed login counter for a user."""
def reset_login_attempts(conn, user_id: int):
    execute(
        conn,
        """
        UPDATE Auth
        SET failed_attempts = 0,
            last_attempt = NULL
        WHERE user_id = :user_id
        """,
        {
            "user_id": user_id,
        },
    )


"""Checks whether a user is still inside the lockout window."""
def check_account_locked(conn, user_id: int) -> bool:
    result = fetch_one(
        conn,
        """
        SELECT failed_attempts, last_attempt
        FROM Auth
        WHERE user_id = :user_id
        """,
        {
            "user_id": user_id,
        },
    )

    if result is None:
        return False

    attempts = int(result["failed_attempts"] or 0)
    last_attempt = _coerce_datetime(result["last_attempt"])

    if attempts >= MAX_LOGIN_ATTEMPTS and last_attempt:
        return utcnow() - last_attempt < LOCKED_TIME

    return False


"""Deletes the session token for the current session."""
def delete_session(session_token: str):
    if not session_token:
        return

    with transaction() as conn:
        execute(
            conn,
            """
            UPDATE Auth
            SET session_token = NULL,
                session_expiry = NULL
            WHERE session_token = :session_token
            """,
            {
                "session_token": session_token,
            },
        )


"""Removes expired sessions from the database."""
def cleanup_expired_sessions():
    with transaction() as conn:
        result = execute(
            conn,
            """
            UPDATE Auth
            SET session_token = NULL,
                session_expiry = NULL
            WHERE session_expiry IS NOT NULL
              AND session_expiry < :now
            """,
            {
                "now": utcnow(),
            },
        )
        return result.rowcount


"""Returns the user id for a valid session token."""
def get_user_from_session(session_token: str, conn=None):
    if not session_token:
        return None

    def _load_user_id(active_conn):
        return fetch_one(
            active_conn,
            """
            SELECT user_id
            FROM Auth
            WHERE session_token = :session_token
              AND session_expiry > :now
            """,
            {
                "session_token": session_token,
                "now": utcnow(),
            },
        )

    if conn is not None:
        result = _load_user_id(conn)
    else:
        with transaction() as local_conn:
            result = _load_user_id(local_conn)

    return int(result["user_id"]) if result else None


"""Creates a new session token for a user."""
def create_session(user_id: int) -> str:
    session_token = _build_session_token()
    session_expiry = utcnow() + SESSION_DURATION

    with transaction() as conn:
        execute(
            conn,
            """
            UPDATE Auth
            SET session_token = NULL,
                session_expiry = NULL
            WHERE user_id = :user_id
            """,
            {
                "user_id": user_id,
            },
        )
        execute(
            conn,
            """
            UPDATE Auth
            SET session_token = :session_token,
                session_expiry = :session_expiry
            WHERE user_id = :user_id
            """,
            {
                "session_token": session_token,
                "session_expiry": session_expiry,
                "user_id": user_id,
            },
        )

    return session_token
