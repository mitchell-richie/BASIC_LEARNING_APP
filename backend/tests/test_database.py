import pytest
import tempfile
import os
from pathlib import Path
import sys
import json
import pandas as pd
import numpy as np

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
        os.close(temp_fd)  # Close the file descriptor
        
        # Create database instance
        db = Database(temp_path)
        
        yield db
        
        # Cleanup - close all connections first
        try:
            # Force close any remaining connections
            import gc
            gc.collect()
            # Try to delete the file
            os.unlink(temp_path)
        except PermissionError:
            # If permission denied, try again
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except:
                pass  # Ignore if cleanup fails
    
    # ==================== MESSAGE TESTS ====================
    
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
    
    def test_init_creates_uploads_tables(self, db):
        """Test that initialization creates the uploads tables"""
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Check uploads table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='uploads'
        """)
        uploads_table = cursor.fetchone()
        
        # Check upload_data table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='upload_data'
        """)
        upload_data_table = cursor.fetchone()
        
        conn.close()
        
        assert uploads_table is not None
        assert uploads_table['name'] == 'uploads'
        assert upload_data_table is not None
        assert upload_data_table['name'] == 'upload_data'
    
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
    
    # ==================== UPLOAD TESTS ====================
    
    def test_save_upload_csv(self, db):
        """Test saving a CSV upload"""
        # Create test dataframe
        df = pd.DataFrame({
            'name': ['Alice', 'Bob', 'Charlie'],
            'age': [25, 30, 35],
            'city': ['New York', 'Los Angeles', 'Chicago']
        })
        
        # Save upload
        upload_id = db.save_upload('test.csv', 'csv', df)
        
        assert upload_id is not None
        assert upload_id > 0
    
    def test_save_upload_excel(self, db):
        """Test saving an Excel upload"""
        # Create test dataframe
        df = pd.DataFrame({
            'product': ['Laptop', 'Mouse', 'Keyboard'],
            'price': [999.99, 29.99, 79.99],
            'stock': [5, 50, 25]
        })
        
        # Save upload
        upload_id = db.save_upload('test.xlsx', 'xlsx', df)
        
        assert upload_id is not None
        assert upload_id > 0
    
    def test_save_upload_with_nan_values(self, db):
        """Test saving upload with NaN values"""
        # Create dataframe with NaN values
        df = pd.DataFrame({
            'name': ['Alice', 'Bob', None],
            'age': [25, np.nan, 35],
            'salary': [50000.0, 60000.0, np.nan]
        })
        
        # Save upload - should not raise error
        upload_id = db.save_upload('test_nan.csv', 'csv', df)
        
        assert upload_id is not None
        
        # Verify data was saved correctly
        upload_data = db.get_upload_data(upload_id)
        assert upload_data is not None
        assert len(upload_data['data']) == 3
        # Check that NaN was converted to None
        assert upload_data['data'][0]['name'] == 'Alice'
        assert upload_data['data'][1]['age'] is None
        assert upload_data['data'][2]['salary'] is None
    
    def test_save_upload_with_various_types(self, db):
        """Test saving upload with various data types"""
        # Create dataframe with different types
        df = pd.DataFrame({
            'string_col': ['a', 'b', 'c'],
            'int_col': [1, 2, 3],
            'float_col': [1.5, 2.5, 3.5],
            'bool_col': [True, False, True],
            'date_col': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        
        upload_id = db.save_upload('test_types.csv', 'csv', df)
        
        assert upload_id is not None
        
        # Verify data was saved
        upload_data = db.get_upload_data(upload_id)
        assert upload_data is not None
        assert len(upload_data['data']) == 3
        
        # Check first row
        first_row = upload_data['data'][0]
        assert first_row['string_col'] == 'a'
        assert first_row['int_col'] == 1
        assert first_row['float_col'] == 1.5
        assert first_row['bool_col'] == True
        assert '2024-01-01' in first_row['date_col']
    
    def test_get_recent_uploads_empty(self, db):
        """Test getting uploads when none exist"""
        uploads = db.get_recent_uploads()
        
        assert uploads == []
        assert isinstance(uploads, list)
    
    def test_get_recent_uploads(self, db):
        """Test getting recent uploads"""
        # Create test dataframes and save them - use explicit Python types
        df1 = pd.DataFrame({'col1': [int(1), int(2), int(3)]})
        df2 = pd.DataFrame({'col2': ['a', 'b']})
        df3 = pd.DataFrame({'col3': [1.1, 2.2, 3.3, 4.4]})
        
        id1 = db.save_upload('file1.csv', 'csv', df1)
        id2 = db.save_upload('file2.csv', 'csv', df2)
        id3 = db.save_upload('file3.csv', 'csv', df3)
        
        # Get recent uploads
        uploads = db.get_recent_uploads(limit=10)
        
        assert len(uploads) == 3
        # Should be ordered by newest first (by id DESC, since id is auto-increment)
        assert uploads[0]['id'] == id3
        assert uploads[0]['filename'] == 'file3.csv'
        assert uploads[0]['file_type'] == 'csv'
        assert uploads[0]['row_count'] == 4
        assert uploads[0]['column_count'] == 1
        
        assert uploads[1]['id'] == id2
        assert uploads[1]['filename'] == 'file2.csv'
        
        assert uploads[2]['id'] == id1
        assert uploads[2]['filename'] == 'file1.csv'
    
    def test_get_recent_uploads_with_limit(self, db):
        """Test getting recent uploads with limit"""
        # Create 5 test uploads - convert to Python ints
        upload_ids = []
        for i in range(5):
            df = pd.DataFrame({f'col{i}': [int(j) for j in range(i+1)]})
            upload_id = db.save_upload(f'file{i}.csv', 'csv', df)
            upload_ids.append(upload_id)
        
        # Get only 2 most recent
        uploads = db.get_recent_uploads(limit=2)
        
        assert len(uploads) == 2
        # Should be newest first (highest ids)
        assert uploads[0]['id'] == upload_ids[4]
        assert uploads[0]['filename'] == 'file4.csv'
        assert uploads[1]['id'] == upload_ids[3]
        assert uploads[1]['filename'] == 'file3.csv'
    
    def test_get_upload_data(self, db):
        """Test retrieving data from a specific upload"""
        # Create and save test data
        df = pd.DataFrame({
            'name': ['Alice', 'Bob'],
            'age': [25, 30]
        })
        
        upload_id = db.save_upload('test.csv', 'csv', df)
        
        # Retrieve the data
        upload_data = db.get_upload_data(upload_id)
        
        assert upload_data is not None
        assert upload_data['filename'] == 'test.csv'
        assert upload_data['file_type'] == 'csv'
        assert upload_data['row_count'] == 2
        assert upload_data['column_count'] == 2
        assert upload_data['columns'] == ['name', 'age']
        
        # Check the data rows
        assert len(upload_data['data']) == 2
        assert upload_data['data'][0]['name'] == 'Alice'
        assert upload_data['data'][0]['age'] == 25
        assert upload_data['data'][1]['name'] == 'Bob'
        assert upload_data['data'][1]['age'] == 30
    
    def test_get_upload_data_nonexistent(self, db):
        """Test getting data for non-existent upload"""
        upload_data = db.get_upload_data(999)
        
        assert upload_data is None
    
    def test_get_upload_data_with_complex_json(self, db):
        """Test retrieving upload data with complex JSON structures"""
        # Create dataframe with various data types
        df = pd.DataFrame({
            'id': [1, 2, 3],
            'value': [100.5, 200.75, 300.25],
            'active': [True, False, True],
            'tags': [None, 'tag1', 'tag2']
        })
        
        upload_id = db.save_upload('complex.csv', 'csv', df)
        
        upload_data = db.get_upload_data(upload_id)
        
        assert upload_data is not None
        assert len(upload_data['data']) == 3
        
        # Verify JSON serialization worked correctly
        row0 = upload_data['data'][0]
        assert row0['id'] == 1
        assert row0['value'] == 100.5
        assert row0['active'] == True
        assert row0['tags'] is None
    
    def test_save_and_retrieve_large_dataset(self, db):
        """Test saving and retrieving a larger dataset"""
        # Create a larger dataframe - use explicit Python types for integers
        data = {
            'id': [int(i) for i in range(100)],
            'value': list(np.random.rand(100)),
            'category': list(np.random.choice(['A', 'B', 'C'], 100))
        }
        df = pd.DataFrame(data)
        
        upload_id = db.save_upload('large.csv', 'csv', df)
        
        assert upload_id is not None
        
        # Retrieve and verify
        upload_data = db.get_upload_data(upload_id)
        
        assert upload_data is not None
        assert upload_data['row_count'] == 100
        assert len(upload_data['data']) == 100
        assert upload_data['data'][0]['id'] == 0
        assert upload_data['data'][99]['id'] == 99
    
    def test_uploads_cascade_delete(self, db):
        """Test that deleting upload cascades to upload_data"""
        # Create test data - use explicit Python types
        df = pd.DataFrame({'col': [int(1), int(2), int(3)]})
        upload_id = db.save_upload('test.csv', 'csv', df)
        
        # Verify data exists
        conn = db.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) as count FROM upload_data WHERE upload_id = ?', (upload_id,))
        count_before = cursor.fetchone()['count']
        assert count_before == 3
        
        # Delete the upload - cascade delete should work now that foreign keys are enabled
        cursor.execute('DELETE FROM uploads WHERE id = ?', (upload_id,))
        conn.commit()
        
        # Verify cascade delete worked - upload_data rows should be deleted too
        cursor.execute('SELECT COUNT(*) as count FROM upload_data WHERE upload_id = ?', (upload_id,))
        count_after = cursor.fetchone()['count']
        conn.close()
        
        assert count_after == 0