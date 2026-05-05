import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend import main
from backend.database import get_engine, reset_engine


@pytest.fixture()
def client(tmp_path: Path):
    database_path = tmp_path / "test.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{database_path.as_posix()}"
    os.environ["COOKIE_SECURE"] = "false"
    reset_engine()
    main.reset_auth_rate_limits()

    with get_engine().begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS SecurityQuestions"))
        conn.execute(text("DROP TABLE IF EXISTS Flip_history"))
        conn.execute(text("DROP TABLE IF EXISTS User_stats"))
        conn.execute(text("DROP TABLE IF EXISTS Auth"))
        conn.execute(text("DROP TABLE IF EXISTS Users"))

        conn.execute(
            text(
                """
                CREATE TABLE Users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL DEFAULT '',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE Auth (
                    auth_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL UNIQUE,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    last_attempt DATETIME,
                    session_token TEXT,
                    session_expiry DATETIME,
                    FOREIGN KEY(user_id) REFERENCES Users(user_id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE User_stats (
                    user_id INTEGER PRIMARY KEY,
                    flips INTEGER NOT NULL DEFAULT 0,
                    heads_currency REAL NOT NULL DEFAULT 0,
                    tails_currency REAL NOT NULL DEFAULT 0,
                    heads_boost INTEGER NOT NULL DEFAULT 0,
                    owned_coins INTEGER NOT NULL DEFAULT 1,
                    heads_total INTEGER NOT NULL DEFAULT 0,
                    tails_total INTEGER NOT NULL DEFAULT 0,
                    selected_heads_chance REAL NOT NULL DEFAULT 50,
                    base_heads_chance REAL NOT NULL DEFAULT 50,
                    effective_heads_chance REAL NOT NULL DEFAULT 50,
                    slider_wiggle_purchases INTEGER NOT NULL DEFAULT 0,
                    flip_multiplier_purchases INTEGER NOT NULL DEFAULT 0,
                    extra_coin_purchases INTEGER NOT NULL DEFAULT 0,
                    animation_speed_purchases INTEGER NOT NULL DEFAULT 0,
                    streak_bonus_purchases INTEGER NOT NULL DEFAULT 0,
                    heads_streak_current INTEGER NOT NULL DEFAULT 0,
                    tails_streak_current INTEGER NOT NULL DEFAULT 0,
                    heads_streak_best INTEGER NOT NULL DEFAULT 0,
                    tails_streak_best INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY(user_id) REFERENCES Users(user_id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE Flip_history (
                    flip_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    flip_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                    flips_requested INTEGER NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES Users(user_id)
                )
                """
            )
        )
        conn.execute(
            text(
                """
                CREATE TABLE SecurityQuestions (
                    security_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    question_text TEXT NOT NULL,
                    answer_hash TEXT NOT NULL,
                    answer_salt TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(user_id) REFERENCES Users(user_id)
                )
                """
            )
        )

    with TestClient(main.app) as test_client:
        yield test_client


def signup_payload(username: str = "testuser", email: str = "test@example.com"):
    return {
        "username": username,
        "email": email,
        "password": "Password1!",
        "security_questions": [
            {"question_text": "First pet?", "answer": "Comet"},
            {"question_text": "Birth city?", "answer": "Reno"},
            {"question_text": "Favorite teacher?", "answer": "Lee"},
        ],
    }


def login(client: TestClient, username: str = "testuser", password: str = "Password1!"):
    return client.post(
        "/api/login",
        json={
            "username": username,
            "password": password,
        },
    )


def test_signup_creates_related_records(client: TestClient):
    response = client.post("/api/signup", json=signup_payload())
    assert response.status_code == 200

    with get_engine().connect() as conn:
        user_count = conn.execute(text("SELECT COUNT(*) FROM Users")).scalar_one()
        auth_count = conn.execute(text("SELECT COUNT(*) FROM Auth")).scalar_one()
        stats_count = conn.execute(text("SELECT COUNT(*) FROM User_stats")).scalar_one()
        question_count = conn.execute(
            text("SELECT COUNT(*) FROM SecurityQuestions")
        ).scalar_one()

    assert user_count == 1
    assert auth_count == 1
    assert stats_count == 1
    assert question_count == 3


def test_login_sets_cookie_and_logout_clears_it(client: TestClient):
    client.post("/api/signup", json=signup_payload())

    login_response = login(client)
    assert login_response.status_code == 200
    assert "session_token" in client.cookies

    logout_response = client.post("/api/logout")
    assert logout_response.status_code == 200
    assert client.cookies.get("session_token") is None


def test_duplicate_signup_returns_friendly_error(client: TestClient):
    first = client.post("/api/signup", json=signup_payload())
    second = client.post("/api/signup", json=signup_payload())

    assert first.status_code == 200
    assert second.status_code == 400
    assert second.json()["detail"] == "Username or email already exist"


def test_authenticated_progression_endpoints_work(client: TestClient):
    signup_response = client.post("/api/signup", json=signup_payload())
    assert signup_response.status_code == 200

    login_response = login(client)
    assert login_response.status_code == 200

    with get_engine().begin() as conn:
        conn.execute(
            text(
                """
                UPDATE User_stats
                SET heads_currency = 10,
                    tails_currency = 10,
                    slider_wiggle_purchases = 1
                WHERE user_id = 1
                """
            )
        )

    stats_response = client.get("/api/player/stats")
    assert stats_response.status_code == 200
    assert stats_response.json()["username"] == "testuser"

    purchase_response = client.post(
        "/api/player/purchase",
        json={"item": "probability_wiggle"},
    )
    assert purchase_response.status_code == 200

    probability_response = client.post(
        "/api/player/probability",
        json={"selected_heads_chance": 52},
    )
    assert probability_response.status_code == 200
    assert probability_response.json()["progression"]["selected_heads_chance"] == 52

    flip_response = client.get("/api/flip?flip_count=1")
    assert flip_response.status_code == 200
    assert flip_response.json()["flip_count"] == 1
    assert flip_response.json()["progression"]["username"] == "testuser"
