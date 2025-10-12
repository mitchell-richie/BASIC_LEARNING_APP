import pytest
import tempfile
import os
from pathlib import Path
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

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
    
    def test_init_creates_financial_tables(self, db):
        """Test that initialization creates the financial tables"""
        conn = db.get_connection()
        cursor = conn.cursor()
        
        # Check all financial tables exist
        tables_to_check = ['parties', 'accounts', 'receipts', 'transactions']
        
        for table_name in tables_to_check:
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name=?
            """, (table_name,))
            
            result = cursor.fetchone()
            assert result is not None, f"Table {table_name} was not created"
            assert result['name'] == table_name
        
        conn.close()
    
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
        cursor.execute('SELECT COUNT(*) as count FROM upload_data WHERE upload_id = ?', (upload_id,))  # Fixed typo
        count_after = cursor.fetchone()['count']
        conn.close()
        
        assert count_after == 0
   
    # ==================== PARTY TESTS ====================
    
    def test_add_party(self, db):
        """Test adding a party"""
        party_id = db.add_party("John Smith")
        
        assert party_id is not None
        assert party_id > 0
        
        # Verify it was saved
        parties = db.get_parties()
        assert len(parties) == 1
        assert parties[0]['name'] == "John Smith"
        assert parties[0]['id'] == party_id
    
    def test_add_multiple_parties(self, db):
        """Test adding multiple parties"""
        id1 = db.add_party("Alice")
        id2 = db.add_party("Bob")
        id3 = db.add_party("Charlie")
        
        parties = db.get_parties()
        
        assert len(parties) == 3
        # Should be ordered alphabetically by name
        names = [p['name'] for p in parties]
        assert names == ["Alice", "Bob", "Charlie"]
    
    def test_get_parties_empty(self, db):
        """Test getting parties when none exist"""
        parties = db.get_parties()
        
        assert parties == []
        assert isinstance(parties, list)
    
    # ==================== ACCOUNT TESTS ====================
    
    def test_add_account(self, db):
        """Test adding an account"""
        account_id = db.add_account("Checking Account", "checking")
        
        assert account_id is not None
        assert account_id > 0
        
        # Verify it was saved
        accounts = db.get_accounts()
        assert len(accounts) == 1
        assert accounts[0]['name'] == "Checking Account"
        assert accounts[0]['account_type'] == "checking"
        assert accounts[0]['id'] == account_id
    
    def test_add_account_without_type(self, db):
        """Test adding an account without a type"""
        account_id = db.add_account("Generic Account")
        
        assert account_id is not None
        
        accounts = db.get_accounts()
        assert len(accounts) == 1
        assert accounts[0]['name'] == "Generic Account"
        assert accounts[0]['account_type'] is None
    
    def test_add_multiple_accounts(self, db):
        """Test adding multiple accounts"""
        id1 = db.add_account("Checking", "checking")
        id2 = db.add_account("Savings", "savings")
        id3 = db.add_account("Credit Card", "credit")
        
        accounts = db.get_accounts()
        
        assert len(accounts) == 3
        # Should be ordered alphabetically by name
        names = [a['name'] for a in accounts]
        assert names == ["Checking", "Credit Card", "Savings"]
    
    def test_get_accounts_empty(self, db):
        """Test getting accounts when none exist"""
        accounts = db.get_accounts()
        
        assert accounts == []
        assert isinstance(accounts, list)
    
    # ==================== RECEIPT TESTS ====================
    
    def test_add_receipt(self, db):
        """Test adding a receipt"""
        receipt_id = db.add_receipt("invoice_001.pdf", "/uploads/receipts/invoice_001.pdf")
        
        assert receipt_id is not None
        assert receipt_id > 0
        
        # Verify it was saved
        receipts = db.get_receipts()
        assert len(receipts) == 1
        assert receipts[0]['filename'] == "invoice_001.pdf"
        assert receipts[0]['file_location'] == "/uploads/receipts/invoice_001.pdf"
        assert receipts[0]['id'] == receipt_id
    
        def test_add_multiple_receipts(self, db):
            """Test adding multiple receipts"""
            id1 = db.add_receipt("receipt1.pdf", "/uploads/receipt1.pdf")
            id2 = db.add_receipt("receipt2.jpg", "/uploads/receipt2.jpg")
            id3 = db.add_receipt("invoice.pdf", "/uploads/invoice.pdf")
            
            receipts = db.get_receipts()
            
            assert len(receipts) == 3
            
            # Verify all receipts are present with correct data
            receipt_data = {r['id']: r for r in receipts}
            
            assert id1 in receipt_data
            assert receipt_data[id1]['filename'] == "receipt1.pdf"
            assert receipt_data[id1]['file_location'] == "/uploads/receipt1.pdf"
            
            assert id2 in receipt_data
            assert receipt_data[id2]['filename'] == "receipt2.jpg"
            assert receipt_data[id2]['file_location'] == "/uploads/receipt2.jpg"
            
            assert id3 in receipt_data
            assert receipt_data[id3]['filename'] == "invoice.pdf"
            assert receipt_data[id3]['file_location'] == "/uploads/invoice.pdf"
            
            # Verify all have uploaded_at timestamps
            for receipt in receipts:
                assert receipt['uploaded_at'] is not None
    
    def test_get_receipts_empty(self, db):
        """Test getting receipts when none exist"""
        receipts = db.get_receipts()
        
        assert receipts == []
        assert isinstance(receipts, list)
    
    def test_receipt_has_uploaded_at_timestamp(self, db):
        """Test that receipts have uploaded_at timestamp"""
        receipt_id = db.add_receipt("test.pdf", "/path/to/test.pdf")
        receipts = db.get_receipts()
        
        assert len(receipts) == 1
        assert receipts[0]['uploaded_at'] is not None
        # Verify it's a recent timestamp
        assert isinstance(receipts[0]['uploaded_at'], str)
    
    # ==================== TRANSACTION TESTS ====================
    
    def test_add_transaction_minimal(self, db):
        """Test adding a transaction with minimal fields"""
        # Setup: create accounts
        source_acc = db.add_account("Checking", "checking")
        dest_acc = db.add_account("Savings", "savings")
        
        # Add transaction
        transaction_id = db.add_transaction(
            transaction_date="2024-01-15",
            amount=100.50,
            source_account_id=source_acc,
            destination_account_id=dest_acc
        )
        
        assert transaction_id is not None
        assert transaction_id > 0
        
        # Verify it was saved
        transaction = db.get_transaction_by_id(transaction_id)
        assert transaction is not None
        assert transaction['amount'] == 100.50
        assert transaction['transaction_date'] == "2024-01-15"
        assert transaction['source_account_id'] == source_acc
        assert transaction['destination_account_id'] == dest_acc
    
    def test_add_transaction_full(self, db):
        """Test adding a transaction with all fields"""
        # Setup: create related records
        source_acc = db.add_account("Bank Account", "checking")
        dest_acc = db.add_account("Investment", "investment")
        source_party = db.add_party("My Bank")
        recipient_party = db.add_party("Investment Co")
        receipt = db.add_receipt("statement.pdf", "/uploads/statement.pdf")
        
        # Add full transaction
        transaction_id = db.add_transaction(
            transaction_date="2024-02-20",
            amount=5000.00,
            source_account_id=source_acc,
            destination_account_id=dest_acc,
            source_party_id=source_party,
            recipient_party_id=recipient_party,
            description="Transfer to investment account",
            cleaned_description="Investment transfer Q1",
            receipt_id=receipt
        )
        
        assert transaction_id is not None
        
        # Verify all fields
        transaction = db.get_transaction_by_id(transaction_id)
        assert transaction['amount'] == 5000.00
        assert transaction['source_party_id'] == source_party
        assert transaction['recipient_party_id'] == recipient_party
        assert transaction['description'] == "Transfer to investment account"
        assert transaction['cleaned_description'] == "Investment transfer Q1"
        assert transaction['receipt_id'] == receipt
    
    def test_get_transactions_empty(self, db):
        """Test getting transactions when none exist"""
        transactions = db.get_transactions()
        
        assert transactions == []
        assert isinstance(transactions, list)
    
    def test_get_transactions_multiple(self, db):
        """Test retrieving multiple transactions"""
        # Setup: create accounts and parties
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        party1 = db.add_party("Party A")
        party2 = db.add_party("Party B")
        
        # Add multiple transactions
        t1 = db.add_transaction(
            transaction_date="2024-01-01",
            amount=100.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=party1,
            description="Transaction 1"
        )
        
        t2 = db.add_transaction(
            transaction_date="2024-01-15",
            amount=200.0,
            source_account_id=acc2,
            destination_account_id=acc1,
            recipient_party_id=party2,
            description="Transaction 2"
        )
        
        t3 = db.add_transaction(
            transaction_date="2024-02-01",
            amount=150.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            description="Transaction 3"
        )
        
        transactions = db.get_transactions()
        
        assert len(transactions) == 3
        # Should be ordered by date DESC (newest first)
        assert transactions[0]['id'] == t3
        assert transactions[0]['amount'] == 150.0
        assert transactions[1]['id'] == t2
        assert transactions[1]['amount'] == 200.0
        assert transactions[2]['id'] == t1
        assert transactions[2]['amount'] == 100.0
    
    def test_get_transactions_with_joins(self, db):
        """Test that get_transactions includes joined data"""
        # Setup
        acc1 = db.add_account("Checking")
        acc2 = db.add_account("Savings")
        party1 = db.add_party("Employer")
        party2 = db.add_party("Self")
        receipt = db.add_receipt("pay_stub.pdf", "/uploads/pay_stub.pdf")
        
        # Add transaction
        transaction_id = db.add_transaction(
            transaction_date="2024-01-31",
            amount=3000.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=party1,
            recipient_party_id=party2,
            receipt_id=receipt,
            description="Salary deposit"
        )
        
        transactions = db.get_transactions()
        
        assert len(transactions) == 1
        t = transactions[0]
        
        # Verify joined data
        assert t['source_account_name'] == "Checking"
        assert t['destination_account_name'] == "Savings"
        assert t['source_party_name'] == "Employer"
        assert t['recipient_party_name'] == "Self"
        assert t['receipt_filename'] == "pay_stub.pdf"
    
    def test_get_transactions_with_limit(self, db):
        """Test retrieving transactions with limit"""
        # Setup
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        
        # Add 5 transactions
        for i in range(5):
            db.add_transaction(
                transaction_date=f"2024-01-{(i+1):02d}",
                amount=float(100 * (i + 1)),
                source_account_id=acc1,
                destination_account_id=acc2
            )
        
        # Get with limit
        transactions = db.get_transactions(limit=2)
        
        assert len(transactions) == 2
        # Should be newest first
        assert transactions[0]['amount'] == 500.0
        assert transactions[1]['amount'] == 400.0
    
    def test_get_transaction_by_id(self, db):
        """Test retrieving a specific transaction"""
        # Setup
        acc1 = db.add_account("From")
        acc2 = db.add_account("To")
        party = db.add_party("Test Party")
        
        # Add transaction
        t_id = db.add_transaction(
            transaction_date="2024-03-10",
            amount=250.75,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=party,
            description="Test transaction"
        )
        
        # Retrieve by ID
        transaction = db.get_transaction_by_id(t_id)
        
        assert transaction is not None
        assert transaction['id'] == t_id
        assert transaction['amount'] == 250.75
        assert transaction['source_party_name'] == "Test Party"
    
    def test_get_transaction_by_id_nonexistent(self, db):
        """Test retrieving a non-existent transaction"""
        transaction = db.get_transaction_by_id(999)
        
        assert transaction is None
    
    def test_transaction_with_null_optional_fields(self, db):
        """Test that optional fields can be NULL"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        
        # Add transaction without optional fields
        t_id = db.add_transaction(
            transaction_date="2024-01-10",
            amount=50.0,
            source_account_id=acc1,
            destination_account_id=acc2
            # All optional fields omitted
        )
        
        transaction = db.get_transaction_by_id(t_id)
        
        assert transaction['source_party_id'] is None
        assert transaction['recipient_party_id'] is None
        assert transaction['description'] is None
        assert transaction['cleaned_description'] is None
        assert transaction['receipt_id'] is None
        assert transaction['source_party_name'] is None
        assert transaction['recipient_party_name'] is None
        assert transaction['receipt_filename'] is None
    
    def test_transaction_foreign_key_constraint_accounts(self, db):
        """Test that transaction requires valid accounts"""
        with pytest.raises(Exception):
            # Try to create transaction with non-existent account
            db.add_transaction(
                transaction_date="2024-01-01",
                amount=100.0,
                source_account_id=999,  # Non-existent
                destination_account_id=1000  # Non-existent
            )
    
    def test_transaction_cascade_set_null_party(self, db):
        """Test that deleting a party sets transaction party_id to NULL"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        party = db.add_party("Test Party")
        
        # Add transaction with party
        t_id = db.add_transaction(
            transaction_date="2024-01-01",
            amount=100.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=party
        )
        
        # Verify party is set
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['source_party_id'] == party
        
        # Delete the party
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM parties WHERE id = ?', (party,))
        conn.commit()
        conn.close()
        
        # Verify transaction's party_id is now NULL
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['source_party_id'] is None
    
    def test_transaction_cascade_set_null_receipt(self, db):
        """Test that deleting a receipt sets transaction receipt_id to NULL"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        receipt = db.add_receipt("test.pdf", "/path/test.pdf")
        
        # Add transaction with receipt
        t_id = db.add_transaction(
            transaction_date="2024-01-01",
            amount=100.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            receipt_id=receipt
        )
        
        # Verify receipt is set
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['receipt_id'] == receipt
        
        # Delete the receipt
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM receipts WHERE id = ?', (receipt,))
        conn.commit()
        conn.close()
        
        # Verify transaction's receipt_id is now NULL
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['receipt_id'] is None
    
    def test_transaction_amount_can_be_negative(self, db):
        """Test that transaction amount can be negative (e.g., refunds)"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        
        # Add transaction with negative amount
        t_id = db.add_transaction(
            transaction_date="2024-01-01",
            amount=-50.0,
            source_account_id=acc1,
            destination_account_id=acc2,
            description="Refund"
        )
        
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['amount'] == -50.0
    
    def test_transaction_amount_can_be_decimal(self, db):
        """Test that transaction amount supports decimal values"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        
        # Add transaction with precise decimal
        t_id = db.add_transaction(
            transaction_date="2024-01-01",
            amount=123.456,
            source_account_id=acc1,
            destination_account_id=acc2
        )
        
        transaction = db.get_transaction_by_id(t_id)
        assert transaction['amount'] == 123.456
    
    # ==================== INTEGRATION TESTS ====================
    
    def test_full_financial_workflow(self, db):
        """Test a complete workflow with all financial entities"""
        # Create parties
        employer = db.add_party("Tech Corp")
        self_party = db.add_party("Myself")
        utility_company = db.add_party("Electric Co")
        
        # Create accounts
        checking = db.add_account("Checking", "checking")
        savings = db.add_account("Savings", "savings")
        
        # Create receipts
        pay_stub = db.add_receipt("pay_stub_jan.pdf", "/receipts/pay_stub_jan.pdf")
        utility_bill = db.add_receipt("electric_bill.pdf", "/receipts/electric_bill.pdf")
        
        # Add transactions
        # Salary deposit
        salary_tx = db.add_transaction(
            transaction_date="2024-01-31",
            amount=5000.0,
            source_account_id=checking,
            destination_account_id=checking,
            source_party_id=employer,
            recipient_party_id=self_party,
            description="Monthly salary",
            cleaned_description="Salary Jan 2024",
            receipt_id=pay_stub
        )
        
        # Savings transfer
        savings_tx = db.add_transaction(
            transaction_date="2024-02-01",
            amount=1000.0,
            source_account_id=checking,
            destination_account_id=savings,
            description="Monthly savings"
        )
        
        # Utility payment
        utility_tx = db.add_transaction(
            transaction_date="2024-02-15",
            amount=150.0,
            source_account_id=checking,
            destination_account_id=checking,
            source_party_id=self_party,
            recipient_party_id=utility_company,
            description="Electric bill",
            receipt_id=utility_bill
        )
        
        # Verify all transactions
        transactions = db.get_transactions()
        assert len(transactions) == 3
        
        # Verify totals
        total = sum(t['amount'] for t in transactions)
        assert total == 6150.0
        
        # Verify relationships
        salary = db.get_transaction_by_id(salary_tx)
        assert salary['source_party_name'] == "Tech Corp"
        assert salary['receipt_filename'] == "pay_stub_jan.pdf"
        
        utility = db.get_transaction_by_id(utility_tx)
        assert utility['recipient_party_name'] == "Electric Co"
        assert utility['receipt_filename'] == "electric_bill.pdf"
    
    def test_multiple_transactions_per_party(self, db):
        """Test that a party can have multiple transactions"""
        party = db.add_party("Regular Customer")
        acc1 = db.add_account("Business Account")
        acc2 = db.add_account("Customer Account")
        
        # Add multiple transactions with same party
        for i in range(5):
            db.add_transaction(
                transaction_date=f"2024-01-{(i+1):02d}",
                amount=float(100 * (i + 1)),
                source_account_id=acc1,
                destination_account_id=acc2,
                source_party_id=party
            )
        
        # Get all transactions
        transactions = db.get_transactions()
        
        # Verify all have same source party
        party_transactions = [t for t in transactions if t['source_party_id'] == party]
        assert len(party_transactions) == 5
        
        # Verify total amount
        total = sum(t['amount'] for t in party_transactions)
        assert total == 1500.0  # 100 + 200 + 300 + 400 + 500

