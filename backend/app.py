from flask import Flask, request, jsonify
from flask_cors import CORS
from database import Database

# Initialize Flask app
app = Flask(__name__)

# Enable CORS for React frontend (running on different port)
CORS(app)

# Initialize database - use test database if configured
db = None

def get_db():
    """Get database instance"""
    global db
    if db is None:
        db_path = app.config.get('DATABASE', 'data.db')
        db = Database(db_path)
    return db

# --- API ROUTES ---

@app.route('/api/messages', methods=['GET'])
def get_messages():
    """Get all messages"""
    try:
        database = get_db()
        messages = database.get_all_messages()
        return jsonify({
            'success': True,
            'messages': messages
        }), 200
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/messages', methods=['POST'])
def add_message():
    """Add a new message"""
    try:
        data = request.get_json()
        
        # Validate input
        if not data or 'text' not in data:
            return jsonify({
                'success': False,
                'error': 'Text field is required'
            }), 400
        
        text = data['text'].strip()
        
        if not text:
            return jsonify({
                'success': False,
                'error': 'Text cannot be empty'
            }), 400
        
        # Add to database
        database = get_db()
        message_id = database.add_message(text)
        
        return jsonify({
            'success': True,
            'message': 'Message added successfully',
            'id': message_id
        }), 201
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/messages/<int:message_id>', methods=['DELETE'])
def delete_message(message_id):
    """Delete a message"""
    try:
        database = get_db()
        deleted = database.delete_message(message_id)
        
        if deleted:
            return jsonify({
                'success': True,
                'message': 'Message deleted successfully'
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': 'Message not found'
            }), 404
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'message': 'Backend is running'
    }), 200

# --- RUN SERVER ---

if __name__ == '__main__':
    # Initialize database on startup
    get_db()
    print("🚀 Starting Flask server on http://localhost:5000")
    app.run(debug=True, port=5000)