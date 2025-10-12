from flask import Flask, request, jsonify
from flask_cors import CORS
from database import Database
import pandas as pd
import os
import io  # Add this import
from werkzeug.utils import secure_filename
import tempfile
from pathlib import Path



# Initialize Flask app
app = Flask(__name__)

# Enable CORS for React frontend (running on different port)
CORS(app)

# Configure upload settings
UPLOAD_FOLDER = Path('uploads')
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB limit

# Create upload folder if it doesn't exist
UPLOAD_FOLDER.mkdir(exist_ok=True)

def allowed_file(filename):
    """Check if file has allowed extension"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_file_size(file):
    """Check if file size is within limit"""
    file.seek(0, os.SEEK_END)
    file_length = file.tell()
    file.seek(0)  # Reset file pointer
    return file_length <= MAX_FILE_SIZE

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

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload with custom starting row"""
    try:
        account_id = request.form.get('account_id')
        preview_rows = request.args.get('preview_rows', default=20, type=int)
        preview_rows = min(preview_rows, 100)
        preview_rows = max(preview_rows, 1)
        
        start_row = request.form.get('start_row', default=1, type=int)
        start_row = max(start_row, 1)  # Ensure at least 1
        
        # Validation
        if 'file' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No file provided'
            }), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400
        
        if not allowed_file(file.filename):
            return jsonify({
                'success': False,
                'error': 'Invalid file type. Only CSV and Excel files are allowed'
            }), 400
        
        file_content = file.read()
        
        if len(file_content) > MAX_FILE_SIZE:
            return jsonify({
                'success': False,
                'error': f'File too large. Maximum size is {MAX_FILE_SIZE / 1024 / 1024}MB'
            }), 400
        
        filename = secure_filename(file.filename)
        file_ext = filename.rsplit('.', 1)[1].lower()
        
        try:
            file_stream = io.BytesIO(file_content)
            
            df = None
            file_type = None
            
            if file_ext == 'csv':
                try:
                    file_stream.seek(0)
                    # Read CSV without headers first
                    # start_row is 1-indexed, so subtract 1 to get 0-indexed skiprows
                    skip_rows = start_row - 1
                    
                    df = pd.read_csv(
                        file_stream, 
                        encoding='utf-8',
                        header=0,  # Use first row after skip as headers
                        skiprows=skip_rows if skip_rows > 0 else None
                    )
                    file_type = 'csv'
                except UnicodeDecodeError:
                    file_stream.seek(0)
                    skip_rows = start_row - 1
                    df = pd.read_csv(
                        file_stream, 
                        encoding='latin1',
                        header=0,
                        skiprows=skip_rows if skip_rows > 0 else None
                    )
                    file_type = 'csv'
            
            elif file_ext in ['xlsx', 'xls']:
                file_stream.seek(0)
                try:
                    skip_rows = start_row - 1
                    
                    if file_ext == 'xlsx':
                        df = pd.read_excel(
                            file_stream, 
                            engine='openpyxl',
                            header=0,
                            skiprows=skip_rows if skip_rows > 0 else None
                        )
                    else:
                        try:
                            df = pd.read_excel(
                                file_stream, 
                                engine='xlrd',
                                header=0,
                                skiprows=skip_rows if skip_rows > 0 else None
                            )
                        except:
                            file_stream.seek(0)
                            df = pd.read_excel(
                                file_stream, 
                                engine='openpyxl',
                                header=0,
                                skiprows=skip_rows if skip_rows > 0 else None
                            )
                    file_type = 'excel'
                except Exception as excel_error:
                    try:
                        file_stream.seek(0)
                        text_content = file_content.decode('utf-8')
                        if ',' in text_content or '\t' in text_content:
                            file_stream.seek(0)
                            skip_rows = start_row - 1
                            df = pd.read_csv(
                                file_stream, 
                                header=0,
                                skiprows=skip_rows if skip_rows > 0 else None
                            )
                            file_type = 'csv'
                    except:
                        return jsonify({
                            'success': False,
                            'error': f'Failed to read Excel file: {str(excel_error)}'
                        }), 400
            
            if df is None:
                return jsonify({
                    'success': False,
                    'error': 'Failed to read file'
                }), 400
            
            if df.empty:
                return jsonify({
                    'success': False,
                    'error': 'File is empty or contains no data'
                }), 400
            
            if len(df) > 10000:
                return jsonify({
                    'success': False,
                    'error': f'File too large. Maximum 10,000 rows allowed (found {len(df)} rows)'
                }), 400
            
            # Clean dataframe
            df = df.where(pd.notnull(df), None)
            df.columns = df.columns.astype(str)
            
            # Save to database
            database = get_db()
            upload_id = database.save_upload(filename, file_type, df)
            
            # Prepare preview
            preview_df = df.head(preview_rows).copy()
            preview_records = []
            
            for _, row in preview_df.iterrows():
                record = {}
                for col in preview_df.columns:
                    value = row[col]
                    if pd.isna(value) or value is None:
                        record[col] = None
                    elif isinstance(value, (pd.Timestamp, pd.DatetimeTZDtype)):
                        record[col] = str(value)
                    elif isinstance(value, (int, float, str, bool)):
                        record[col] = value
                    else:
                        record[col] = str(value)
                preview_records.append(record)
            
            preview_data = {
                'id': upload_id,
                'filename': filename,
                'file_type': file_type,
                'rows': len(df),
                'columns': df.columns.tolist(),
                'preview': preview_records
            }
            
            return jsonify({
                'success': True,
                'message': f'File uploaded successfully: {len(df)} rows, {len(df.columns)} columns',
                'data': preview_data
            }), 200
            
        except Exception as e:
            print(f"Error processing file: {str(e)}")
            return jsonify({
                'success': False,
                'error': f'Error processing file: {str(e)}'
            }), 500
        
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return jsonify({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }), 500

