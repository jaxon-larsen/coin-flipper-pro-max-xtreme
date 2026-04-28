import sys
import os

import pytest
import sqlite3
from unittest.mock import patch, MagicMock
from User_Services import create_user, get_user, login_user, get_user_stats
from database import get_conn  # Add this import
from hash import password_hash


def make_security_questions():
    return [
        {"question_text": "Favorite color?", "answer": "Blue"},
        {"question_text": "Pet name?", "answer": "Comet"},
        {"question_text": "City of birth?", "answer": "Reno"},
        {"question_text": "Best friend?", "answer": "Avery"},
        {"question_text": "Dream job?", "answer": "Engineer"},
    ]


# Fixture to create a test database
@pytest.fixture
def test_db():
    """Create a test database and populate with required data"""
    from database import create_database

    # Create tables
    create_database()

    yield

    # Cleanup after tests
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM SecurityQuestions")
    cursor.execute("DELETE FROM Auth")
    cursor.execute("DELETE FROM User_stats")
    cursor.execute("DELETE FROM Users")
    conn.commit()
    conn.close()


# Mock the Auth_Services functions
@pytest.fixture
def mock_auth_services():
    with patch("User_Services.check_account_locked") as mock_check_locked, patch(
        "User_Services.record_login_attempts"
    ) as mock_record, patch("User_Services.reset_login_attempts") as mock_reset:

        # Set default return values
        mock_check_locked.return_value = False

        yield {
            "check_locked": mock_check_locked,
            "record": mock_record,
            "reset": mock_reset,
        }


# Tests for create_user
class TestCreateUser:
    def test_create_user_success(self, test_db):
        """Test successful user creation"""
        user_id = create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        assert user_id is not None
        assert isinstance(user_id, int)

        # Verify user was created
        user = get_user("testuser")
        assert user is not None
        assert user["username"] == "testuser"
        assert user["email"] == "test@example.com"
        assert user["password_hash"]
        assert user["password_hash"] != "password123"

    def test_create_user_duplicate_username(self, test_db):
        """Test creating user with existing username"""
        # Create first user
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        # Try to create duplicate username
        with pytest.raises(sqlite3.IntegrityError) as exc_info:
            create_user(
                "testuser",
                "different",
                "different@example.com",
                make_security_questions(),
            )

        assert "UNIQUE constraint failed" in str(exc_info.value)

    def test_create_user_duplicate_email(self, test_db):
        """Test creating user with existing email"""
        # Create first user
        create_user(
            "user1",
            "password123",
            "same@example.com",
            make_security_questions(),
        )

        # Try to create duplicate email
        with pytest.raises(sqlite3.IntegrityError) as exc_info:
            create_user(
                "user2",
                "password456",
                "same@example.com",
                make_security_questions(),
            )

        assert "UNIQUE constraint failed" in str(exc_info.value)

    def test_create_user_verifies_related_tables(self, test_db):
        """Test that user creation populates related tables"""
        user_id = create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        conn = get_conn()
        cursor = conn.cursor()

        # Check User_stats
        cursor.execute("SELECT * FROM User_stats WHERE user_id = ?", (user_id,))
        stats = cursor.fetchone()
        assert stats is not None
        assert stats["flips"] == 0
        assert stats["heads_currency"] == 0
        assert stats["tails_currency"] == 0
        assert stats["heads_total"] == 0
        assert stats["tails_total"] == 0
        assert stats["owned_coins"] == 1

        # Check Auth table
        cursor.execute("SELECT * FROM Auth WHERE user_id = ?", (user_id,))
        auth = cursor.fetchone()
        assert auth is not None
        assert auth["failed_attempts"] == 0

        conn.close()

    def test_create_user_missing_fields(self, test_db):
        """Test creating user with missing required fields"""
        with pytest.raises((AttributeError, TypeError)):
            create_user(
                "testuser",
                None,
                "test@example.com",
                make_security_questions(),
            )


