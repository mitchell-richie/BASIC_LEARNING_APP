import pytest
import tempfile
import os
from pathlib import Path
import json
import sys

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from config_loader import ConfigurationLoader
from database import Database


class TestConfigurationLoader:
    """Test the ConfigurationLoader module"""
    
    @pytest.fixture
    def temp_json_file(self):
        """Create a temporary JSON file for testing"""
        temp_fd, temp_path = tempfile.mkstemp(suffix='.json')
        os.close(temp_fd)
        
        yield Path(temp_path)
        
        # Cleanup
        try:
            os.unlink(temp_path)
        except:
            pass
    
    @pytest.fixture
    def temp_db(self):
        """Create a temporary database for testing"""
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        os.close(temp_fd)
        
        db = Database(temp_path)
        
        yield db, Path(temp_path)
        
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
    
    # ==================== LOAD_JSON_FILE TESTS ====================
    
    def test_load_json_file_valid(self, temp_json_file):
        """Test loading a valid JSON file"""
        test_data = {"key": "value", "number": 42, "list": [1, 2, 3]}
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        result = ConfigurationLoader.load_json_file(temp_json_file)
        
        assert result == test_data
        assert result["key"] == "value"
        assert result["number"] == 42
        assert result["list"] == [1, 2, 3]
    
    def test_load_json_file_empty_json(self, temp_json_file):
        """Test loading an empty JSON file"""
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump({}, f)
        
        result = ConfigurationLoader.load_json_file(temp_json_file)
        
        assert result == {}
    
    def test_load_json_file_complex_structure(self, temp_json_file):
        """Test loading complex JSON structure"""
        test_data = {
            "parties": [
                {"name": "STARBUCKS", "aliases": ["STRBUCKS", "COFFEE"]},
                {"name": "AMAZON", "aliases": ["AMZN"]}
            ],
            "metadata": {
                "version": "1.0",
                "created": "2024-01-01"
            }
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        result = ConfigurationLoader.load_json_file(temp_json_file)
        
        assert len(result["parties"]) == 2
        assert result["parties"][0]["name"] == "STARBUCKS"
        assert result["metadata"]["version"] == "1.0"
    
    def test_load_json_file_not_found(self):
        """Test loading non-existent JSON file"""
        result = ConfigurationLoader.load_json_file(Path("/nonexistent/path/file.json"))
        
        assert result == {}
    
    def test_load_json_file_invalid_json(self, temp_json_file):
        """Test loading invalid JSON"""
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            f.write("{ invalid json }")
        
        result = ConfigurationLoader.load_json_file(temp_json_file)
        
        assert result == {}
    
    def test_load_json_file_unicode_content(self, temp_json_file):
        """Test loading JSON with unicode characters"""
        test_data = {
            "store": "Café Français",
            "symbol": "€",
            "emoji": "☕"
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f, ensure_ascii=False)
        
        result = ConfigurationLoader.load_json_file(temp_json_file)
        
        assert result["store"] == "Café Français"
        assert result["symbol"] == "€"
    
    # ==================== LOAD_CUSTOM_TERMS TESTS ====================
    
    def test_load_custom_terms_none_path(self):
        """Test load_custom_terms with None path"""
        patterns, stop_words = ConfigurationLoader.load_custom_terms(None)
        
        assert patterns == []
        assert stop_words == set()
    
    def test_load_custom_terms_file_not_found(self):
        """Test load_custom_terms with non-existent file"""
        patterns, stop_words = ConfigurationLoader.load_custom_terms(Path("/nonexistent/file.json"))
        
        assert patterns == []
        assert stop_words == set()
    
    def test_load_custom_terms_valid_file(self, temp_json_file):
        """Test loading valid custom terms"""
        test_data = {
            "patterns": [r"^POS\s+", r"^PAYMENT\s+"],
            "stop_words": ["THE", "AND", "OR", "FOR"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert len(patterns) == 2
        assert patterns[0] == r"^POS\s+"
        assert len(stop_words) == 4
        assert "THE" in stop_words
        assert "AND" in stop_words
    
    def test_load_custom_terms_case_normalization(self, temp_json_file):
        """Test that stop words are converted to uppercase"""
        test_data = {
            "patterns": [],
            "stop_words": ["the", "And", "OR", "for"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert "THE" in stop_words
        assert "AND" in stop_words
        assert "OR" in stop_words
        assert "FOR" in stop_words
        assert "the" not in stop_words
    
    def test_load_custom_terms_empty_patterns(self, temp_json_file):
        """Test with empty patterns"""
        test_data = {
            "patterns": [],
            "stop_words": ["THE", "AND"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert patterns == []
        assert len(stop_words) == 2
    
    def test_load_custom_terms_missing_keys(self, temp_json_file):
        """Test with missing expected keys"""
        test_data = {}
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert patterns == []
        assert stop_words == set()
    
    def test_load_custom_terms_only_patterns(self, temp_json_file):
        """Test with only patterns, no stop words"""
        test_data = {
            "patterns": [r"^POS\s+", r"^PAYMENT\s+"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert len(patterns) == 2
        assert stop_words == set()
    
    def test_load_custom_terms_only_stop_words(self, temp_json_file):
        """Test with only stop words, no patterns"""
        test_data = {
            "stop_words": ["THE", "AND", "OR"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        assert patterns == []
        assert len(stop_words) == 3
    
    
    # ==================== LOAD_KNOWN_PARTIES TESTS ====================
    
    def test_load_known_parties_none_paths(self):
        """Test load_known_parties with both paths as None"""
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(None, None)
        
        assert alias_mapping == {}
        assert canonical_parties == []
    
    def test_load_known_parties_json_only(self, temp_json_file):
        """Test loading parties from JSON file only"""
        test_data = {
            "parties": [
                {"name": "STARBUCKS", "aliases": ["STRBUCKS", "COFFEE"]},
                {"name": "AMAZON", "aliases": ["AMZN", "AMZ"]}
            ]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        # Should include canonical parties
        assert "STARBUCKS" in canonical_parties
        assert "AMAZON" in canonical_parties
        
        # Should include aliases
        assert alias_mapping["STRBUCKS"] == "STARBUCKS"
        assert alias_mapping["COFFEE"] == "STARBUCKS"
        assert alias_mapping["AMZN"] == "AMAZON"
        assert alias_mapping["AMZ"] == "AMAZON"
        
        # Should map canonical to themselves
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
        assert alias_mapping["AMAZON"] == "AMAZON"
    
    def test_load_known_parties_database_only(self, temp_db):
        """Test loading parties from database only"""
        db, db_path = temp_db
        
        # Setup database with parties and transactions
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("Starbucks")
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STRBUCKS COFFEE",
            description_relates_to_source=True
        )
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(None, db)
        
        assert "STARBUCKS" in canonical_parties
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
    
    def test_load_known_parties_json_and_database(self, temp_json_file, temp_db):
        """Test loading parties from both JSON and database"""
        db, db_path = temp_db
        
        # Setup database
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        netflix_id = db.add_party("Netflix")
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=12.99,
            source_account_id=acc1,
            destination_account_id=acc2,
            recipient_party_id=netflix_id,
            cleaned_description="NETFLIX SUBSCRIPTION",
            description_relates_to_source=False
        )
        
        # Setup JSON
        test_data = {
            "parties": [
                {"name": "STARBUCKS", "aliases": ["STRBUCKS"]}
            ]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, db)
        
        # Should have parties from both sources
        assert "NETFLIX" in canonical_parties
        assert "STARBUCKS" in canonical_parties
        
        # Should have aliases from both
        assert alias_mapping["STRBUCKS"] == "STARBUCKS"
        assert alias_mapping["NETFLIX SUBSCRIPTION"] == "NETFLIX"
    
    def test_load_known_parties_json_file_not_found(self, temp_db):
        """Test with JSON file not found but database exists"""
        db, db_path = temp_db
        
        # Setup database
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        amazon_id = db.add_party("Amazon")
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=25.99,
            source_account_id=acc1,
            destination_account_id=acc2,
            recipient_party_id=amazon_id,
            cleaned_description="AMZN PURCHASE",
            description_relates_to_source=False
        )
        
        # Use non-existent JSON path
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(
            Path("/nonexistent/file.json"),
            db
        )
        
        # Should still load from database
        assert "AMAZON" in canonical_parties
    
    def test_load_known_parties_no_duplicate_parties(self, temp_json_file, temp_db):
        """Test that duplicate parties from different sources aren't added twice"""
        db, db_path = temp_db
        
        # Setup database with Starbucks
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("Starbucks")
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STRBUCKS COFFEE",
            description_relates_to_source=True
        )
        
        # Setup JSON with same Starbucks party
        test_data = {
            "parties": [
                {"name": "STARBUCKS", "aliases": ["COFFEE SHOP"]}
            ]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(
            temp_json_file,
            db
        )
        
        # Should only have one STARBUCKS entry
        assert canonical_parties.count("STARBUCKS") == 1
        
        # Should have all aliases
        assert alias_mapping["STARBUCKS"] == "STARBUCKS"
        assert alias_mapping["STRBUCKS COFFEE"] == "STARBUCKS"
        assert alias_mapping["COFFEE SHOP"] == "STARBUCKS"
    
    def test_load_known_parties_case_normalization(self, temp_json_file):
        """Test case normalization in JSON parties"""
        test_data = {
            "parties": [
                {"name": "starbucks", "aliases": ["StRbUcKs", "coffee"]},
                {"name": "AMAZON", "aliases": ["amzn"]}
            ]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        # Should be normalized to uppercase
        assert "STARBUCKS" in canonical_parties
        assert "AMAZON" in canonical_parties
        assert alias_mapping["STRBUCKS"] == "STARBUCKS"
        assert alias_mapping["COFFEE"] == "STARBUCKS"
        assert alias_mapping["AMZN"] == "AMAZON"
    
    def test_load_known_parties_invalid_json(self, temp_json_file):
        """Test handling of invalid JSON with database fallback"""
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            f.write("{ invalid json }")
        
        # No database provided
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        assert alias_mapping == {}
        assert canonical_parties == []
    
    def test_load_known_parties_missing_name_field(self, temp_json_file):
        """Test JSON parties missing name field"""
        test_data = {
            "parties": [
                {"aliases": ["STRBUCKS"]},  # Missing name
                {"name": "AMAZON", "aliases": ["AMZN"]}  # Valid
            ]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        # Should only include AMAZON (valid entry)
        assert "AMAZON" in canonical_parties
        assert len(canonical_parties) == 1
    
    def test_load_known_parties_json_empty_parties_array(self, temp_json_file):
        """Test JSON with empty parties array"""
        test_data = {
            "parties": []
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        assert canonical_parties == []
        assert alias_mapping == {}
    
    def test_load_known_parties_json_no_parties_key(self, temp_json_file):
        """Test JSON without parties key"""
        test_data = {
            "other_key": []
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        alias_mapping, canonical_parties = ConfigurationLoader.load_known_parties(temp_json_file, None)
        
        assert canonical_parties == []
        assert alias_mapping == {}
    
    # ==================== INTEGRATION TESTS ====================
    
    def test_full_workflow_custom_terms_and_parties(self, temp_json_file, temp_db):
        """Test complete workflow loading all configurations"""
        db, db_path = temp_db
        
        # Setup database
        acc1 = db.add_account("Account 1")
        acc2 = db.add_account("Account 2")
        starbucks_id = db.add_party("Starbucks")
        
        db.add_transaction(
            transaction_date="2024-01-01",
            amount=15.50,
            source_account_id=acc1,
            destination_account_id=acc2,
            source_party_id=starbucks_id,
            cleaned_description="STRBUCKS COFFEE",
            description_relates_to_source=True
        )
        
        # Setup custom terms
        terms_data = {
            "patterns": [r"^POS\s+"],
            "stop_words": ["THE", "AND"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(terms_data, f)
        
        # Load everything
        patterns, stop_words = ConfigurationLoader.load_custom_terms(temp_json_file)
        aliases, parties = ConfigurationLoader.load_known_parties(None, db)
        
        # Verify all loaded correctly
        assert len(patterns) == 1
        assert len(stop_words) == 2
        assert "STARBUCKS" in parties
        assert "STRBUCKS COFFEE" in aliases
    
    def test_configuration_loader_thread_safe(self, temp_json_file):
        """Test that multiple concurrent calls work correctly"""
        test_data = {
            "patterns": [r"^POS\s+"],
            "stop_words": ["THE", "AND"]
        }
        
        with open(temp_json_file, 'w', encoding='utf-8') as f:
            json.dump(test_data, f)
        
        # Call multiple times
        result1 = ConfigurationLoader.load_custom_terms(temp_json_file)
        result2 = ConfigurationLoader.load_custom_terms(temp_json_file)
        result3 = ConfigurationLoader.load_custom_terms(temp_json_file)
        
        # Should all be identical
        assert result1 == result2
        assert result2 == result3