from contextlib import asynccontextmanager
from collections import defaultdict, deque
import os
import random
from threading import Lock
import time
from typing import Optional

from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr

from .anti_cheat_service import anti_cheat
from .auth_service import (
    cleanup_expired_sessions,
    create_session,
    delete_session,
    get_user_from_session,
)
from .database import check_database_connection, create_schema, fetch_one, get_conn
from .game_service import (
    SHOP_ITEMS,
    apply_flip_results,
    apply_purchase,
    get_user_progression,
    set_selected_heads_chance,
)
from .hash import validate
from .user_service import create_user, login_user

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


def parse_allowed_origins() -> list[str]:
    configured = os.getenv("ALLOWED_ORIGINS", "").strip()
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]
    app_base_url = os.getenv("APP_BASE_URL", "http://localhost:5173").strip()
    return [
        app_base_url,
        "http://127.0.0.1:5173",
    ]


@asynccontextmanager
async def lifespan(_: FastAPI):
    check_database_connection()
    create_schema()
    cleanup_expired_sessions()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def require_progression_float(progression: dict, key: str) -> float:
    value = progression.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")
    return float(value)


def require_progression_int(progression: dict, key: str) -> int:
    value = progression.get(key)
    if isinstance(value, bool):
        raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise HTTPException(status_code=500, detail=f"Invalid progression field: {key}")


def attach_username_to_progression(progression: dict) -> dict:
    with get_conn() as conn:
        user_row = fetch_one(
            conn,
            """
            SELECT username
            FROM Users
            WHERE user_id = :user_id
            """,
            {
                "user_id": progression["user_id"],
            },
        )

    if not user_row:
        raise HTTPException(status_code=404, detail="User not found")

    progression["username"] = user_row["username"]
    return progression


def reset_auth_rate_limits() -> None:
    with _AUTH_RATE_LIMIT_LOCK:
        _AUTH_RATE_LIMITS.clear()


def _get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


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


@app.get("/api/health")
def healthcheck():
    return {"ok": True}


@app.get("/api/player/stats")
def player_stats(session_token: Optional[str] = Cookie(None)):
    user_id = get_user_from_session(session_token) if session_token else None
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    progression = get_user_progression(user_id)
    if not progression:
        raise HTTPException(status_code=404, detail="User progression not found")

    return attach_username_to_progression(progression)


@app.post("/api/player/purchase")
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
def shop_config():
    return {"items": SHOP_ITEMS}


@app.get("/api/flip")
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

        is_valid, error_message = anti_cheat.validate_flip_request(user_id, flip_count)
        if not is_valid:
            raise HTTPException(status_code=429, detail=error_message)

    if flip_count > max_allowed_flips:
        raise HTTPException(
            status_code=400,
            detail=f"You can only flip up to {max_allowed_flips} coin(s) right now",
        )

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
        flip_results = apply_flip_results(user_id, flip_count, results)
        if flip_results:
            progression, heads_currency_gain, tails_currency_gain, streak_indices = (
                flip_results
            )
            progression = attach_username_to_progression(progression)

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


@app.post("/api/login")
def login(data: LoginRequest, request: Request):
    enforce_auth_rate_limit(request, username=data.username, action="login")
    user = login_user(data.username, data.password)
    if not user or "error" in user:
        raise HTTPException(
            status_code=401,
            detail=user["error"] if user and "error" in user else "Invalid login",
        )

    try:
        session_token = create_session(int(user["user_id"]))
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Failed to create session") from exc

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
def signup(data: SignupRequests, request: Request):
    enforce_auth_rate_limit(request, username=data.username, action="signup")

    valid, errors = validate(data.password)
    if not valid:
        raise HTTPException(status_code=400, detail="\n".join(errors))

    if len(data.security_questions) != 3:
        raise HTTPException(
            status_code=400, detail="Exactly 3 security questions are required"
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

    except Exception as exc:
        if "unique" in str(exc).lower():
            raise HTTPException(
                status_code=400, detail="Username or email already exist"
            ) from exc
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/logout")
def logout(session_token: Optional[str] = Cookie(None)):
    if session_token:
        delete_session(session_token)

    response = JSONResponse(content={"message": "Logged out successfully"})
    response.delete_cookie("session_token", path="/")
    return response
