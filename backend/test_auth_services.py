import sys
import os


import unittest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import sqlite3

from Auth_Services import (
    record_login_attempts,
    reset_login_attempts,
    check_account_locked,
    MAX_LOGIN_ATTEMPTS,
    LOCKED_TIME
)


class TestAuthServices(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures before each test method."""
        # Create a mock connection and cursor
        self.mock_conn = MagicMock()
        self.mock_cursor = MagicMock()
        self.mock_conn.cursor.return_value = self.mock_cursor
        
        # Sample user ID for testing
        self.user_id = 1
        self.current_time = datetime.now()
    
    def test_record_login_attempts_success(self):
        """Test that record_login_attempts correctly updates failed attempts."""
        # Call the function
        record_login_attempts(self.mock_conn, self.user_id)
        
        # Assert that cursor.execute was called with correct parameters
        expected_query = "UPDATE Auth SET failed_attempts = failed_attempts+1, last_attempt = ? WHERE user_id = ?"
        self.mock_cursor.execute.assert_called_once()
        
        # Get the actual call arguments
        call_args = self.mock_cursor.execute.call_args[0]
        self.assertEqual(call_args[0], expected_query)
        self.assertEqual(call_args[1][1], self.user_id)
        self.assertIsInstance(call_args[1][0], datetime)
        
        # Assert that commit was called
        self.mock_conn.commit.assert_called_once()
    
    @patch('Auth_Services.get_conn')
    def test_reset_login_attempts_success(self, mock_get_conn):
        """Test that reset_login_attempts correctly resets failed attempts to 0."""
        # Setup mock
        mock_get_conn.return_value = self.mock_conn
        
        # Call the function
        reset_login_attempts(self.mock_conn, self.user_id)
        
        # Assert that cursor.execute was called with correct parameters
        expected_query = "UPDATE Auth SET failed_attempts = 0 WHERE user_id = ?"
        self.mock_cursor.execute.assert_called_once_with(expected_query, (self.user_id,))
        
        # Assert that commit was called
        self.mock_conn.commit.assert_called_once()
    
    def test_check_account_locked_not_locked(self):
        """Test that check_account_locked returns False when account is not locked."""
        # Setup mock to return user with fewer than max attempts
        self.mock_cursor.fetchone.return_value = (3, self.current_time.isoformat())
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result
        self.assertFalse(result)
        
        # Verify the query was called correctly
        expected_query = "SELECT failed_attempts, last_attempt FROM Auth WHERE user_id = ?"
        self.mock_cursor.execute.assert_called_once_with(expected_query, (self.user_id,))
    
    def test_check_account_locked_exactly_max_attempts_recent(self):
        """Test that account is locked when attempts equals MAX and last attempt was recent."""
        # Setup mock to return exactly max attempts with recent timestamp
        recent_time = (self.current_time - timedelta(minutes=5)).isoformat()
        self.mock_cursor.fetchone.return_value = (MAX_LOGIN_ATTEMPTS, recent_time)
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be True (still within lock period)
        self.assertTrue(result)
    
    def test_check_account_locked_exceeds_max_attempts_recent(self):
        """Test that account is locked when attempts exceed MAX and last attempt was recent."""
        # Setup mock to return more than max attempts with recent timestamp
        recent_time = (self.current_time - timedelta(minutes=5)).isoformat()
        self.mock_cursor.fetchone.return_value = (MAX_LOGIN_ATTEMPTS + 2, recent_time)
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be True
        self.assertTrue(result)
    
    def test_check_account_locked_exceeds_max_attempts_old(self):
        """Test that account is not locked when attempts exceed MAX but last attempt was old."""
        # Setup mock to return more than max attempts with old timestamp
        old_time = (self.current_time - LOCKED_TIME - timedelta(minutes=1)).isoformat()
        self.mock_cursor.fetchone.return_value = (MAX_LOGIN_ATTEMPTS + 2, old_time)
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be False (lock period expired)
        self.assertFalse(result)
    
    def test_check_account_locked_user_not_found(self):
        """Test that check_account_locked returns False when user doesn't exist."""
        # Setup mock to return None (user not found)
        self.mock_cursor.fetchone.return_value = None
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be False
        self.assertFalse(result)
        
        # Verify the query was still called
        expected_query = "SELECT failed_attempts, last_attempt FROM Auth WHERE user_id = ?"
        self.mock_cursor.execute.assert_called_once_with(expected_query, (self.user_id,))
    
    def test_check_account_locked_boundary_case_just_before_lock_expires(self):
        """Test account lock status just before lock period expires."""
        # Setup mock to return max attempts with timestamp just before lock expires
        almost_expired_time = (self.current_time - LOCKED_TIME + timedelta(seconds=1)).isoformat()
        self.mock_cursor.fetchone.return_value = (MAX_LOGIN_ATTEMPTS, almost_expired_time)
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be True (still locked)
        self.assertTrue(result)
    
    def test_check_account_locked_boundary_case_just_after_lock_expires(self):
        """Test account lock status just after lock period expires."""
        # Setup mock to return max attempts with timestamp just after lock expired
        expired_time = (self.current_time - LOCKED_TIME - timedelta(seconds=1)).isoformat()
        self.mock_cursor.fetchone.return_value = (MAX_LOGIN_ATTEMPTS, expired_time)
        
        # Call the function
        result = check_account_locked(self.mock_conn, self.user_id)
        
        # Assert the result should be False (lock expired)
        self.assertFalse(result)
    
    def test_record_login_attempts_with_none_timestamp(self):
        """Test record_login_attempts when last_attempt might be None."""
        # Call the function
        record_login_attempts(self.mock_conn, self.user_id)
        
        # Verify the call included a datetime object
        call_args = self.mock_cursor.execute.call_args[0]
        self.assertIsInstance(call_args[1][0], datetime)
    
    def test_reset_login_attempts_database_error(self):
        """Test reset_login_attempts handling of database errors."""
        # Setup mock to raise an exception when execute is called
        self.mock_cursor.execute.side_effect = sqlite3.Error("Database error")
        
        # Call the function and expect exception
        with self.assertRaises(sqlite3.Error):
            reset_login_attempts(self.mock_conn, self.user_id)
    
    def test_record_login_attempts_database_error(self):
        """Test record_login_attempts handling of database errors."""
        # Setup mock to raise an exception when execute is called
        self.mock_cursor.execute.side_effect = sqlite3.Error("Database error")
        
        # Call the function and expect exception
        with self.assertRaises(sqlite3.Error):
            record_login_attempts(self.mock_conn, self.user_id)


class TestAuthServicesIntegration(unittest.TestCase):
    """Integration tests that use a real in-memory database."""
    
    def setUp(self):
        """Set up an in-memory database for testing."""
        import sqlite3
        from database import create_database, get_conn
        
        # Create the database schema directly
        self.conn = sqlite3.connect(':memory:')
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
        
        # Create tables manually
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS Auth(
            auth_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            salt TEXT,
            failed_attempts INTEGER DEFAULT 0,
            last_attempt DATETIME,
            twofa_code TEXT,
            twofa_exp DateTime,
            FOREIGN KEY (user_id) REFERENCES Users(user_id)
        );''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS coins(
            coin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            coin_name TEXT,
            probability INTEGER
        );''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS user_coins(
            user_id INTEGER,
            coin_id INTEGER,
            quantity TINYINT,
            FOREIGN KEY(user_id) REFERENCES Users(user_id),
            FOREIGN KEY(coin_id) REFERENCES coins(coin_id)
        );''')
        
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS User_stats(
            user_id INTEGER PRIMARY KEY,
            flips INTEGER DEFAULT 0,
            coins INTEGER DEFAULT 0,
            score INTEGER DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES Users(user_id)
        );''')
        
        # Insert a test user
        self.cursor.execute('''
            INSERT INTO Users (username, email, password_hash)
            VALUES (?, ?, ?)
        ''', ('testuser', 'test@example.com', 'hashed_password'))
        self.user_id = self.cursor.lastrowid
        
        # Insert auth record for the user
        self.cursor.execute('''
            INSERT INTO Auth (user_id, salt, failed_attempts, last_attempt)
            VALUES (?, ?, ?, ?)
        ''', (self.user_id, 'testsalt', 0, None))
        self.conn.commit()
    
    def tearDown(self):
        """Clean up after tests."""
        self.conn.close()
    
    def test_integration_record_and_check_lock(self):
        """Test the full flow of recording attempts and checking lock status."""
        # Record multiple failed attempts
        for i in range(MAX_LOGIN_ATTEMPTS):
            record_login_attempts(self.conn, self.user_id)
        
        # Check if account is locked
        is_locked = check_account_locked(self.conn, self.user_id)
        self.assertTrue(is_locked)
        
        # Verify failed attempts count in database
        self.cursor.execute('SELECT failed_attempts FROM Auth WHERE user_id = ?', (self.user_id,))
        result = self.cursor.fetchone()
        self.assertEqual(result['failed_attempts'], MAX_LOGIN_ATTEMPTS)
    
    def test_integration_reset_attempts(self):
        """Test resetting login attempts."""
        # Record some failed attempts
        for i in range(3):
            record_login_attempts(self.conn, self.user_id)
        
        # Verify attempts were recorded
        self.cursor.execute('SELECT failed_attempts FROM Auth WHERE user_id = ?', (self.user_id,))
        result = self.cursor.fetchone()
        self.assertEqual(result['failed_attempts'], 3)
        
        # Reset attempts
        reset_login_attempts(self.conn, self.user_id)
        
        # Verify attempts were reset
        self.cursor.execute('SELECT failed_attempts FROM Auth WHERE user_id = ?', (self.user_id,))
        result = self.cursor.fetchone()
        self.assertEqual(result['failed_attempts'], 0)
    
    def test_integration_lock_expires(self):
        """Test that lock expires after the specified time."""
        # Record max attempts
        for i in range(MAX_LOGIN_ATTEMPTS):
            record_login_attempts(self.conn, self.user_id)
        
        # Manually set last_attempt to be outside lock period
        old_time = (datetime.now() - LOCKED_TIME - timedelta(minutes=1)).isoformat()
        self.cursor.execute(
            'UPDATE Auth SET last_attempt = ? WHERE user_id = ?',
            (old_time, self.user_id)
        )
        self.conn.commit()
        
        # Check if account is locked (should be false)
        is_locked = check_account_locked(self.conn, self.user_id)
        self.assertFalse(is_locked)


if __name__ == '__main__':
    unittest.main()