import pytest
import tempfile
import os
from pathlib import Path
import sys

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from database import Database

class TestDatabase:
    """Test database operations"""
    
    @pytest.fixture
    def db(self):
        """Create a temporary database for testing"""
        # Create temp file
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        
        # Create database instance
        db = Database(temp_path)
        
        yield db
        
        # Cleanup
        os.close(temp_fd)
        os.unlink(temp_path)
    
    def test_init_creates_table(self, db):
        """Test that initialization creates the messages table"""
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Check table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='messages'
        """)
        
        result = cursor.fetchone()
        conn.close()
        
        assert result is not None
        assert result['name'] == 'messages'
    
    def test_add_message(self, db):
        """Test adding a message"""
        # Add message
        message_id = db.add_message("Test message")
        
        assert message_id is not None
        assert message_id > 0
        
        # Verify it was saved
        messages = db.get_all_messages()
        assert len(messages) == 1
        assert messages[0]['text'] == "Test message"
        assert messages[0]['id'] == message_id
    
    def test_add_empty_message(self, db):
        """Test that empty messages can be handled"""
        # This should work (database allows it)
        message_id = db.add_message("")
        assert message_id is not None
    
    def test_get_all_messages_empty(self, db):
        """Test getting messages when database is empty"""
        messages = db.get_all_messages()
        
        assert messages == []
        assert isinstance(messages, list)
    
    def test_get_all_messages_multiple(self, db):
        """Test getting multiple messages"""
        # Add multiple messages
        db.add_message("First")
        db.add_message("Second")
        db.add_message("Third")
        
        messages = db.get_all_messages()
        
        assert len(messages) == 3
        # Should be ordered by newest first
        assert messages[0]['text'] == "Third"
        assert messages[1]['text'] == "Second"
        assert messages[2]['text'] == "First"
    
    def test_delete_message(self, db):
        """Test deleting a message"""
        # Add a message
        message_id = db.add_message("To be deleted")
        
        # Delete it
        deleted = db.delete_message(message_id)
        
        assert deleted == True
        
        # Verify it's gone
        messages = db.get_all_messages()
        assert len(messages) == 0
    
    def test_delete_nonexistent_message(self, db):
        """Test deleting a message that doesn't exist"""
        deleted = db.delete_message(999)
        
        assert deleted == False