import sys
import os

import pytest
import sqlite3
from unittest.mock import patch, MagicMock
from User_Services import create_user, get_user, login_user, get_user_stats
from database import get_conn  # Add this import

# Fixture to create a test database
@pytest.fixture
def test_db():
    """Create a test database and populate with required data"""
    from database import create_database
    
    # Create tables
    create_database()
    
    # Add a default coin (needed for user_coins foreign key)
    conn = get_conn()
    cursor = conn.cursor()
    
    # Check if coins table is empty and add default coin
    cursor.execute("SELECT COUNT(*) as count FROM coins")
    result = cursor.fetchone()
    if result['count'] == 0:
        cursor.execute(
            "INSERT INTO coins (coin_name, probability) VALUES (?, ?)",
            ('Basic Coin', 50)
        )
        conn.commit()
    
    conn.close()
    
    yield
    
    # Cleanup after tests
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM Auth")
    cursor.execute("DELETE FROM user_coins")
    cursor.execute("DELETE FROM User_stats")
    cursor.execute("DELETE FROM Users")
    # Don't delete coins as they might be needed for other tests
    conn.commit()
    conn.close()

# Mock the Auth_Services functions
@pytest.fixture
def mock_auth_services():
    with patch('User_Services.check_account_locked') as mock_check_locked, \
         patch('User_Services.record_login_attempts') as mock_record, \
         patch('User_Services.reset_login_attempts') as mock_reset:
        
        # Set default return values
        mock_check_locked.return_value = False
        
        yield {
            'check_locked': mock_check_locked,
            'record': mock_record,
            'reset': mock_reset
        }

# Tests for create_user
class TestCreateUser:
    def test_create_user_success(self, test_db):
        """Test successful user creation"""
        user_id = create_user("testuser", "password123", "test@example.com")
        
        assert user_id is not None
        assert isinstance(user_id, int)
        
        # Verify user was created
        user = get_user("testuser")
        assert user is not None
        assert user['username'] == "testuser"
        assert user['email'] == "test@example.com"
        assert user['password_hash'] == "password123"
    
    def test_create_user_duplicate_username(self, test_db):
        """Test creating user with existing username"""
        # Create first user
        create_user("testuser", "password123", "test@example.com")
        
        # Try to create duplicate username
        with pytest.raises(sqlite3.IntegrityError) as exc_info:
            create_user("testuser", "different", "different@example.com")
        
        assert "UNIQUE constraint failed" in str(exc_info.value)
    
    def test_create_user_duplicate_email(self, test_db):
        """Test creating user with existing email"""
        # Create first user
        create_user("user1", "password123", "same@example.com")
        
        # Try to create duplicate email
        with pytest.raises(sqlite3.IntegrityError) as exc_info:
            create_user("user2", "password456", "same@example.com")
        
        assert "UNIQUE constraint failed" in str(exc_info.value)
    
    def test_create_user_verifies_related_tables(self, test_db):
        """Test that user creation populates related tables"""
        user_id = create_user("testuser", "password123", "test@example.com")
        
        conn = get_conn()
        cursor = conn.cursor()
        
        # Check User_stats
        cursor.execute("SELECT * FROM User_stats WHERE user_id = ?", (user_id,))
        stats = cursor.fetchone()
        assert stats is not None
        assert stats['flips'] == 0
        assert stats['coins'] == 0
        assert stats['score'] == 0
        
        # Check user_coins
        cursor.execute("SELECT * FROM user_coins WHERE user_id = ?", (user_id,))
        user_coin = cursor.fetchone()
        assert user_coin is not None
        assert user_coin['coin_id'] == 1
        assert user_coin['quantity'] == 1
        
        # Check Auth table
        cursor.execute("SELECT * FROM Auth WHERE user_id = ?", (user_id,))
        auth = cursor.fetchone()
        assert auth is not None
        assert auth['salt'] == 'salt placeholder'
        assert auth['failed_attempts'] == 0
        
        conn.close()
    
    def test_create_user_missing_fields(self, test_db):
        """Test creating user with missing required fields"""
        with pytest.raises(sqlite3.IntegrityError):
            create_user("testuser", None, "test@example.com")

