import sqlite3
from datetime import datetime
from pathlib import Path

class Database:
    def __init__(self, db_path="data.db"):
        """Initialize database connection"""
        self.db_path = db_path
        self.init_db()
    
    def get_connection(self):
        """Create a database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Return rows as dictionaries
        return conn
    
    def init_db(self):
        """Create the messages table if it doesn't exist"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✓ Database initialized")
    
    def add_message(self, text):
        """Insert a new message"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO messages (text, created_at) VALUES (?, CURRENT_TIMESTAMP)',
            (text,)
        )
        
        conn.commit()
        message_id = cursor.lastrowid
        conn.close()
        
        return message_id
    
    def get_all_messages(self):
        """Retrieve all messages"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Fixed: ORDER BY id DESC to ensure newest first
        cursor.execute(
            'SELECT id, text, created_at FROM messages ORDER BY id DESC'
        )
        
        messages = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return messages
    
    def delete_message(self, message_id):
        """Delete a message by ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM messages WHERE id = ?', (message_id,))
        
        conn.commit()
        deleted = cursor.rowcount
        conn.close()
        
        return deleted > 0