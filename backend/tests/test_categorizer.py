import pytest
from pathlib import Path
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock, call
import pandas as pd
import logging
from datetime import datetime

from categorizer import BankStatementCategorizer


class TestBankStatementCategorizer:
    """Test the BankStatementCategorizer class"""
    
    # ==================== INITIALIZATION TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_init_default(self, mock_matcher_class, mock_cleaner_class, mock_config_loader):
        """Test initialization with default parameters"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({'pattern': 'test'}, {'stop'})
        mock_config_loader.load_known_parties.return_value = ({'ALIAS': 'CANONICAL'}, ['CANONICAL'])
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Initialize categorizer
        categorizer = BankStatementCategorizer()
        
        # Verify configuration loading
        mock_config_loader.load_custom_terms.assert_called_once_with(None)
        mock_config_loader.load_known_parties.assert_called_once_with(None, None)
        
        # Verify component initialization
        mock_cleaner_class.assert_called_once_with({'pattern': 'test'}, {'stop'})
        mock_matcher_class.assert_called_once_with(80)  # default threshold
        mock_matcher.set_known_parties.assert_called_once_with({'ALIAS': 'CANONICAL'}, ['CANONICAL'])
        
        # Verify attributes
        assert categorizer.use_database is False
        assert categorizer.db is None
        assert categorizer.cleaner == mock_cleaner
        assert categorizer.matcher == mock_matcher
        assert categorizer.transaction_mappings == {}
        assert categorizer.alias_mappings == {}
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_init_with_custom_paths(self, mock_matcher_class, mock_cleaner_class, mock_config_loader):
        """Test initialization with custom paths"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({'custom': 'pattern'}, {'custom_stop'})
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        custom_terms_path = Path('/custom/terms.json')
        known_parties_path = Path('/custom/parties.json')
        
        categorizer = BankStatementCategorizer(
            similarity_threshold=90,
            custom_terms_path=custom_terms_path,
            known_parties_path=known_parties_path
        )
        
        # Verify paths were passed correctly
        mock_config_loader.load_custom_terms.assert_called_once_with(custom_terms_path)
        mock_config_loader.load_known_parties.assert_called_once_with(known_parties_path, None)
        
        # Verify threshold
        mock_matcher_class.assert_called_once_with(90)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_init_with_database(self, mock_matcher_class, mock_cleaner_class, mock_config_loader):
        """Test initialization with database enabled"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        # Mock the Database class that's imported inside __init__
        with patch('database.Database') as mock_database_class:
            mock_db = Mock()
            mock_database_class.return_value = mock_db
            
            categorizer = BankStatementCategorizer(
                use_database=True,
                database_path=Path('test.db')
            )
            
            # Verify database was initialized
            assert categorizer.use_database is True
            assert categorizer.db == mock_db
            mock_database_class.assert_called_once_with(Path('test.db'))
            
            # Verify known parties loading included database
            mock_config_loader.load_known_parties.assert_called_once_with(None, mock_db)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_init_with_database_default_path(self, mock_matcher_class, mock_cleaner_class,
                                            mock_config_loader):
        """Test database initialization with default path"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        # Mock the Database class
        with patch('database.Database') as mock_database_class:
            categorizer = BankStatementCategorizer(use_database=True)
            
            # Should use default database path
            mock_database_class.assert_called_once_with('data.db')
    
    # ==================== CATEGORIZE METHOD TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_categorize_basic(self, mock_logging, mock_matcher_class, 
                             mock_cleaner_class, mock_config_loader):
        """Test basic categorization flow"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup cleaner behavior
        mock_cleaner.clean.side_effect = lambda x: f"CLEANED_{x}"
        mock_cleaner.extract_party_name.side_effect = lambda x: f"PARTY_{x}"
        
        # Setup matcher behavior
        mock_matcher.find_match.return_value = "MATCHED_PARTY"
        mock_matcher.last_match_score = 85
        mock_matcher.canonical_parties = ['PARTY1']
        mock_matcher.discovered_parties = set()
        
        # Create test data
        df = pd.DataFrame({
            'Description': ['Transaction 1', 'Transaction 2'],
            'Amount': [100, 200]
        })
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Verify the result
        assert 'Other_Party' in result.columns
        assert len(result) == 2
        assert all(result['Other_Party'] == 'MATCHED_PARTY')
        
        # Verify processing
        assert mock_cleaner.clean.call_count == 2
        assert mock_cleaner.extract_party_name.call_count == 2
        assert mock_matcher.find_match.call_count == 2
        
        # Verify mappings were stored
        assert len(categorizer.transaction_mappings) == 2
        assert all(v == 'MATCHED_PARTY' for v in categorizer.transaction_mappings.values())
    
    @patch('categorizer.ConfigurationLoader')
    def test_categorize_missing_column(self, mock_config_loader):
        """Test categorization with missing description column"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        df = pd.DataFrame({
            'Amount': [100, 200],
            'Date': ['2024-01-01', '2024-01-02']
        })
        
        categorizer = BankStatementCategorizer()
        
        with pytest.raises(ValueError) as excinfo:
            categorizer.categorize(df, description_column='Description')
        
        assert "Column 'Description' not found" in str(excinfo.value)
        assert "Available columns: Amount, Date" in str(excinfo.value)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_categorize_unknown_parties(self, mock_logging, mock_matcher_class,
                                      mock_cleaner_class, mock_config_loader):
        """Test handling of UNKNOWN parties"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup behavior - some return UNKNOWN
        mock_cleaner.clean.return_value = "CLEANED"
        mock_cleaner.extract_party_name.side_effect = ["UNKNOWN", "PARTY_NAME", "UNKNOWN"]
        
        mock_matcher.find_match.return_value = None
        mock_matcher.canonical_parties = []
        mock_matcher.discovered_parties = set()
        
        df = pd.DataFrame({
            'Description': ['Unknown 1', 'Valid Party', 'Unknown 2']
        })
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Verify results
        assert result['Other_Party'].tolist() == ['UNKNOWN', 'PARTY_NAME', 'UNKNOWN']
        
        # Verify UNKNOWN transactions weren't matched
        assert mock_matcher.find_match.call_count == 1  # Only called for valid party
        
        # Verify discovered party was added
        mock_matcher.add_discovered_party.assert_called_once_with('PARTY_NAME')
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_categorize_discovered_parties(self, mock_logging, mock_matcher_class,
                                         mock_cleaner_class, mock_config_loader):
        """Test handling of newly discovered parties"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup behavior
        mock_cleaner.clean.side_effect = lambda x: f"CLEANED_{x}"
        mock_cleaner.extract_party_name.side_effect = ["NEW_PARTY_1", "NEW_PARTY_2"]
        
        # No matches found - all are new
        mock_matcher.find_match.return_value = None
        mock_matcher.canonical_parties = []
        mock_matcher.discovered_parties = set()
        
        df = pd.DataFrame({
            'Description': ['New Transaction 1', 'New Transaction 2']
        })
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Verify results
        assert result['Other_Party'].tolist() == ['NEW_PARTY_1', 'NEW_PARTY_2']
        
        # Verify parties were added as discovered
        assert mock_matcher.add_discovered_party.call_count == 2
        mock_matcher.add_discovered_party.assert_any_call('NEW_PARTY_1')
        mock_matcher.add_discovered_party.assert_any_call('NEW_PARTY_2')
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_categorize_alias_tracking(self, mock_logging, mock_matcher_class,
                                     mock_cleaner_class, mock_config_loader):
        """Test that aliases are tracked with confidence scores"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup behavior
        mock_cleaner.clean.return_value = "CLEANED"
        mock_cleaner.extract_party_name.side_effect = ["STARBUCKS_ALIAS", "AMAZON_EXACT"]
        
        # First finds alias match, second is exact match
        mock_matcher.find_match.side_effect = ["STARBUCKS", "AMAZON_EXACT"]
        mock_matcher.last_match_score = 92
        mock_matcher.canonical_parties = ['STARBUCKS', 'AMAZON_EXACT']
        mock_matcher.discovered_parties = set()
        
        df = pd.DataFrame({
            'Description': ['Starbucks Coffee Shop', 'Amazon Exact']
        })
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Verify aliases were tracked (only non-exact matches)
        assert len(categorizer.alias_mappings) == 1
        assert 0 in categorizer.alias_mappings
        assert categorizer.alias_mappings[0] == ('STARBUCKS_ALIAS', 0.92)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_categorize_progress_logging(self, mock_logging, mock_matcher_class,
                                       mock_cleaner_class, mock_config_loader):
        """Test progress logging during categorization"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        mock_cleaner.clean.return_value = "CLEANED"
        mock_cleaner.extract_party_name.return_value = "PARTY"
        mock_matcher.find_match.return_value = "MATCHED"
        # Set proper numeric value for last_match_score
        type(mock_matcher).last_match_score = 85  # Use PropertyMock for attribute
        mock_matcher.canonical_parties = []
        mock_matcher.discovered_parties = set()
        
        # Create large dataset to trigger progress logging
        df = pd.DataFrame({
            'Description': [f'Transaction {i}' for i in range(250)]
        })
        
        categorizer = BankStatementCategorizer()
        categorizer.categorize(df)
        
        # Verify progress logging
        progress_calls = [call for call in mock_logging.info.call_args_list 
                         if 'Processing transaction' in str(call)]
        assert len(progress_calls) == 2  # At 100 and 200
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_categorize_empty_dataframe(self, mock_matcher_class, 
                                      mock_cleaner_class, mock_config_loader):
        """Test categorization with empty dataframe"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Make sure canonical_parties and discovered_parties are properly set as lists/sets
        mock_matcher.canonical_parties = []
        mock_matcher.discovered_parties = set()
        
        df = pd.DataFrame({'Description': []})
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Should return empty dataframe with Other_Party column
        assert 'Other_Party' in result.columns
        assert len(result) == 0
    
    # ==================== LOG STATISTICS TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_log_statistics(self, mock_logging, mock_matcher_class,
                          mock_cleaner_class, mock_config_loader):
        """Test statistics logging"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        mock_matcher.canonical_parties = ['PARTY1', 'PARTY2']
        mock_matcher.discovered_parties = {'NEW_PARTY1', 'NEW_PARTY2', 'NEW_PARTY3'}
        
        # Create test data with party distribution
        df = pd.DataFrame({
            'Other_Party': ['PARTY1'] * 5 + ['PARTY2'] * 3 + ['NEW_PARTY1'] * 2 + ['UNKNOWN'] * 1
        })
        
        categorizer = BankStatementCategorizer()
        categorizer._log_statistics(df)
        
        # Verify logging calls
        log_calls = [str(call) for call in mock_logging.info.call_args_list]
        
        # Check key statistics were logged
        assert any('11 transactions' in call for call in log_calls)
        assert any('Unique parties identified: 5' in call for call in log_calls)
        assert any('Pre-defined parties: 2' in call for call in log_calls)
        assert any('Newly discovered parties: 3' in call for call in log_calls)
        assert any('PARTY1: 5 transactions' in call for call in log_calls)
    
    # ==================== EXPORT PARTIES TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_export_parties_basic(self, mock_logging, mock_matcher_class,
                                mock_cleaner_class, mock_config_loader):
        """Test basic party export"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup matcher state
        mock_matcher.canonical_parties = ['STARBUCKS', 'AMAZON']
        mock_matcher.discovered_parties = {'NEW_STORE'}
        mock_matcher.known_aliases = {
            'STRBKS': 'STARBUCKS',
            'STARBUCKS': 'STARBUCKS',
            'AMZN': 'AMAZON',
            'AMAZON': 'AMAZON'
        }
        
        # Setup transaction mappings
        categorizer = BankStatementCategorizer()
        categorizer.transaction_mappings = {0: 'STARBUCKS', 1: 'AMAZON', 2: 'NEW_STORE'}
        categorizer.cleaner = mock_cleaner
        
        # Mock cleaner for alias discovery
        mock_cleaner.clean.side_effect = ['STRBKS_COFFEE', 'AMZN_PURCHASE', 'NEW_STORE_BRANCH']
        
        df = pd.DataFrame({
            'Description': ['Starbucks Coffee', 'Amazon Purchase', 'New Store Branch'],
            'Other_Party': ['STARBUCKS', 'AMAZON', 'NEW_STORE']
        })
        
        # Export to temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = Path(f.name)
        
        try:
            categorizer.export_parties(df, temp_path)
            
            # Read and verify exported data
            with open(temp_path, 'r') as f:
                exported = json.load(f)
            
            assert 'parties' in exported
            assert 'metadata' in exported
            
            # Verify parties
            parties = exported['parties']
            assert len(parties) == 3
            
            # Find each party in results
            starbucks = next(p for p in parties if p['name'] == 'STARBUCKS')
            assert 'STRBKS' in starbucks['aliases']
            assert starbucks['transaction_count'] == 1
            
            new_store = next(p for p in parties if p['name'] == 'NEW_STORE')
            assert 'NEW_STORE_BRANCH' in new_store['aliases']
            
            # Verify metadata
            assert exported['metadata']['total_parties'] == 3
            assert exported['metadata']['total_transactions'] == 3
            assert 'generated_date' in exported['metadata']
            
        finally:
            os.unlink(temp_path)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.logging')
    def test_export_parties_no_other_party_column(self, mock_logging, mock_config_loader):
        """Test export when Other_Party column is missing"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        df = pd.DataFrame({
            'Description': ['Transaction 1', 'Transaction 2'],
            'Amount': [100, 200]
        })
        
        categorizer = BankStatementCategorizer()
        
        with tempfile.NamedTemporaryFile(suffix='.json') as f:
            categorizer.export_parties(df, Path(f.name))
        
        # Should log error
        mock_logging.error.assert_called_once_with("No 'Other_Party' column found")
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_export_parties_sorting(self, mock_matcher_class, 
                                  mock_cleaner_class, mock_config_loader):
        """Test that exported parties are sorted by transaction count"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        mock_matcher.canonical_parties = ['PARTY_A', 'PARTY_B', 'PARTY_C']
        mock_matcher.discovered_parties = set()
        mock_matcher.known_aliases = {
            'PARTY_A': 'PARTY_A',
            'PARTY_B': 'PARTY_B', 
            'PARTY_C': 'PARTY_C'
        }
        
        categorizer = BankStatementCategorizer()
        categorizer.transaction_mappings = {i: party for i, party in enumerate(['PARTY_B'] * 5 + ['PARTY_A'] * 3 + ['PARTY_C'] * 10)}
        mock_cleaner.clean.return_value = ''
        
        df = pd.DataFrame({
            'Description': ['Trans'] * 18,
            'Other_Party': ['PARTY_B'] * 5 + ['PARTY_A'] * 3 + ['PARTY_C'] * 10
        })
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = Path(f.name)
        
        try:
            categorizer.export_parties(df, temp_path)
            
            with open(temp_path, 'r') as f:
                exported = json.load(f)
            
            parties = exported['parties']
            # Should be sorted by count descending
            assert parties[0]['name'] == 'PARTY_C'  # 10 transactions
            assert parties[1]['name'] == 'PARTY_B'  # 5 transactions
            assert parties[2]['name'] == 'PARTY_A'  # 3 transactions
            
        finally:
            os.unlink(temp_path)
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    def test_export_parties_alias_limit(self, mock_matcher_class,
                                      mock_cleaner_class, mock_config_loader):
        """Test that alias export is limited to 10 per party"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        mock_matcher.canonical_parties = []
        mock_matcher.discovered_parties = {'PARTY_WITH_MANY_ALIASES'}
        mock_matcher.known_aliases = {}
        
        categorizer = BankStatementCategorizer()
        
        # Create many aliases
        categorizer.transaction_mappings = {i: 'PARTY_WITH_MANY_ALIASES' for i in range(20)}
        mock_cleaner.clean.side_effect = [f'ALIAS_{i}' for i in range(20)]
        
        df = pd.DataFrame({
            'Description': [f'Trans {i}' for i in range(20)],
            'Other_Party': ['PARTY_WITH_MANY_ALIASES'] * 20
        })
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = Path(f.name)
        
        try:
            categorizer.export_parties(df, temp_path)
            
            with open(temp_path, 'r') as f:
                exported = json.load(f)
            
            party = exported['parties'][0]
            # Should limit aliases to 10
            assert len(party['aliases']) <= 10
            
        finally:
            os.unlink(temp_path)
    
    # ==================== SAVE TO DATABASE TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.logging')
    def test_save_to_database_with_db(self, mock_logging, mock_config_loader):
        """Test saving to database when database is configured"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        # Create categorizer with mocked database
        categorizer = BankStatementCategorizer()
        categorizer.db = Mock()
        
        df = pd.DataFrame({
            'Description': ['Transaction 1', 'Transaction 2'],
            'Other_Party': ['PARTY1', 'PARTY2']
        })
        
        categorizer.save_to_database(df)
        
        # Verify database methods were called
        categorizer.db.bulk_insert_transactions.assert_called_once_with(df)
        mock_logging.info.assert_called_with("Transactions and aliases saved to database")
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.logging')
    def test_save_to_database_without_db(self, mock_logging, mock_config_loader):
        """Test saving to database when database is not configured"""
        mock_config_loader.load_custom_terms.return_value = ({}, set())
        mock_config_loader.load_known_parties.return_value = ({}, [])
        
        categorizer = BankStatementCategorizer()
        # db is None by default
        
        df = pd.DataFrame({
            'Description': ['Transaction 1'],
            'Other_Party': ['PARTY1']
        })
        
        categorizer.save_to_database(df)
        
        # Should log warning
        mock_logging.warning.assert_called_once_with("Database not initialized")
    
    # ==================== INTEGRATION TESTS ====================
    
    @patch('categorizer.ConfigurationLoader')
    @patch('categorizer.DescriptionCleaner')
    @patch('categorizer.PartyMatcher')
    @patch('categorizer.logging')
    def test_full_categorization_workflow(self, mock_logging, mock_matcher_class,
                                        mock_cleaner_class, mock_config_loader):
        """Test complete categorization workflow"""
        # Setup mocks
        mock_config_loader.load_custom_terms.return_value = ({'COFFEE': 'CAFE'}, {'AT', 'THE'})
        mock_config_loader.load_known_parties.return_value = (
            {'STRBKS': 'STARBUCKS', 'STARBUCKS': 'STARBUCKS'},
            ['STARBUCKS']
        )
        
        mock_cleaner = Mock()
        mock_matcher = Mock()
        mock_cleaner_class.return_value = mock_cleaner
        mock_matcher_class.return_value = mock_matcher
        
        # Setup complex behavior
        descriptions = [
            'STRBKS COFFEE SHOP',
            'AMAZON PURCHASE',
            'UNKNOWN MERCHANT',
            'STARBUCKS STORE'
        ]
        
        cleaned = ['STRBKS_COFFEE_SHOP', 'AMAZON_PURCHASE', 'UNKNOWN', 'STARBUCKS_STORE']
        extracted = ['STRBKS', 'AMAZON', 'UNKNOWN', 'STARBUCKS']
        matches = ['STARBUCKS', None, 'UNKNOWN', 'STARBUCKS']
        
        mock_cleaner.clean.side_effect = cleaned
        mock_cleaner.extract_party_name.side_effect = extracted
        
        def find_match_side_effect(party):
            idx = extracted.index(party)
            return matches[idx]
        
        mock_matcher.find_match.side_effect = find_match_side_effect
        mock_matcher.last_match_score = 90
        mock_matcher.canonical_parties = ['STARBUCKS']
        mock_matcher.discovered_parties = set()
        # Set up known_aliases as dict to be iterable
        mock_matcher.known_aliases = {'STRBKS': 'STARBUCKS', 'STARBUCKS': 'STARBUCKS'}
        
        # Make add_discovered_party actually add to the set
        def add_discovered_party_side_effect(party):
            mock_matcher.discovered_parties.add(party)
        
        mock_matcher.add_discovered_party.side_effect = add_discovered_party_side_effect
        
        # Create test data
        df = pd.DataFrame({
            'Description': descriptions,
            'Amount': [5.50, 99.99, 25.00, 4.75],
            'Date': ['2024-01-01', '2024-01-02', '2024-01-03', '2024-01-04']
        })
        
        categorizer = BankStatementCategorizer()
        result = categorizer.categorize(df)
        
        # Verify results
        assert result['Other_Party'].tolist() == ['STARBUCKS', 'AMAZON', 'UNKNOWN', 'STARBUCKS']
        
        # Verify discovered party was added
        mock_matcher.add_discovered_party.assert_called_once_with('AMAZON')
        assert 'AMAZON' in mock_matcher.discovered_parties  # Verify it was actually added
        
        # Test export
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            temp_path = Path(f.name)
        
        try:
            # Need to set up cleaner for export
            mock_cleaner.clean.side_effect = cleaned
            categorizer.export_parties(result, temp_path)
            
            with open(temp_path, 'r') as f:
                exported = json.load(f)
            
            # Verify export contains correct data
            assert len(exported['parties']) == 2  # STARBUCKS and AMAZON (UNKNOWN excluded)
            assert exported['metadata']['total_transactions'] == 4
            
            # Verify Starbucks has 2 transactions
            starbucks = next(p for p in exported['parties'] if p['name'] == 'STARBUCKS')
            assert starbucks['transaction_count'] == 2
            
            # Verify Amazon is included
            amazon = next(p for p in exported['parties'] if p['name'] == 'AMAZON')
            assert amazon['transaction_count'] == 1
            
        finally:
            os.unlink(temp_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])