# Tests for get_user
class TestGetUser:
    def test_get_existing_user(self, test_db):
        """Test retrieving an existing user"""
        user_id = create_user("testuser", "password123", "test@example.com")
        
        user = get_user("testuser")
        
        assert user is not None
        assert user['user_id'] == user_id
        assert user['username'] == "testuser"
        assert user['email'] == "test@example.com"
        assert user['password_hash'] == "password123"
        assert 'created_at' in user
    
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
        create_user("TestUser", "password123", "test@example.com")
        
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
        create_user("testuser", "password123", "test@example.com")
        
        result = login_user("testuser", "password123")
        
        assert result is not None
        assert isinstance(result, dict)
        assert result['username'] == "testuser"
        assert result['email'] == "test@example.com"
        assert 'password_hash' in result
        
        # Verify auth functions were called
        mock_auth_services['check_locked'].assert_called_once()
        mock_auth_services['reset'].assert_called_once()
        mock_auth_services['record'].assert_not_called()
    
    def test_login_wrong_username(self, test_db, mock_auth_services):
        """Test login with wrong username"""
        result = login_user("wronguser", "password123")
        
        assert result == {"error": "Wrong username or password"}
        
        # Verify no auth functions were called
        mock_auth_services['check_locked'].assert_not_called()
        mock_auth_services['record'].assert_not_called()
        mock_auth_services['reset'].assert_not_called()
    
    def test_login_wrong_password(self, test_db, mock_auth_services):
        """Test login with wrong password"""
        create_user("testuser", "password123", "test@example.com")
        
        result = login_user("testuser", "wrongpassword")
        
        assert result == {"error": "Wrong username or password"}
        
        # Verify record_login_attempts was called
        mock_auth_services['check_locked'].assert_called_once()
        mock_auth_services['record'].assert_called_once()
        mock_auth_services['reset'].assert_not_called()
    
    def test_login_locked_account(self, test_db, mock_auth_services):
        """Test login attempt on locked account"""
        create_user("testuser", "password123", "test@example.com")
        
        # Mock account as locked
        mock_auth_services['check_locked'].return_value = True
        
        result = login_user("testuser", "password123")
        
        assert result == {"error": "Account locked try again later"}
        
        # Verify password wasn't checked
        mock_auth_services['record'].assert_not_called()
        mock_auth_services['reset'].assert_not_called()
    
    def test_login_empty_password(self, test_db, mock_auth_services):
        """Test login with empty password"""
        create_user("testuser", "password123", "test@example.com")
        
        result = login_user("testuser", "")
        
        assert result == {"error": "Wrong username or password"}
        mock_auth_services['record'].assert_called_once()

# Tests for get_user_stats
class TestGetUserStats:
    def test_get_stats_existing_user(self, test_db):
        """Test retrieving stats for existing user"""
        user_id = create_user("testuser", "password123", "test@example.com")
        
        # Update stats directly in database
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE User_stats SET flips = 10, coins = 5, score = 100 WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        conn.close()
        
        stats = get_user_stats("testuser")
        
        assert stats is not None
        assert stats['flips'] == 10
        assert stats['coins'] == 5
        assert stats['score'] == 100
    
    def test_get_stats_nonexistent_user(self, test_db):
        """Test retrieving stats for nonexistent user"""
        stats = get_user_stats("nonexistent")
        assert stats is None
    
    def test_get_stats_new_user_default_values(self, test_db):
        """Test stats for new user have default values"""
        create_user("testuser", "password123", "test@example.com")
        
        stats = get_user_stats("testuser")
        
        assert stats is not None
        assert stats['flips'] == 0
        assert stats['coins'] == 0
        assert stats['score'] == 0
    
    def test_get_stats_user_with_no_stats(self, test_db):
        """Test getting stats for user with no stats record"""
        # Manually insert user without stats (skipping User_stats insert)
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users(username, password_hash, email) VALUES(?,?,?)",
            ("nouser", "password", "no@example.com")
        )
        user_id = cursor.lastrowid
        
        # Insert into Auth to maintain foreign key constraints
        cursor.execute(
            "INSERT INTO Auth (user_id, salt) VALUES(?,?)",
            (user_id, "salt")
        )
        
        # Insert into user_coins
        cursor.execute(
            "INSERT INTO user_coins(user_id, coin_id, quantity) VALUES(?,?,?)",
            (user_id, 1, 1)
        )
        conn.commit()
        conn.close()
        
        stats = get_user_stats("nouser")
        assert stats is None

# Integration tests
class TestUserWorkflow:
    def test_full_user_workflow(self, test_db, mock_auth_services):
        """Test complete user workflow: create, login, get stats"""
        # Create user
        user_id = create_user("workflow_user", "mypassword", "workflow@example.com")
        assert user_id is not None
        
        # Login
        login_result = login_user("workflow_user", "mypassword")
        assert login_result is not None
        assert isinstance(login_result, dict)
        assert login_result['user_id'] == user_id
        
        # Get stats
        stats = get_user_stats("workflow_user")
        assert stats is not None
        assert stats['flips'] == 0
        assert stats['coins'] == 0
        assert stats['score'] == 0
        
        # Update stats manually
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE User_stats SET flips = 5, coins = 3, score = 50 WHERE user_id = ?",
            (user_id,)
        )
        conn.commit()
        conn.close()
        
        # Verify stats updated
        updated_stats = get_user_stats("workflow_user")
        assert updated_stats['flips'] == 5
        assert updated_stats['coins'] == 3
        assert updated_stats['score'] == 50

# Error handling tests
class TestErrorHandling:
    def test_database_connection_error(self):
        """Test handling of database connection errors"""
        with patch('User_Services.get_conn') as mock_get_conn:
            mock_get_conn.side_effect = sqlite3.Error("Connection error")
            
            with pytest.raises(sqlite3.Error):
                create_user("testuser", "password", "test@example.com")
    
    def test_create_user_rollback_on_error(self, test_db):
        """Test that transaction is rolled back on error"""
        # This will fail because of missing coin_id
        with patch('User_Services.get_conn') as mock_get_conn:
            mock_conn = MagicMock()
            mock_cursor = MagicMock()
            
            # Make the third insert (user_coins) fail
            def side_effect(*args, **kwargs):
                if "user_coins" in args[0]:
                    raise sqlite3.IntegrityError("Foreign key failed")
            
            mock_cursor.execute.side_effect = side_effect
            mock_conn.cursor.return_value = mock_cursor
            mock_get_conn.return_value = mock_conn
            
            with pytest.raises(sqlite3.IntegrityError):
                create_user("testuser", "password", "test@example.com")
            
            # Verify rollback was called
            mock_conn.rollback.assert_called_once()
            mock_conn.close.assert_called_once()