@app.route('/api/uploads', methods=['GET'])
def get_uploads():
    """Get list of recent uploads"""
    try:
        database = get_db()
        uploads = database.get_recent_uploads()
        
        return jsonify({
            'success': True,
            'uploads': uploads
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/uploads/<int:upload_id>', methods=['GET'])
def get_upload_details(upload_id):
    """Get specific upload data"""
    try:
        database = get_db()
        upload_data = database.get_upload_data(upload_id)
        
        if not upload_data:
            return jsonify({
                'success': False,
                'error': 'Upload not found'
            }), 404
        
        return jsonify({
            'success': True,
            'data': upload_data
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/uploads/<int:upload_id>', methods=['DELETE'])
def delete_upload(upload_id):
    """Delete an upload"""
    try:
        database = get_db()
        conn = database.get_connection()
        cursor = conn.cursor()
        
        # Delete upload (cascade will delete data)
        cursor.execute('DELETE FROM uploads WHERE id = ?', (upload_id,))
        deleted = cursor.rowcount
        
        conn.commit()
        conn.close()
        
        if deleted:
            return jsonify({
                'success': True,
                'message': 'Upload deleted successfully'
            }), 200
        else:
            return jsonify({
                'success': False,
                'error': 'Upload not found'
            }), 404
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
    
# Get all accounts
@app.route('/api/accounts', methods=['GET'])
def get_accounts():
    database = get_db()
    accounts = database.get_accounts()
    return jsonify({'accounts': accounts})

# Create new account
@app.route('/api/accounts', methods=['POST'])
def create_account():
    data = request.json
    name = data.get('name')
    account_type = data.get('account_type')
    
    if not name:
        return jsonify({'error': 'Account name is required'}), 400
    
    database = get_db()
    account_id = database.add_account(name, account_type)
    account = {
        'id': account_id,
        'name': name,
        'account_type': account_type
    }
    
    return jsonify({'account': account}), 201

# --- RUN SERVER ---

if __name__ == '__main__':
    # Initialize database on startup
    get_db()
    print("🚀 Starting Flask server on http://localhost:5000")
    app.run(debug=True, port=5000)