class TestDatabaseGetAllParties:
    """Test the get_all_parties method"""
    
    @pytest.fixture
    def db(self):
        """Create a temporary database for testing"""
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        os.close(temp_fd)
        
        db = Database(temp_path)
        
        yield db
        
        # Cleanup
        try:
            import gc
            gc.collect()
            os.unlink(temp_path)
        except PermissionError:
            import time
            time.sleep(0.1)
            try:
                os.unlink(temp_path)
            except:
                pass
    
    def setup_test_data(self, db):
        """Setup test data for parties and transactions"""
        # Create accounts (required for transactions)
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        
        # Create parties
        starbucks_id = db.add_party("Starbucks")
        amazon_id = db.add_party("Amazon")
        netflix_id = db.add_party("Netflix")
        no_transactions_id = db.add_party("No Transactions Party")
        
        # Create transactions with cleaned_description and description_relates_to_source
        # Transaction where description relates to source party
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STRBUCKS COFFEE",
            description_relates_to_source=True
        )
        
        # Transaction where description relates to recipient party
        db.add_transaction(
            transaction_date="2024-01-02", 
            amount=25.99,
            source_account_id=acc1,
            destination_account_id=acc2,
            recipient_party_id=amazon_id,
            cleaned_description="AMZN PURCHASE",
            description_relates_to_source=False
        )
        
        # Transaction with NULL description_relates_to_source
        db.add_transaction(
            transaction_date="2024-01-03",
            amount=12.99,
            source_account_id=acc1,
            destination_account_id=acc2,
            recipient_party_id=netflix_id,
            cleaned_description="NETFLIX STREAMING",
            description_relates_to_source=False
        )
        
        # Transaction with same party having multiple transcriptions
        db.add_transaction(
            transaction_date="2024-01-04",
            amount=18.75,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STARBUCKS STORE",
            description_relates_to_source=True
        )
        
        return {
            'starbucks': starbucks_id,
            'amazon': amazon_id,
            'netflix': netflix_id,
            'no_transactions': no_transactions_id,
            'accounts': [acc1, acc2]
        }
    
    # ==================== BASIC FUNCTIONALITY TESTS ====================
    
    def test_get_all_parties_empty_database(self, db):
        """Test get_all_parties with empty database"""
        alias_mapping, canonical_parties = db.get_all_parties()
        
        assert alias_mapping == {}
        assert canonical_parties == []
     
    def test_get_all_parties_with_source_party_transactions(self, db):
        """Test parties that appear as source parties"""
        test_data = self.setup_test_data(db)
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should include Starbucks (appears as source party)
        assert "STARBUCKS" in canonical_parties
        assert "STARBUCKS" in alias_mapping
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
        
        # Should include Starbucks aliases
        assert "STRBUCKS COFFEE" in alias_mapping
        assert "STARBUCKS STORE" in alias_mapping
        assert alias_mapping["STRBUCKS COFFEE"] == "STARBUCKS"
        assert alias_mapping["STARBUCKS STORE"] == "STARBUCKS"
    
    def test_get_all_parties_with_recipient_party_transactions(self, db):
        """Test parties that appear as recipient parties"""
        test_data = self.setup_test_data(db)
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should include Amazon (appears as recipient party with description_relates_to_source=False)
        assert "AMAZON" in canonical_parties
        assert "AMAZON" in alias_mapping
        assert alias_mapping["AMAZON"] == "AMAZON"
        assert "AMZN PURCHASE" in alias_mapping
        assert alias_mapping["AMZN PURCHASE"] == "AMAZON"
    
    # ==================== EDGE CASES ====================
    
    def test_get_all_parties_duplicate_transcriptions(self, db):
        """Test handling of duplicate cleaned_descriptions"""
        test_data = self.setup_test_data(db)
        
        # Add another transaction with same transcription
        db.add_transaction(
            transaction_date="2024-01-05",
            amount=16.00,
            source_account_id=test_data['accounts'][0],
            destination_account_id=test_data['accounts'][1],
            source_party_id=test_data['starbucks'],
            cleaned_description="STRBUCKS COFFEE",  # Duplicate
            description_relates_to_source=True
        )
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should only appear once in mapping
        assert alias_mapping.get("STRBUCKS COFFEE") == "STARBUCKS"
        assert list(alias_mapping.keys()).count("STRBUCKS COFFEE") == 1
    
    def test_get_all_parties_same_transcription_as_canonical(self, db):
        """Test when cleaned_description equals canonical name"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("STARBUCKS")
        
        # Transaction where transcription exactly matches party name
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STARBUCKS",  # Same as party name
            description_relates_to_source=True
        )
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should not create duplicate alias
        assert canonical_parties.count("STARBUCKS") == 1
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
    
    def test_get_all_parties_empty_cleaned_description(self, db):
        """Test handling of empty/null cleaned_description"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("Starbucks")
        
        # Transaction with NULL cleaned_description
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description=None,
            description_relates_to_source=True
        )
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should include party but not add null transcription as alias
        assert "STARBUCKS" in canonical_parties
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
        assert None not in alias_mapping
        assert "" not in alias_mapping
    
    def test_get_all_parties_case_handling(self, db):
        """Test case conversion to uppercase"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("starbucks")  # lowercase
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="Starbucks Coffee",  # mixed case
            description_relates_to_source=True
        )
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should be converted to uppercase
        assert "STARBUCKS" in canonical_parties
        assert "STARBUCKS COFFEE" in alias_mapping
        assert alias_mapping["STARBUCKS COFFEE"] == "STARBUCKS"
    
    def test_get_all_parties_mixed_source_and_recipient(self, db):
        """Test party appearing as both source and recipient"""
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        bank_id = db.add_party("My Bank")
        
        # Transaction where bank is source
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=100.00,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=bank_id,
            cleaned_description="BANK TRANSFER OUT",
            description_relates_to_source=True
        )
        
        # Transaction where bank is recipient
        db.add_transaction(
            transaction_date="2024-01-02",
            amount=50.00,
            source_account_id=acc1,
            destination_account_id=acc2,
            recipient_party_id=bank_id,
            cleaned_description="BANK DEPOSIT",
            description_relates_to_source=False
        )
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should appear only once in canonical but have both aliases
        assert canonical_parties.count("MY BANK") == 1
        assert alias_mapping["MY BANK"] == "MY BANK"
        assert alias_mapping["BANK TRANSFER OUT"] == "MY BANK"
        assert alias_mapping["BANK DEPOSIT"] == "MY BANK"
    
    # ==================== ERROR HANDLING TESTS ====================
    
    def test_get_all_parties_database_error(self, db):
        """Test handling of database errors"""
        # Close the database connection to simulate error
        if hasattr(db, 'db_path'):
            # Delete the database file to cause an error
            try:
                os.unlink(db.db_path)
            except:
                pass
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should return empty results on error
        assert alias_mapping == {}
        assert canonical_parties == []
    
    # ==================== RETURN VALUE VALIDATION ====================
    
    def test_get_all_parties_return_types(self, db):
        """Test that return types are correct"""
        test_data = self.setup_test_data(db)
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Verify return types
        assert isinstance(alias_mapping, dict)
        assert isinstance(canonical_parties, list)
        
        # Verify dictionary contents
        for key, value in alias_mapping.items():
            assert isinstance(key, str)
            assert isinstance(value, str)
        
        # Verify list contents
        for party in canonical_parties:
            assert isinstance(party, str)
    
    def test_get_all_parties_canonical_uniqueness(self, db):
        """Test that canonical parties list has no duplicates"""
        test_data = self.setup_test_data(db)
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Should have no duplicates
        assert len(canonical_parties) == len(set(canonical_parties))
    
    def test_get_all_parties_all_canonical_in_mapping(self, db):
        """Test that all canonical parties appear in the alias mapping"""
        test_data = self.setup_test_data(db)
        
        alias_mapping, canonical_parties = db.get_all_parties()
        
        # Every canonical party should map to itself
        for canonical in canonical_parties:
            assert canonical in alias_mapping
            assert alias_mapping[canonical] == canonical


class TestBulkInsertTransactions:
    """Test the bulk_insert_transactions method"""
    
    @pytest.fixture
    def db(self):
        """Create a temporary database for testing"""
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        os.close(temp_fd)
        
        db = Database(temp_path)
        
        # Since bulk_insert_transactions uses self.cursor and self.connection,
        # we need to set these up
        conn = db.get_connection()
        db.connection = conn
        db.cursor = conn.cursor()
        
        yield db
        
        # Cleanup
        try:
            db.connection.close()
            import gc
            gc.collect()
            os.unlink(temp_path)
        except:
            pass
    
    def test_bulk_insert_empty_dataframe(self, db):
        """Test bulk insert with empty DataFrame"""
        df = pd.DataFrame()
        
        inserted_count = db.bulk_insert_transactions(df)
        
        assert inserted_count == 0
    
    def test_bulk_insert_single_transaction(self, db):
        """Test bulk insert with one transaction"""
        # First, we need to adjust the schema since the method expects different columns
        # Add a custom transactions table that matches what the method expects
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                amount REAL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        df = pd.DataFrame({
            'description': ['Coffee purchase'],
            'amount': [4.50],
            'transaction_date': ['2024-01-15'],
            'party_name': ['Starbucks'],
            'description_cleaned': ['STARBUCKS COFFEE']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        assert inserted_count == 1
        
        # Verify the data was inserted
        db.cursor.execute('SELECT * FROM transactions')
        rows = db.cursor.fetchall()
        assert len(rows) == 1
        assert rows[0][1] == 'Coffee purchase'  # description
        assert rows[0][2] == 4.50  # amount
    
    def test_bulk_insert_multiple_transactions(self, db):
        """Test bulk insert with multiple transactions"""
        # Create custom table
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                amount REAL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        df = pd.DataFrame({
            'description': ['Purchase 1', 'Purchase 2', 'Purchase 3'],
            'amount': [10.50, 25.00, 100.99],
            'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'party_name': ['Store A', 'Store B', 'Store C'],
            'description_cleaned': ['STORE A', 'STORE B', 'STORE C']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        assert inserted_count == 3
        
        # Verify all were inserted
        db.cursor.execute('SELECT COUNT(*) FROM transactions')
        count = db.cursor.fetchone()[0]
        assert count == 3
    
    def test_bulk_insert_with_missing_columns(self, db):
        """Test bulk insert with missing columns (should use defaults)"""
        # Create custom table
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                amount REAL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        # DataFrame missing some columns
        df = pd.DataFrame({
            'amount': [50.00],
            'transaction_date': ['2024-01-15']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        # Should still insert with defaults
        assert inserted_count == 1
        
        db.cursor.execute('SELECT * FROM transactions')
        row = db.cursor.fetchone()
        assert row[1] == ''  # description default
        assert row[2] == 50.00
        assert row[4] == 'UNKNOWN'  # party_name default
    
    def test_bulk_insert_with_null_values(self, db):
        """Test bulk insert with null values"""
        # Create custom table
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                amount REAL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        df = pd.DataFrame({
            'description': ['Purchase', None, 'Refund'],
            'amount': [100.00, 50.00, -25.00],
            'transaction_date': ['2024-01-01', '2024-01-02', None],
            'party_name': ['Store', None, 'Store'],
            'description_cleaned': [None, 'CLEANED', 'REFUND']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        # Should handle nulls gracefully
        assert inserted_count == 3
    
    def test_bulk_insert_with_error_in_row(self, db):
        """Test that bulk insert continues after error in one row"""
        # Create table with constraint
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT,
                amount REAL NOT NULL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        df = pd.DataFrame({
            'description': ['Valid 1', 'Invalid', 'Valid 2'],
            'amount': [10.00, None, 20.00],  # NULL amount will cause error
            'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'party_name': ['Store A', 'Store B', 'Store C'],
            'description_cleaned': ['A', 'B', 'C']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        # Should skip the invalid row
        assert inserted_count == 2
        
        # Verify only valid rows were inserted
        db.cursor.execute('SELECT COUNT(*) FROM transactions')
        count = db.cursor.fetchone()[0]
        assert count == 2
    
    def test_bulk_insert_rollback_behavior(self, db):
        """Test that each row is committed individually"""
        # Create custom table
        db.cursor.execute('DROP TABLE IF EXISTS transactions')
        db.cursor.execute('''
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT UNIQUE,
                amount REAL,
                transaction_date DATE,
                party_name TEXT,
                description_cleaned TEXT
            )
        ''')
        db.connection.commit()
        
        df = pd.DataFrame({
            'description': ['Unique1', 'Unique2', 'Unique1'],  # Duplicate will fail
            'amount': [10.00, 20.00, 30.00],
            'transaction_date': ['2024-01-01', '2024-01-02', '2024-01-03'],
            'party_name': ['A', 'B', 'C'],
            'description_cleaned': ['A', 'B', 'C']
        })
        
        inserted_count = db.bulk_insert_transactions(df)
        
        # Should insert first 2, skip the duplicate
        assert inserted_count == 2


class TestGetPartyByName:
    """Test the get_party_by_name method"""
    
    @pytest.fixture
    def db(self):
        """Create a temporary database for testing"""
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        os.close(temp_fd)
        
        db = Database(temp_path)
        
        # Since get_party_by_name uses self.cursor,
        # we need to set it up
        conn = db.get_connection()
        db.connection = conn
        db.cursor = conn.cursor()
        
        yield db
        
        # Cleanup
        try:
            db.connection.close()
            import gc
            gc.collect()
            os.unlink(temp_path)
        except:
            pass
    
    def test_get_party_by_name_exists(self, db):
        """Test getting an existing party by name"""
        # Add a party using the existing method
        party_id = db.add_party("Test Company")
        
        # Get the party by name
        party = db.get_party_by_name("Test Company")
        
        assert party is not None
        assert party['id'] == party_id
        assert party['name'] == "Test Company"
        assert 'created_at' in party
    
    def test_get_party_by_name_not_exists(self, db):
        """Test getting a non-existent party"""
        party = db.get_party_by_name("Non Existent Company")
        
        assert party is None
    
    def test_get_party_by_name_case_sensitive(self, db):
        """Test that party name lookup is case sensitive"""
        # Add a party
        db.add_party("Test Company")
        
        # Try different case
        party = db.get_party_by_name("TEST COMPANY")
        
        # Should not find it (case sensitive)
        assert party is None
        
        # Exact case should work
        party = db.get_party_by_name("Test Company")
        assert party is not None
    
    def test_get_party_by_name_empty_string(self, db):
        """Test getting party with empty name"""
        party = db.get_party_by_name("")
        
        assert party is None
    
    def test_get_party_by_name_with_special_characters(self, db):
        """Test getting party with special characters in name"""
        # Add party with special characters
        special_name = "Company & Co. (USA) - Branch #1"
        party_id = db.add_party(special_name)
        
        # Should be able to retrieve it
        party = db.get_party_by_name(special_name)
        
        assert party is not None
        assert party['id'] == party_id
        assert party['name'] == special_name
    
    def test_get_party_by_name_with_quotes(self, db):
        """Test getting party with quotes in name"""
        # Add party with quotes
        name_with_quotes = "Bob's \"Best\" Store"
        party_id = db.add_party(name_with_quotes)
        
        # Should handle quotes properly
        party = db.get_party_by_name(name_with_quotes)
        
        assert party is not None
        assert party['id'] == party_id
        assert party['name'] == name_with_quotes
    
    def test_get_party_by_name_multiple_parties(self, db):
        """Test getting specific party when multiple exist"""
        # Add multiple parties
        id1 = db.add_party("Company A")
        id2 = db.add_party("Company B")
        id3 = db.add_party("Company C")
        
        # Get specific party
        party = db.get_party_by_name("Company B")
        
        assert party is not None
        assert party['id'] == id2
        assert party['name'] == "Company B"
    
    def test_get_party_by_name_whitespace(self, db):
        """Test handling of whitespace in party names"""
        # Add party with whitespace
        db.add_party("  Padded Name  ")
        
        # Exact match should work
        party = db.get_party_by_name("  Padded Name  ")
        assert party is not None
        
        # Without whitespace should not match
        party = db.get_party_by_name("Padded Name")
        assert party is None
    
    def test_get_party_by_name_return_format(self, db):
        """Test that return format is correct dictionary"""
        # Add a party
        party_id = db.add_party("Test Party")
        
        # Get the party
        party = db.get_party_by_name("Test Party")
        
        # Verify it's a dictionary with expected keys
        assert isinstance(party, dict)
        assert 'id' in party
        assert 'name' in party
        assert 'created_at' in party
        
        # Verify types
        assert isinstance(party['id'], int)
        assert isinstance(party['name'], str)
        assert party['created_at'] is not None
    
    def test_get_party_by_name_sql_injection(self, db):
        """Test that SQL injection is prevented"""
        # Try SQL injection patterns
        malicious_names = [
            "'; DROP TABLE parties; --",
            "' OR '1'='1",
            "\" OR \"1\"=\"1",
            "'; DELETE FROM parties WHERE '1'='1"
        ]
        
        for name in malicious_names:
            # Should safely return None without executing injection
            party = db.get_party_by_name(name)
            assert party is None
        
        # Verify parties table still exists and has data
        db.cursor.execute("SELECT COUNT(*) FROM parties")
        # Table should still exist (no exception)
    
    def test_get_party_by_name_unicode(self, db):
        """Test getting party with unicode characters"""
        # Add party with unicode
        unicode_name = "Café André 北京店"
        party_id = db.add_party(unicode_name)
        
        # Should handle unicode properly
        party = db.get_party_by_name(unicode_name)
        
        assert party is not None
        assert party['id'] == party_id
        assert party['name'] == unicode_name

if __name__ == "__main__":
    pytest.main()