# Tests for get_user
class TestGetUser:
    def test_get_existing_user(self, test_db):
        """Test retrieving an existing user"""
        user_id = create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        user = get_user("testuser")

        assert user is not None
        assert user["user_id"] == user_id
        assert user["username"] == "testuser"
        assert user["email"] == "test@example.com"
        assert user["password_hash"]
        assert user["password_hash"] != "password123"
        assert "created_at" in user

    def test_get_nonexistent_user(self, test_db):
        """Test retrieving a user that doesn't exist"""
        user = get_user("nonexistent")
        assert user is None

    def test_get_user_empty_username(self, test_db):
        """Test retrieving user with empty username"""
        user = get_user("")
        assert user is None

    def test_get_user_case_sensitive(self, test_db):
        """Test that username lookup is case sensitive"""
        create_user(
            "TestUser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        # Try with different case
        user = get_user("testuser")
        assert user is None

        # Try with correct case
        user = get_user("TestUser")
        assert user is not None


# Tests for login_user
class TestLoginUser:
    def test_login_success(self, test_db, mock_auth_services):
        """Test successful login"""
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        result = login_user("testuser", "password123")

        assert result is not None
        assert isinstance(result, dict)
        assert result["username"] == "testuser"
        assert result["email"] == "test@example.com"
        assert "password_hash" in result

        # Verify auth functions were called
        mock_auth_services["check_locked"].assert_called_once()
        mock_auth_services["reset"].assert_called_once()
        mock_auth_services["record"].assert_not_called()

    def test_login_wrong_username(self, test_db, mock_auth_services):
        """Test login with wrong username"""
        result = login_user("wronguser", "password123")

        assert result == {"error": "Invalid username or password"}

        # Verify no auth functions were called
        mock_auth_services["check_locked"].assert_not_called()
        mock_auth_services["record"].assert_not_called()
        mock_auth_services["reset"].assert_not_called()

    def test_login_wrong_password(self, test_db, mock_auth_services):
        """Test login with wrong password"""
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        result = login_user("testuser", "wrongpassword")

        assert result == {"error": "Invalid username or password"}

        # Verify record_login_attempts was called
        mock_auth_services["check_locked"].assert_called_once()
        mock_auth_services["record"].assert_called_once()
        mock_auth_services["reset"].assert_not_called()

    def test_login_locked_account(self, test_db, mock_auth_services):
        """Test login attempt on locked account"""
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        # Mock account as locked
        mock_auth_services["check_locked"].return_value = True

        result = login_user("testuser", "password123")

        assert result == {"error": "Account locked. Please try again later"}

        # Verify password wasn't checked
        mock_auth_services["record"].assert_not_called()
        mock_auth_services["reset"].assert_not_called()

    def test_login_empty_password(self, test_db, mock_auth_services):
        """Test login with empty password"""
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        result = login_user("testuser", "")

        assert result == {"error": "Invalid username or password"}
        mock_auth_services["record"].assert_called_once()


# Tests for get_user_stats
class TestGetUserStats:
    def test_get_stats_existing_user(self, test_db):
        """Test retrieving stats for existing user"""
        user_id = create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        # Update stats directly in database
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE User_stats
            SET flips = 10,
                heads_currency = 5,
                tails_currency = 7,
                heads_total = 10,
                tails_total = 0
            WHERE user_id = ?
            """,
            (user_id,),
        )
        conn.commit()
        conn.close()

        stats = get_user_stats("testuser")

        assert stats is not None
        assert stats["flips"] == 10
        assert stats["heads_currency"] == 5
        assert stats["tails_currency"] == 7
        assert stats["heads_total"] == 10
        assert stats["tails_total"] == 0

    def test_get_stats_nonexistent_user(self, test_db):
        """Test retrieving stats for nonexistent user"""
        stats = get_user_stats("nonexistent")
        assert stats is None

    def test_get_stats_new_user_default_values(self, test_db):
        """Test stats for new user have default values"""
        create_user(
            "testuser",
            "password123",
            "test@example.com",
            make_security_questions(),
        )

        stats = get_user_stats("testuser")

        assert stats is not None
        assert stats["flips"] == 0
        assert stats["heads_currency"] == 0
        assert stats["tails_currency"] == 0
        assert stats["heads_total"] == 0
        assert stats["tails_total"] == 0
        assert stats["owned_coins"] == 1

    def test_get_stats_user_with_no_stats(self, test_db):
        """Test getting stats for user with no stats record"""
        # Manually insert user without stats (skipping User_stats insert)
        conn = get_conn()
        cursor = conn.cursor()
        try:
            hashed_password, salt = password_hash("password")
            cursor.execute(
                """
                INSERT INTO users(username, password_hash, email, salt)
                VALUES(?,?,?,?)
                """,
                ("nouser", hashed_password, "no@example.com", salt),
            )
            user_id = cursor.lastrowid

            # Insert into Auth to maintain foreign key constraints
            cursor.execute(
                "INSERT INTO Auth (user_id) VALUES(?)",
                (user_id,),
            )
            conn.commit()
        finally:
            conn.close()

        stats = get_user_stats("nouser")
        assert stats is None


# Integration tests
class TestUserWorkflow:
    def test_full_user_workflow(self, test_db, mock_auth_services):
        """Test complete user workflow: create, login, get stats"""
        # Create user
        user_id = create_user(
            "workflow_user",
            "mypassword",
            "workflow@example.com",
            make_security_questions(),
        )
        assert user_id is not None

        # Login
        login_result = login_user("workflow_user", "mypassword")
        assert login_result is not None
        assert isinstance(login_result, dict)
        assert login_result["user_id"] == user_id

        # Get stats
        stats = get_user_stats("workflow_user")
        assert stats is not None
        assert stats["flips"] == 0
        assert stats["heads_currency"] == 0
        assert stats["tails_currency"] == 0
        assert stats["heads_total"] == 0
        assert stats["tails_total"] == 0

        # Update stats manually
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE User_stats
            SET flips = 5,
                heads_currency = 3,
                tails_currency = 4,
                heads_total = 2,
                tails_total = 3
            WHERE user_id = ?
            """,
            (user_id,),
        )
        conn.commit()
        conn.close()

        # Verify stats updated
        updated_stats = get_user_stats("workflow_user")
        assert updated_stats["flips"] == 5
        assert updated_stats["heads_currency"] == 3
        assert updated_stats["tails_currency"] == 4
        assert updated_stats["heads_total"] == 2
        assert updated_stats["tails_total"] == 3


