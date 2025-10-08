import pytest
import json
import sys
from pathlib import Path
import tempfile
import os
import io
import pandas as pd
import numpy as np

sys.path.append(str(Path(__file__).parent.parent))

from app import app
from database import Database

class TestAPI:
    """Test Flask API endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client with isolated database"""
        # Create temp database file
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        os.close(temp_fd)  # Close the file descriptor
        
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['DATABASE'] = temp_path
        
        # Reset global db to None to force re-initialization
        import app as app_module
        app_module.db = None
        
        with app.test_client() as client:
            yield client
        
        # Cleanup
        try:
            os.unlink(temp_path)
        except:
            pass  # File might already be deleted
    
    # ==================== MESSAGE TESTS ====================
    
    def test_health_check(self, client):
        """Test health endpoint"""
        response = client.get('/api/health')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['status'] == 'healthy'
    
    def test_get_messages_empty(self, client):
        """Test getting messages when none exist"""
        response = client.get('/api/messages')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['messages'] == []
    
    def test_add_message_valid(self, client):
        """Test adding a valid message"""
        response = client.post('/api/messages',
            json={'text': 'Test message'},
            content_type='application/json'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 201
        assert data['success'] == True
        assert 'id' in data
    
    def test_add_message_empty(self, client):
        """Test adding empty message - should fail"""
        response = client.post('/api/messages',
            json={'text': ''},
            content_type='application/json'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert 'empty' in data['error'].lower()
    
    def test_add_message_no_text(self, client):
        """Test adding message without text field"""
        response = client.post('/api/messages',
            json={'wrong_field': 'test'},
            content_type='application/json'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
    
    def test_delete_message(self, client):
        """Test deleting a message"""
        # First add a message
        add_response = client.post('/api/messages',
            json={'text': 'To delete'},
            content_type='application/json'
        )
        message_id = json.loads(add_response.data)['id']
        
        # Now delete it
        response = client.delete(f'/api/messages/{message_id}')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
    
    def test_delete_nonexistent_message(self, client):
        """Test deleting message that doesn't exist"""
        response = client.delete('/api/messages/999')
        data = json.loads(response.data)
        
        assert response.status_code == 404
        assert data['success'] == False
    
    def test_full_workflow(self, client):
        """Test complete workflow: add, get, delete"""
        # Add multiple messages
        client.post('/api/messages', json={'text': 'First'})
        client.post('/api/messages', json={'text': 'Second'})
        
        # Get all messages
        get_response = client.get('/api/messages')
        messages = json.loads(get_response.data)['messages']
        
        assert len(messages) == 2
        
        # Delete first message (which is 'Second' due to DESC order)
        first_id = messages[0]['id']
        client.delete(f'/api/messages/{first_id}')
        
        # Verify only one remains
        get_response = client.get('/api/messages')
        messages = json.loads(get_response.data)['messages']
        
        assert len(messages) == 1
    
    # ==================== FILE UPLOAD TESTS ====================
    
    def test_upload_no_file(self, client):
        """Test upload without providing file"""
        response = client.post('/api/upload')
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert 'no file' in data['error'].lower()
    
    def test_upload_empty_filename(self, client):
        """Test upload with empty filename"""
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(b'test'), '')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
    
    def test_upload_invalid_extension(self, client):
        """Test upload with invalid file type"""
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(b'test'), 'test.txt')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert 'invalid' in data['error'].lower()
    
    def test_upload_valid_csv(self, client):
        """Test uploading valid CSV file"""
        # Create a test CSV
        csv_data = "name,age,city\nAlice,25,NYC\nBob,30,LA\n"
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'test.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert 'id' in data['data']
        assert data['data']['filename'] == 'test.csv'
        assert data['data']['file_type'] == 'csv'
        assert data['data']['rows'] == 2
        assert data['data']['columns'] == ['name', 'age', 'city']
        assert len(data['data']['preview']) == 2
    
    def test_upload_valid_excel(self, client):
        """Test uploading valid Excel (.xlsx) file"""
        # Create a test Excel file in memory
        df = pd.DataFrame({
            'product': ['Laptop', 'Mouse'],
            'price': [999.99, 29.99]
        })
        
        excel_buffer = io.BytesIO()
        df.to_excel(excel_buffer, index=False, engine='openpyxl')
        excel_buffer.seek(0)
        
        response = client.post('/api/upload',
            data={'file': (excel_buffer, 'test.xlsx')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['data']['file_type'] == 'excel'
        assert data['data']['rows'] == 2
        assert 'product' in data['data']['columns']
        assert 'price' in data['data']['columns']
    
    def test_upload_empty_csv(self, client):
        """Test uploading empty CSV file"""
        csv_data = "name,age\n"  # Header only, no data
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'empty.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert 'empty' in data['error'].lower()
    
    def test_upload_file_too_large(self, client):
        """Test uploading file exceeding size limit"""
        # Create data larger than MAX_FILE_SIZE (10MB)
        large_data = b'x' * (11 * 1024 * 1024)
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(large_data), 'large.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert 'too large' in data['error'].lower()
    
    def test_upload_csv_with_special_characters(self, client):
        """Test uploading CSV with special characters"""
        csv_data = "name,description\nProduct A,\"Contains, comma\"\nProduct B,\"Contains \"\" quote\"\n"
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'special.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['data']['rows'] == 2
    
    def test_upload_csv_with_nan_values(self, client):
        """Test uploading CSV with missing/NaN values"""
        csv_data = "name,age,salary\nAlice,25,50000\nBob,,60000\nCharlie,35,\n"
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'nan.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['data']['rows'] == 3
        # Check that preview shows None for NaN values
        assert data['data']['preview'][1]['age'] is None
        assert data['data']['preview'][2]['salary'] is None
    
    def test_upload_csv_with_different_encoding(self, client):
        """Test uploading CSV with latin1 encoding"""
        # Create CSV with latin1 characters
        csv_data = "name,city\nAlice,São Paulo\nBob,Montréal\n"
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode('latin1')), 'latin1.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
    
    def test_upload_many_rows_exceeds_limit(self, client):
        """Test uploading CSV with more than 10,000 rows"""
        # Create CSV with 10,001 rows
        rows = ['id,value'] + [f'{i},{i*2}' for i in range(10001)]
        csv_data = '\n'.join(rows)
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'many_rows.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 400
        assert data['success'] == False
        assert '10,000' in data['error']
    
    def test_upload_preview_limited_to_20_rows(self, client):
        """Test that preview only shows first 20 rows"""
        # Create CSV with 50 rows to demonstrate limitation
        rows = ['id,name'] + [f'{i},Name{i}' for i in range(50)]
        csv_data = '\n'.join(rows)
        
        response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'preview_test.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['data']['rows'] == 50  # Total rows
        assert len(data['data']['preview']) == 20  # Preview limited to 20

    def test_upload_preview_with_custom_rows_parameter(self, client):
        """Test that preview_rows query parameter is respected"""
        # Create CSV with 100 rows
        rows = ['id,name'] + [f'{i},Name{i}' for i in range(100)]
        csv_data = '\n'.join(rows)
        
        # Request 25 rows in preview
        response = client.post('/api/upload?preview_rows=25',
            data={'file': (io.BytesIO(csv_data.encode()), 'preview_test.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['data']['rows'] == 100
        assert len(data['data']['preview']) == 25

    def test_upload_preview_parameter_capped_at_max(self, client):
        """Test that preview_rows parameter has a maximum limit"""
        # Create CSV with 1000 rows
        rows = ['id,name'] + [f'{i},Name{i}' for i in range(1000)]
        csv_data = '\n'.join(rows)
        
        # Request 500 rows (should be capped)
        response = client.post('/api/upload?preview_rows=500',
            data={'file': (io.BytesIO(csv_data.encode()), 'preview_test.csv')},
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['data']['rows'] == 1000
        assert len(data['data']['preview']) <= 100  # Should be capped at max (100)
    
    # ==================== GET UPLOADS TESTS ====================
    
    def test_get_uploads_empty(self, client):
        """Test getting uploads when none exist"""
        response = client.get('/api/uploads')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['uploads'] == []
    
    def test_get_uploads_multiple(self, client):
        """Test getting multiple uploads"""
        # Upload two files
        csv1 = "name,age\nAlice,25\n"
        csv2 = "product,price\nLaptop,999\n"
        
        client.post('/api/upload',
            data={'file': (io.BytesIO(csv1.encode()), 'file1.csv')},
            content_type='multipart/form-data'
        )
        client.post('/api/upload',
            data={'file': (io.BytesIO(csv2.encode()), 'file2.csv')},
            content_type='multipart/form-data'
        )
        
        # Get uploads
        response = client.get('/api/uploads')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert len(data['uploads']) == 2
        # Should be ordered by newest first (id DESC)
        assert data['uploads'][0]['filename'] == 'file2.csv'
        assert data['uploads'][1]['filename'] == 'file1.csv'
    
    # ==================== GET UPLOAD DETAILS TESTS ====================
    
    def test_get_upload_details(self, client):
        """Test retrieving specific upload data"""
        # Upload a file
        csv_data = "name,age,city\nAlice,25,NYC\nBob,30,LA\n"
        upload_response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'test.csv')},
            content_type='multipart/form-data'
        )
        upload_id = json.loads(upload_response.data)['data']['id']
        
        # Get details
        response = client.get(f'/api/uploads/{upload_id}')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        assert data['data']['id'] == upload_id
        assert data['data']['filename'] == 'test.csv'
        assert data['data']['row_count'] == 2
        assert len(data['data']['data']) == 2
    
    def test_get_upload_details_nonexistent(self, client):
        """Test getting details for non-existent upload"""
        response = client.get('/api/uploads/999')
        data = json.loads(response.data)
        
        assert response.status_code == 404
        assert data['success'] == False
        assert 'not found' in data['error'].lower()
    
    # ==================== DELETE UPLOAD TESTS ====================
    
    def test_delete_upload(self, client):
        """Test deleting an upload"""
        # Upload a file
        csv_data = "name,age\nAlice,25\n"
        upload_response = client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'test.csv')},
            content_type='multipart/form-data'
        )
        upload_id = json.loads(upload_response.data)['data']['id']
        
        # Verify it exists
        get_response = client.get(f'/api/uploads/{upload_id}')
        assert get_response.status_code == 200
        
        # Delete it
        response = client.delete(f'/api/uploads/{upload_id}')
        data = json.loads(response.data)
        
        assert response.status_code == 200
        assert data['success'] == True
        
        # Verify it's gone
        get_response = client.get(f'/api/uploads/{upload_id}')
        assert get_response.status_code == 404
    
    def test_delete_nonexistent_upload(self, client):
        """Test deleting upload that doesn't exist"""
        response = client.delete('/api/uploads/999')
        data = json.loads(response.data)
        
        assert response.status_code == 404
        assert data['success'] == False
    
    # ==================== INTEGRATION TESTS ====================
    
    def test_upload_and_retrieve_workflow(self, client):
        """Test complete upload and retrieval workflow"""
        # Create and upload file
        df = pd.DataFrame({
            'id': [1, 2, 3],
            'name': ['Alice', 'Bob', 'Charlie'],
            'score': [95.5, 87.3, 92.1]
        })
        
        excel_buffer = io.BytesIO()
        df.to_excel(excel_buffer, index=False, engine='openpyxl')
        excel_buffer.seek(0)
        
        # Upload
        upload_response = client.post('/api/upload',
            data={'file': (excel_buffer, 'scores.xlsx')},
            content_type='multipart/form-data'
        )
        upload_data = json.loads(upload_response.data)
        upload_id = upload_data['data']['id']
        
        assert upload_response.status_code == 200
        
        # Get from uploads list
        list_response = client.get('/api/uploads')
        uploads = json.loads(list_response.data)['uploads']
        assert len(uploads) > 0
        assert uploads[0]['id'] == upload_id
        
        # Get full details
        details_response = client.get(f'/api/uploads/{upload_id}')
        details = json.loads(details_response.data)['data']
        
        assert details['row_count'] == 3
        assert len(details['columns']) == 3
        assert len(details['data']) == 3
        
        # Delete
        delete_response = client.delete(f'/api/uploads/{upload_id}')
        assert delete_response.status_code == 200
        
        # Verify deleted
        verify_response = client.get(f'/api/uploads/{upload_id}')
        assert verify_response.status_code == 404
    
    def test_messages_and_uploads_separate(self, client):
        """Test that messages and uploads are separate"""
        # Add messages
        client.post('/api/messages', json={'text': 'Test message'})
        
        # Upload file
        csv_data = "name,age\nAlice,25\n"
        client.post('/api/upload',
            data={'file': (io.BytesIO(csv_data.encode()), 'test.csv')},
            content_type='multipart/form-data'
        )
        
        # Get messages
        msg_response = client.get('/api/messages')
        messages = json.loads(msg_response.data)['messages']
        
        # Get uploads
        up_response = client.get('/api/uploads')
        uploads = json.loads(up_response.data)['uploads']
        
        assert len(messages) == 1
        assert len(uploads) == 1

    def test_upload_uses_first_imported_row_as_headers(self, client):
        """Test that first imported row becomes column headers"""
        csv_data = "Description,Value,Notes\nSome metadata,100,Important\nName,Age,City\nAlice,25,NYC\nBob,30,LA\n"
        
        response = client.post('/api/upload',
            data={
                'file': (io.BytesIO(csv_data.encode()), 'test.csv'),
                'start_row': '1'
            },
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        # First row should become headers
        assert data['data']['columns'] == ['Description', 'Value', 'Notes']
        # Should have 4 remaining rows
        assert data['data']['rows'] == 4

    def test_upload_skip_rows_and_use_new_headers(self, client):
        """Test that skipped rows are removed and next row becomes headers"""
        csv_data = "Description,Value,Notes\nSome metadata,100,Important\nName,Age,City\nAlice,25,NYC\nBob,30,LA\n"
        
        # start_row=3 means skip rows 1-2, use row 3 as headers
        response = client.post('/api/upload',
            data={
                'file': (io.BytesIO(csv_data.encode()), 'test.csv'),
                'start_row': '3'
            },
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        # Row 3 should become headers
        assert data['data']['columns'] == ['Name', 'Age', 'City']
        # Should have 2 data rows (rows 4-5)
        assert data['data']['rows'] == 2
        # First data row should be Alice
        assert data['data']['preview'][0]['Name'] == 'Alice'

    def test_upload_start_row_4_uses_numeric_headers(self, client):
        """Test that row 4 (with numeric values) becomes headers"""
        csv_data = "Description,Value,Notes\nRow 2 data\nRow 3 data\nAlice,25,NYC\nBob,30,LA\nCharlie,35,Chicago\n"
        
        # start_row=4 means rows 1-3 are skipped, row 4 becomes headers
        response = client.post('/api/upload',
            data={
                'file': (io.BytesIO(csv_data.encode()), 'test.csv'),
                'start_row': '4'
            },
            content_type='multipart/form-data'
        )
        data = json.loads(response.data)
        
        assert response.status_code == 200
        # Row 4 becomes headers (Alice, 25, NYC)
        assert data['data']['columns'] == ['Alice', '25', 'NYC']
        # Should have 2 data rows
        assert data['data']['rows'] == 2