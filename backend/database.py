import sqlite3
from datetime import datetime
from typing import Optional, Union, Dict
from pathlib import Path
import json
import pandas as pd
import numpy as np

class Database:
    def __init__(self, db_path: Union[Path, str] = "data.db"):
        """Initialize database connection"""
        self.db_path = db_path
        self.init_db()
    
    def get_connection(self):
        """Create a database connection"""
        conn = sqlite3.connect(self.db_path)
        self.connection = conn
        self.cursor = self.connection.cursor()
        self.connection.row_factory = sqlite3.Row  # Return rows as dictionaries
        # Enable foreign keys for cascade delete to work
        self.connection.execute('PRAGMA foreign_keys = ON')
        return self.connection
    
    def create_uploads_table(self):
        """Create table for storing uploaded file info"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                row_count INTEGER,
                column_count INTEGER,
                columns TEXT,  -- JSON array of column names
                upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS upload_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                upload_id INTEGER NOT NULL,
                row_data TEXT NOT NULL,  -- JSON string of row data
                row_index INTEGER,
                FOREIGN KEY (upload_id) REFERENCES uploads (id) ON DELETE CASCADE
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✓ Upload tables initialized")
    
    def create_financial_tables(self):
        """Create tables for financial transactions, accounts, parties, and receipts"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Parties table (source/recipient of transactions)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS parties (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Accounts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                account_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Receipts table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS receipts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                file_location TEXT NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
     
        # Transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_date DATE NOT NULL,
                amount REAL NOT NULL,
                source_account_id INTEGER NOT NULL,
                destination_account_id INTEGER NOT NULL,
                source_party_id INTEGER,
                recipient_party_id INTEGER,
                description TEXT,
                cleaned_description TEXT,
                description_relates_to_source BOOLEAN NOT NULL,
                receipt_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (source_account_id) REFERENCES accounts (id) ON DELETE RESTRICT,
                FOREIGN KEY (destination_account_id) REFERENCES accounts (id) ON DELETE RESTRICT,
                FOREIGN KEY (source_party_id) REFERENCES parties (id) ON DELETE SET NULL,
                FOREIGN KEY (recipient_party_id) REFERENCES parties (id) ON DELETE SET NULL,
                FOREIGN KEY (receipt_id) REFERENCES receipts (id) ON DELETE SET NULL
            )
        ''')
        
        conn.commit()
        conn.close()
        print("✓ Financial tables initialized")
    
    def init_db(self):
        """Create all tables"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Existing messages table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        
        # Create upload tables
        self.create_uploads_table()
        
        # Create financial tables
        self.create_financial_tables()
        
        print("✓ Database initialized")
    
    def save_upload(self, filename, file_type, df):
        """Save uploaded file metadata and data"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Replace NaN with None for proper JSON serialization
            df = df.replace({pd.NA: None, float('nan'): None})
            
            # Save file metadata
            columns_json = json.dumps(df.columns.tolist())
            cursor.execute('''
                INSERT INTO uploads (filename, file_type, row_count, column_count, columns)
                VALUES (?, ?, ?, ?, ?)
            ''', (filename, file_type, len(df), len(df.columns), columns_json))
            
            upload_id = cursor.lastrowid
            
            # Save each row
            for index, row in df.iterrows():
                # Convert row to dict and handle NaN values
                row_dict = {}
                for col in df.columns:
                    value = row[col]
                    # Convert numpy/pandas types to Python types
                    if pd.isna(value):
                        row_dict[col] = None
                    elif isinstance(value, (pd.Timestamp, pd.DatetimeTZDtype)):
                        row_dict[col] = str(value)
                    # Convert numpy types to Python types
                    elif isinstance(value, (np.integer, np.int64, np.int32, np.int16, np.int8)):
                        row_dict[col] = int(value)
                    elif isinstance(value, (np.floating, np.float64, np.float32)):
                        row_dict[col] = float(value)
                    elif isinstance(value, (np.bool_)):
                        row_dict[col] = bool(value)
                    else:
                        row_dict[col] = value
                
                row_json = json.dumps(row_dict)
                cursor.execute('''
                    INSERT INTO upload_data (upload_id, row_data, row_index)
                    VALUES (?, ?, ?)
                ''', (upload_id, row_json, index))
            
            conn.commit()
            conn.close()
            return upload_id
            
        except Exception as e:
            conn.rollback()
            conn.close()
            raise e
    
    def get_recent_uploads(self, limit=10):
        """Get recent upload metadata"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Order by id DESC to ensure newest uploads come first (id is auto-increment)
        cursor.execute('''
            SELECT id, filename, file_type, row_count, column_count, upload_date
            FROM uploads
            ORDER BY id DESC
            LIMIT ?
        ''', (limit,))
        
        uploads = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return uploads
    
    def get_upload_data(self, upload_id):
        """Get data from a specific upload"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Get metadata
        cursor.execute('''
            SELECT * FROM uploads WHERE id = ?
        ''', (upload_id,))
        
        upload_row = cursor.fetchone()
        upload_info = dict(upload_row) if upload_row is not None else None
        
        if not upload_info:
            conn.close()
            return None
        
        # Get data rows
        cursor.execute('''
            SELECT row_data FROM upload_data 
            WHERE upload_id = ? 
            ORDER BY row_index
        ''', (upload_id,))
        
        rows = []
        for row in cursor.fetchall():
            rows.append(json.loads(row['row_data']))
        
        conn.close()
        
        upload_info['columns'] = json.loads(upload_info['columns'])
        upload_info['data'] = rows
        
        return upload_info
    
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
    
    # ==================== Financial Tables Methods ====================
    
    def add_party(self, name):
        """Add a new party (source or recipient)"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO parties (name) VALUES (?)',
            (name,)
        )
        
        conn.commit()
        party_id = cursor.lastrowid
        conn.close()
        
        return party_id
    
    def add_account(self, name, account_type=None):
        """Add a new account"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO accounts (name, account_type) VALUES (?, ?)',
            (name, account_type)
        )
        
        conn.commit()
        account_id = cursor.lastrowid
        conn.close()
        
        return account_id
    
    def add_receipt(self, filename, file_location):
        """Add a new receipt"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO receipts (filename, file_location) VALUES (?, ?)',
            (filename, file_location)
        )
        
        conn.commit()
        receipt_id = cursor.lastrowid
        conn.close()
        
        return receipt_id
    
    def add_transaction(self, transaction_date, amount, source_account_id, 
                       destination_account_id, source_party_id=None, 
                       recipient_party_id=None, description=None, 
                       cleaned_description=None, receipt_id=None,
                       description_relates_to_source=False):
        """Add a new financial transaction"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO transactions 
                (transaction_date, amount, source_account_id, destination_account_id,
                 source_party_id, recipient_party_id, description, cleaned_description, receipt_id,
                 description_relates_to_source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (transaction_date, amount, source_account_id, destination_account_id,
                  source_party_id, recipient_party_id, description, cleaned_description, receipt_id, description_relates_to_source))
            
            conn.commit()
            transaction_id = cursor.lastrowid
            conn.close()
            
            return transaction_id
        except Exception as e:
            conn.rollback()
            conn.close()
            raise e

    def get_transactions(self, limit=None):
        """Retrieve all transactions"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        query = '''
            SELECT t.*, 
                   sa.name as source_account_name,
                   da.name as destination_account_name,
                   sp.name as source_party_name,
                   rp.name as recipient_party_name,
                   r.filename as receipt_filename
            FROM transactions t
            LEFT JOIN accounts sa ON t.source_account_id = sa.id
            LEFT JOIN accounts da ON t.destination_account_id = da.id
            LEFT JOIN parties sp ON t.source_party_id = sp.id
            LEFT JOIN parties rp ON t.recipient_party_id = rp.id
            LEFT JOIN receipts r ON t.receipt_id = r.id
            ORDER BY t.transaction_date DESC
        '''
        
        if limit:
            query += f' LIMIT {limit}'
        
        cursor.execute(query)
        transactions = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return transactions
    
    def get_transaction_by_id(self, transaction_id):
        """Retrieve a specific transaction"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT t.*,
                   sa.name as source_account_name,
                   da.name as destination_account_name,
                   sp.name as source_party_name,
                   rp.name as recipient_party_name,
                   r.filename as receipt_filename
            FROM transactions t
            LEFT JOIN accounts sa ON t.source_account_id = sa.id
            LEFT JOIN accounts da ON t.destination_account_id = da.id
            LEFT JOIN parties sp ON t.source_party_id = sp.id
            LEFT JOIN parties rp ON t.recipient_party_id = rp.id
            LEFT JOIN receipts r ON t.receipt_id = r.id
            WHERE t.id = ?
        ''', (transaction_id,))
        
        transaction = cursor.fetchone()
        conn.close()
        
        return dict(transaction) if transaction else None
    
    def get_accounts(self):
        """Retrieve all accounts"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, name, account_type, created_at FROM accounts ORDER BY name')
        
        accounts = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return accounts
    
    def get_parties(self):
        """Retrieve all parties"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, name, created_at FROM parties ORDER BY name')
        
        parties = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return parties
    
    def get_all_parties(self):
        """
        Load known party names from the database.
        
        Combines canonical names from parties table with distinct 
        cleaned_descriptions from transactions table as aliases.
        
        Returns:
            Tuple of (alias mapping dict, canonical parties list)
        """
        try:
            alias_mapping = {}
            canonical_parties = []
            
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Single query to get all parties and their relevant transcriptions
            cursor.execute("""
                SELECT DISTINCT 
                    p.name as canonical_name,
                    t.cleaned_description
                FROM parties p
                LEFT JOIN transactions t ON 
                    (p.id = t.source_party_id AND t.description_relates_to_source = 1) OR
                    (p.id = t.recipient_party_id AND (t.description_relates_to_source = 0 OR t.description_relates_to_source IS NULL))
                WHERE p.name IS NOT NULL
                ORDER BY p.name
            """)
            
            party_data = cursor.fetchall()
            
            # Process the results
            seen_parties = set()
            
            for row in party_data:
                canonical_name = row['canonical_name'].upper()
                cleaned_description = row['cleaned_description']
                
                # Add canonical party name if not already added
                if canonical_name not in seen_parties:
                    canonical_parties.append(canonical_name)
                    alias_mapping[canonical_name] = canonical_name
                    seen_parties.add(canonical_name)
                
                # Add cleaned transcription as an alias if it exists and is different from canonical
                if cleaned_description:
                    alias_upper = cleaned_description.upper()
                    if alias_upper != canonical_name and alias_upper not in alias_mapping:
                        alias_mapping[alias_upper] = canonical_name
            
            conn.close()
            
            return alias_mapping, canonical_parties
        
        except Exception as e:
            return {}, []     
    
    def get_receipts(self):
        """Retrieve all receipts"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, filename, file_location, uploaded_at FROM receipts ORDER BY uploaded_at DESC')
        
        receipts = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return receipts
    
    def bulk_insert_transactions(self, df) -> int:
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        """Bulk insert transactions from DataFrame"""
        inserted_count = 0
        
        for index, row in df.iterrows():
            try:
                # Convert pandas Series to tuple in the correct order
                # Adjust these column names to match your DataFrame structure
                transaction_data = (
                    row.get('description', ''),
                    row.get('amount', 0.0),
                    row.get('transaction_date', None),
                    row.get('party_name', 'UNKNOWN'),
                    row.get('description_cleaned', ''),
                    # Add other columns as needed
                )
                
                # Insert query - adjust column names to match your database schema
                query = """
                    INSERT INTO transactions (description, amount, transaction_date, party_name, description_cleaned)
                    VALUES (?, ?, ?, ?, ?)
                """
                
                cursor.execute(query, transaction_data)
                inserted_count += 1
                
            except Exception as e:
                # logger.error(f"Error inserting row {index}: {e}")
                continue
        
        conn.commit()
        # logger.info(f"Bulk insert completed: {inserted_count} transactions inserted, {len(df) - inserted_count} skipped")
        return inserted_count
    
    def get_party_by_name(self, name: str) -> Optional[Dict]:

        conn = self.get_connection()
        cursor = conn.cursor()

        """Get party by name"""
        query = "SELECT * FROM parties WHERE name = ?"
        cursor.execute(query, (name,))
        row = cursor.fetchone()
        
        if row:
            # Get column names from cursor description
            columns = [description[0] for description in cursor.description]
            return dict(zip(columns, row))
        
        return None