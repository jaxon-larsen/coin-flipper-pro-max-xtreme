from contextlib import asynccontextmanager
from collections import defaultdict, deque
import os
from threading import Lock
import time
from typing import Optional
from datetime import datetime
from fastapi.responses import JSONResponse
from FactorAuth import authentication_email
from fastapi import FastAPI, Query, HTTPException, Cookie, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

from database import (
    create_database,
    get_conn,
    add_password_reset_columns,
    add_security_question_columns,
    add_user_stats_columns,
)
from User_Services import create_user, login_user
from hash import validate, password_hash, blake_hash, clean_input
from anticheatService import anti_cheat
from Auth_Services import (
    create_session,
    delete_session,
    cleanup_expired_sessions,
    add_session_columns,
    get_user_from_session,
    create_password_reset_token,
    get_reset_question_by_token,
)
from Game_Services import (
    apply_flip_results,
    apply_purchase,
    get_user_progression,
    set_selected_heads_chance,
    SHOP_ITEMS,
)

import random

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

AUTH_RATE_LIMIT_WINDOW_SECONDS = 60
AUTH_RATE_LIMIT_MAX_PER_IP = 10
AUTH_RATE_LIMIT_MAX_PER_USER = 5

_AUTH_RATE_LIMITS: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_AUTH_RATE_LIMIT_LOCK = Lock()


class LoginRequest(BaseModel):
    username: str
    password: str


class SecurityQuestionItem(BaseModel):
    question_text: str
    answer: str


class SignupRequests(BaseModel):
    username: str
    email: EmailStr
    password: str
    security_questions: list[SecurityQuestionItem]


class PurchaseRequest(BaseModel):
    item: str


class ProbabilityRequest(BaseModel):
    selected_heads_chance: int


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    answer: str
    new_password: str


class OTPRequest(BaseModel):
    user_id: int
    otp: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_database()
    add_session_columns()
    add_password_reset_columns()
    add_security_question_columns()
    add_user_stats_columns()
    cleanup_expired_sessions()
    yield


app = FastAPI(lifespan=lifespan)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


"""Reads a progression field as a float or raises an error."""
def require_progression_float(progression: dict, key: str) -> float:
    value = progression.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")
    return float(value)


"""Reads a progression field as an integer or raises an error."""
def require_progression_int(progression: dict, key: str) -> int:
    value = progression.get(key)
    if isinstance(value, bool):
        raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")


"""Adds the username to a progression payload."""
def attach_username_to_progression(progression: dict) -> dict:
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT username FROM Users WHERE user_id = ?",
        (progression["user_id"],),
    )
    user_row = cursor.fetchone()
    conn.close()

    if not user_row:
        raise HTTPException(status_code=404, detail="User not found")

    progression["username"] = user_row["username"]
    return progression


"""Clears the in-memory auth rate-limit state."""
def reset_auth_rate_limits() -> None:
    with _AUTH_RATE_LIMIT_LOCK:
        _AUTH_RATE_LIMITS.clear()


"""Returns the best available client IP for rate limiting."""
def _get_client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


"""Applies a single in-memory rate-limit bucket."""
def _enforce_rate_limit(bucket_key: tuple[str, str], limit: int) -> None:
    now = time.monotonic()
    window_start = now - AUTH_RATE_LIMIT_WINDOW_SECONDS

    with _AUTH_RATE_LIMIT_LOCK:
        request_times = _AUTH_RATE_LIMITS[bucket_key]

        while request_times and request_times[0] < window_start:
            request_times.popleft()

        if len(request_times) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Too many auth attempts. Please try again later.",
            )

        request_times.append(now)


"""Applies auth rate limits by IP and by user identifier."""
def enforce_auth_rate_limit(
    request: Request, *, username: Optional[str], action: str
) -> None:
    client_ip = _get_client_ip(request)
    _enforce_rate_limit((action, f"ip:{client_ip}"), AUTH_RATE_LIMIT_MAX_PER_IP)

    if username:
        normalized_username = username.strip().lower()
        if normalized_username:
            _enforce_rate_limit(
                (action, f"user:{normalized_username}"),
                AUTH_RATE_LIMIT_MAX_PER_USER,
            )


"""Sends a password reset email with the reset link."""
def send_password_reset_email(to_email: str, reset_token: str):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_pass = os.getenv("SMTP_PASS")
    from_email = os.getenv("SMTP_FROM", smtp_user)

    if not smtp_host or not smtp_user or not smtp_pass:
        raise RuntimeError("SMTP environment variables are not configured")

    frontend_base_url = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173")
    reset_link = f"{frontend_base_url}/reset-password?token={reset_token}"

    body = f"""
You requested a password reset.

Click the link below to continue:
{reset_link}

If you did not request this, you can ignore this email.
"""

    msg = MIMEMultipart()
    msg["Subject"] = "Password Reset Request"
    msg["From"] = from_email
    msg["To"] = to_email
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)


@app.get("/api/player/stats")
# Returns the current player's progression.
def player_stats(session_token: Optional[str] = Cookie(None)):
    user_id = get_user_from_session(session_token) if session_token else None
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    progression = get_user_progression(user_id)
    if not progression:
        raise HTTPException(status_code=404, detail="User progression not found")

    return attach_username_to_progression(progression)