# Error handling tests
class TestErrorHandling:
    def test_database_connection_error(self):
        """Test handling of database connection errors"""
        with patch("User_Services.get_conn") as mock_get_conn:
            mock_get_conn.side_effect = sqlite3.Error("Connection error")

            with pytest.raises(sqlite3.Error):
                create_user(
                    "testuser",
                    "password",
                    "test@example.com",
                    make_security_questions(),
                )

    def test_create_user_rollback_on_error(self, test_db):
        """Test that transaction is rolled back on error"""
        # This will fail because of a forced SecurityQuestions insert error
        with patch("User_Services.get_conn") as mock_get_conn:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()

            # Make the SecurityQuestions insert fail
            def side_effect(*args, **kwargs):
                if "SecurityQuestions" in args[0]:
                    raise sqlite3.IntegrityError("Foreign key failed")

            mock_cursor.execute.side_effect = side_effect
            mock_conn.cursor.return_value = mock_cursor
            mock_get_conn.return_value = mock_conn

            with pytest.raises(sqlite3.IntegrityError):
                create_user(
                    "testuser",
                    "password",
                    "test@example.com",
                    make_security_questions(),
                )

            # Verify rollback was called
            mock_conn.rollback.assert_called_once()
            mock_conn.close.assert_called_once()
