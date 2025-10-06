import pytest
import json
import sys
from pathlib import Path
import tempfile
import os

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