@app.post("/api/player/purchase")
# Processes a shop purchase for the logged-in user.
def purchase_item(data: PurchaseRequest, session_token: Optional[str] = Cookie(None)):
    user_id = get_user_from_session(session_token) if session_token else None
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        progression = apply_purchase(user_id, data.item)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not progression:
        raise HTTPException(status_code=404, detail="User progression not found")

    return {
        "message": "Purchase successful",
        "item": data.item,
        "progression": attach_username_to_progression(progression),
    }


@app.post("/api/player/probability")
# Updates the saved heads probability for the logged-in user.
def update_probability(
    data: ProbabilityRequest, session_token: Optional[str] = Cookie(None)
):
    user_id = get_user_from_session(session_token) if session_token else None
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        progression = set_selected_heads_chance(user_id, data.selected_heads_chance)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not progression:
        raise HTTPException(status_code=404, detail="User progression not found")

    return {
        "message": "Probability updated",
        "progression": attach_username_to_progression(progression),
    }


@app.get("/api/shop-config")
# Returns the server-side shop configuration.
def shop_config():
    return {"items": SHOP_ITEMS}


@app.get("/api/flip")
# Performs one or more coin flips and updates progression.
def flip_coin(
    flip_count: int = Query(1, ge=1),
    session_token: Optional[str] = Cookie(None),
):
    user_id = get_user_from_session(session_token) if session_token else None
    effective_heads_chance = 50.0
    max_allowed_flips = 1

    if user_id:
        progression = get_user_progression(user_id)
        if not progression:
            raise HTTPException(status_code=404, detail="User progression not found")

        effective_heads_chance = require_progression_float(
            progression, "effective_heads_chance"
        )
        max_allowed_flips = require_progression_int(progression, "owned_coins")

        # Validate rate limit w/o recording yet
        is_valid, error_message = anti_cheat.validate_flip_request(user_id, flip_count)
        if not is_valid:
            raise HTTPException(status_code=429, detail=error_message)

    if flip_count > max_allowed_flips:
        raise HTTPException(
            status_code=400,
            detail=f"You can only flip up to {max_allowed_flips} coin(s) right now",
        )

    # Perform flips
    results = []
    heads_probability = effective_heads_chance / 100
    for _ in range(flip_count):
        outcome = "Heads" if random.random() < heads_probability else "Tails"
        results.append(outcome)

    heads_count = sum(1 for outcome in results if outcome == "Heads")
    tails_count = flip_count - heads_count
    progression = None
    heads_currency_gain = 0.0
    tails_currency_gain = 0.0
    streak_indices: list[int] = []

    if user_id:
        # Update stats
        flip_results = apply_flip_results(user_id, flip_count, results)
        if flip_results:
            progression, heads_currency_gain, tails_currency_gain, streak_indices = (
                flip_results
            )
            progression = attach_username_to_progression(progression)

        # Record the successful flips for limiting requests
        anti_cheat.record_flips(user_id, flip_count)
    return {
        "result": results[0],
        "results": results,
        "flip_count": flip_count,
        "heads_count": heads_count,
        "tails_count": tails_count,
        "heads_total": progression["heads_total"] if progression else heads_count,
        "tails_total": progression["tails_total"] if progression else tails_count,
        "heads_currency_gain": heads_currency_gain,
        "tails_currency_gain": tails_currency_gain,
        "streak_indices": streak_indices,
        "effective_heads_chance": effective_heads_chance,
        "progression": progression,
    }


pending_otp = {}


@app.post("/api/login")
# Starts login by verifying credentials and emailing an OTP.
def login(data: LoginRequest, request: Request):
    enforce_auth_rate_limit(request, username=data.username, action="login")
    user = login_user(data.username, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid login")
    if "error" in user:
        raise HTTPException(status_code=401, detail=user["error"])

    try:
        otp, expiry = authentication_email(user["email"])
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to send verification code. Please try again later.",
        )

    pending_otp[user["user_id"]] = (otp, expiry)
    return JSONResponse(
        content={
            "message": "OTP sent",
            "user_id": user["user_id"],
            "otp_required": True,
        }
    )


@app.post("/api/verify-otp")
# Verifies an OTP code and creates a session.
def verify_otp(data: OTPRequest, request: Request):
    enforce_auth_rate_limit(request, username=str(data.user_id), action="verify-otp")
    entry = pending_otp.get(data.user_id)
    if not entry:
        raise HTTPException(status_code=401, detail="No pending OTP")

    otp, expiry = entry
    if time.time() > expiry:
        pending_otp.pop(data.user_id, None)
        raise HTTPException(status_code=401, detail="OTP expired")
    if data.otp != otp:
        raise HTTPException(status_code=401, detail="Invalid OTP")

    pending_otp.pop(data.user_id, None)
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (data.user_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid login")
    user = dict(row)
    # Create session
    try:
        session_token = create_session(data.user_id)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to create session")

    # Create response with user data
    response = JSONResponse(
        content={
            "message": "Login successful",
            "user": {
                "user_id": user["user_id"],
                "username": user["username"],
                "email": user["email"],
            },
        }
    )

    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        max_age=3600,
        expires=3600,
        samesite="lax",
        secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
        path="/",
    )
    return response


@app.post("/api/signup")
# Creates a new user account.
def signup(data: SignupRequests, request: Request):
    enforce_auth_rate_limit(request, username=data.username, action="signup")

    valid, errors = validate(data.password)
    if not valid:
        raise HTTPException(status_code=400, detail="\n".join(errors))

    if len(data.security_questions) != 5:
        raise HTTPException(
            status_code=400, detail="Exactly 5 security questions are required"
        )

    normalized_questions = []
    seen_questions = set()

    for item in data.security_questions:
        question_text = item.question_text.strip()
        answer = item.answer.strip()

        if not question_text or not answer:
            raise HTTPException(
                status_code=400,
                detail="All security questions and answers are required",
            )

        lowered_question = question_text.lower()
        if lowered_question in seen_questions:
            raise HTTPException(
                status_code=400, detail="Security questions must be unique"
            )

        seen_questions.add(lowered_question)
        normalized_questions.append(
            {
                "question_text": question_text,
                "answer": answer,
            }
        )

    try:
        user_id = create_user(
            username=data.username,
            password=data.password,
            email=data.email,
            security_questions=normalized_questions,
        )
        return {"message": "User created successfully", "user_id": user_id}

    except Exception as e:
        # so user knows account is already made with credentials
        if "UNIQUE constraint failed" in str(e):
            raise HTTPException(
                status_code=400, detail="Username or email already exist"
            )
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/logout")
# Logs out the current session.
def logout(session_token: Optional[str] = Cookie(None)):
    if session_token:
        delete_session(session_token)

    response = JSONResponse(content={"message": "Logged out successfully"})
    response.delete_cookie("session_token", path="/")
    return response


@app.post("/api/forgot-password")
# Starts the password reset flow for an email address.
def forgot_password(data: ForgotPasswordRequest, request: Request):
    enforce_auth_rate_limit(request, username=data.email, action="forgot-password")
    generic_message = "If that email exists, a password reset link has been sent."

    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, email FROM Users WHERE email = ?", (data.email,))
    user = cursor.fetchone()
    conn.close()

    if not user:
        return {"message": generic_message}

    try:
        reset_token = create_password_reset_token(user["user_id"])
        send_password_reset_email(user["email"], reset_token)

        return {"message": generic_message}

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Failed to send password reset email",
        )


@app.get("/api/reset-password/question")
# Returns the security question for a valid reset token.
def get_reset_password_question(token: str):
    result = get_reset_question_by_token(token)

    if not result:
        raise HTTPException(status_code=400, detail="Invalid token")

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    return {
        "question_text": result["question_text"],
    }


@app.post("/api/reset-password")
# Resets a password after verifying the reset token and security answer.
def reset_password(data: ResetPasswordRequest, request: Request):
    enforce_auth_rate_limit(request, username=data.token, action="reset-password")
    conn = get_conn()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT user_id, reset_expiry, reset_question_id
        FROM Auth
        WHERE reset_token = ?
    """,
        (data.token,),
    )
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid token")

    if not row["reset_expiry"] or datetime.now() > datetime.fromisoformat(
        row["reset_expiry"]
    ):
        conn.close()
        raise HTTPException(status_code=400, detail="Token expired")

    user_id = row["user_id"]
    reset_question_id = row["reset_question_id"]

    if not reset_question_id:
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid reset state")

    cursor.execute(
        """
        SELECT answer_hash, answer_salt
        FROM SecurityQuestions
        WHERE security_question_id = ? AND user_id = ?
    """,
        (reset_question_id, user_id),
    )
    question_row = cursor.fetchone()

    if not question_row:
        conn.close()
        raise HTTPException(status_code=400, detail="Security question not found")

    normalized_answer = clean_input(data.answer).strip().lower()
    stored_answer_salt = question_row["answer_salt"]
    if stored_answer_salt:
        submitted_answer_hash = password_hash(normalized_answer, stored_answer_salt)
    else:
        submitted_answer_hash = blake_hash(normalized_answer)

    if submitted_answer_hash != question_row["answer_hash"]:
        conn.close()
        raise HTTPException(status_code=401, detail="Incorrect security answer")

    valid, errors = validate(data.new_password)
    if not valid:
        conn.close()
        raise HTTPException(status_code=400, detail="\n".join(errors))

    new_hash, new_salt = password_hash(data.new_password)

    cursor.execute(
        """
        UPDATE Users
        SET password_hash = ?, salt = ?
        WHERE user_id = ?
    """,
        (new_hash, new_salt, user_id),
    )

    cursor.execute(
        """
    UPDATE Auth
    SET reset_token = NULL,
        reset_expiry = NULL,
        reset_question_id = NULL,
        session_token = NULL,
        session_expiry = NULL
    WHERE user_id = ?
""",
        (user_id,),
    )

    conn.commit()
    conn.close()

    return {"message": "Password reset successful"}
