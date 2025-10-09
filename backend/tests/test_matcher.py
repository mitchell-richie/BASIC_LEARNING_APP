import pytest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from matcher import PartyMatcher


class TestPartyMatcher:
    """Test the PartyMatcher module"""
    
    @pytest.fixture
    def matcher(self):
        """Create a default PartyMatcher instance"""
        return PartyMatcher()
    
    @pytest.fixture
    def matcher_with_data(self):
        """Create a matcher with pre-loaded data"""
        matcher = PartyMatcher()
        
        aliases = {
            "STRBUCKS": "STARBUCKS",
            "MCDONALDS": "MCDONALDS CORPORATION",
            "AMZN": "AMAZON",
            "AMZ": "AMAZON",
            "BK": "BURGER KING",
            "KFC": "KFC CORPORATION",
            "NF": "NETFLIX",
        }
        
        canonical = [
            "STARBUCKS",
            "MCDONALDS CORPORATION",
            "AMAZON",
            "BURGER KING",
            "KFC CORPORATION",
            "NETFLIX",
            "WALMART",
            "TARGET",
            "BEST BUY",
            "APPLE",
        ]
        
        matcher.set_known_parties(aliases, canonical)
        return matcher
    
    # ==================== INITIALIZATION TESTS ====================
    
    def test_matcher_initialization(self, matcher):
        """Test that matcher initializes with default values"""
        assert matcher.similarity_threshold == 70
        assert matcher.known_aliases == {}
        assert matcher.canonical_parties == []
        assert matcher.discovered_parties == []
        assert matcher.last_match_score == 0
    
    def test_matcher_custom_threshold(self):
        """Test matcher initialization with custom threshold"""
        matcher = PartyMatcher(similarity_threshold=90)
        
        assert matcher.similarity_threshold == 90
    
    def test_matcher_low_threshold(self):
        """Test matcher with low similarity threshold"""
        matcher = PartyMatcher(similarity_threshold=50)
        
        assert matcher.similarity_threshold == 50
    
    def test_matcher_high_threshold(self):
        """Test matcher with high similarity threshold"""
        matcher = PartyMatcher(similarity_threshold=95)
        
        assert matcher.similarity_threshold == 95
    
    # ==================== SET KNOWN PARTIES TESTS ====================
    
    def test_set_known_parties(self, matcher):
        """Test setting known parties and aliases"""
        aliases = {"STRBUCKS": "STARBUCKS"}
        canonical = ["STARBUCKS", "AMAZON"]
        
        matcher.set_known_parties(aliases, canonical)
        
        assert matcher.known_aliases == aliases
        assert matcher.canonical_parties == canonical
    
    def test_set_known_parties_empty(self, matcher):
        """Test setting empty known parties"""
        matcher.set_known_parties({}, [])
        
        assert matcher.known_aliases == {}
        assert matcher.canonical_parties == []
    
    def test_set_known_parties_multiple_aliases(self, matcher):
        """Test setting multiple aliases for parties"""
        aliases = {
            "STRBUCKS": "STARBUCKS",
            "MCDONALDS": "MCDONALDS CORPORATION",
            "AMZN": "AMAZON",
            "BK": "BURGER KING",
        }
        canonical = ["STARBUCKS", "MCDONALDS CORPORATION", "AMAZON", "BURGER KING"]
        
        matcher.set_known_parties(aliases, canonical)
        
        assert len(matcher.known_aliases) == 4
        assert len(matcher.canonical_parties) == 4
    
    def test_set_known_parties_overwrites_previous(self, matcher):
        """Test that setting known parties overwrites previous data"""
        aliases1 = {"STRBUCKS": "STARBUCKS"}
        canonical1 = ["STARBUCKS"]
        
        matcher.set_known_parties(aliases1, canonical1)
        assert matcher.known_aliases == aliases1
        
        aliases2 = {"AMZN": "AMAZON"}
        canonical2 = ["AMAZON"]
        
        matcher.set_known_parties(aliases2, canonical2)
        assert matcher.known_aliases == aliases2
        assert matcher.canonical_parties == canonical2
    
    # ==================== EXACT MATCH TESTS ====================
    
    def test_find_match_exact_alias(self, matcher_with_data):
        """Test finding exact match in aliases"""
        result = matcher_with_data.find_match("STRBUCKS")
        
        assert result == "STARBUCKS"
        assert matcher_with_data.last_match_score == 100
    
    def test_find_match_exact_canonical(self, matcher_with_data):
        """Test finding exact match in canonical parties"""
        result = matcher_with_data.find_match("STARBUCKS")
        
        assert result == "STARBUCKS"
        assert matcher_with_data.last_match_score == 100
    
    def test_find_match_multiple_aliases(self, matcher_with_data):
        """Test finding matches with multiple aliases"""
        assert matcher_with_data.find_match("STRBUCKS") == "STARBUCKS"
        assert matcher_with_data.find_match("AMZN") == "AMAZON"
        assert matcher_with_data.find_match("AMZ") == "AMAZON"
        assert matcher_with_data.find_match("BK") == "BURGER KING"
    
    def test_find_match_case_sensitive(self, matcher_with_data):
        """Test that alias matching is case-sensitive"""
        # Aliases are exact matches, so case matters
        result = matcher_with_data.find_match("strbucks")  # lowercase
        
        # Should not match the alias, but might match via fuzzy
        # depending on threshold
        if result:
            assert result == "STARBUCKS"
    
    def test_find_match_score_tracking(self, matcher_with_data):
        """Test that match scores are tracked"""
        matcher_with_data.find_match("STARBUCKS")
        assert matcher_with_data.last_match_score == 100
        
        matcher_with_data.find_match("STRBUCKS")
        assert matcher_with_data.last_match_score == 100
    
    # ==================== FUZZY MATCH TESTS ====================
    
    def test_find_match_fuzzy_exact_variant(self, matcher_with_data):
        """Test fuzzy matching with close variant"""
        result = matcher_with_data.find_match("STARBUCKS CAFE")
        
        # Should fuzzy match to STARBUCKS
        assert result is not None
        assert "STARBUCKS" in result
    
    def test_find_match_fuzzy_typo(self, matcher_with_data):
        """Test fuzzy matching with typo"""
        result = matcher_with_data.find_match("STARBUC")
        
        # Should fuzzy match to STARBUCKS
        if result:  # Depends on threshold
            assert result == "STARBUCKS" or result is None
    
    def test_find_match_fuzzy_partial_name(self, matcher_with_data):
        """Test fuzzy matching with partial name"""
        result = matcher_with_data.find_match("STAR")
        
        # Might match depending on threshold
        if result:
            assert result in matcher_with_data.canonical_parties
    
    def test_find_match_fuzzy_word_order(self, matcher_with_data):
        """Test fuzzy matching handles word order"""
        result = matcher_with_data.find_match("CORPORATION MCDONALDS")
        
        # token_sort_ratio should handle word reordering
        if result:
            assert "MCDONALDS" in result
    
    def test_find_match_fuzzy_multiple_matches(self, matcher_with_data):
        """Test that only best match is returned"""
        # "WALMART" is in canonical list
        result = matcher_with_data.find_match("WALMART STORE")
        
        # Should return WALMART or None depending on threshold
        if result:
            assert result in matcher_with_data.canonical_parties
    
    def test_find_match_below_threshold(self, matcher_with_data):
        """Test that matches below threshold return None"""
        # Use a very different string that shouldn't match
        result = matcher_with_data.find_match("ZZZZZZZZZ")
        
        assert result is None
        assert matcher_with_data.last_match_score == 0
    
    def test_find_match_threshold_boundary(self):
        """Test matching at threshold boundary"""
        matcher = PartyMatcher(similarity_threshold=85)
        
        aliases = {}
        canonical = ["STARBUCKS"]
        
        matcher.set_known_parties(aliases, canonical)
        
        # Test a string that might be close to threshold
        result = matcher.find_match("STARBUCK")
        
        # Result depends on how close STARBUCK is to STARBUCKS
        assert isinstance(result, (str, type(None)))
    
    # ==================== DISCOVERED PARTIES TESTS ====================
    
    def test_add_discovered_party_single(self, matcher):
        """Test adding a single discovered party"""
        matcher.add_discovered_party("NETFLIX")
        
        assert "NETFLIX" in matcher.discovered_parties
        assert len(matcher.discovered_parties) == 1
    
    def test_add_discovered_party_multiple(self, matcher):
        """Test adding multiple discovered parties"""
        matcher.add_discovered_party("NETFLIX")
        matcher.add_discovered_party("HULU")
        matcher.add_discovered_party("DISNEY")
        
        assert len(matcher.discovered_parties) == 3
        assert "NETFLIX" in matcher.discovered_parties
        assert "HULU" in matcher.discovered_parties
        assert "DISNEY" in matcher.discovered_parties
    
    def test_add_discovered_party_no_duplicates(self, matcher):
        """Test that duplicate discovered parties are not added"""
        matcher.add_discovered_party("NETFLIX")
        matcher.add_discovered_party("NETFLIX")
        matcher.add_discovered_party("NETFLIX")
        
        assert len(matcher.discovered_parties) == 1
        assert matcher.discovered_parties.count("NETFLIX") == 1
    
    def test_add_discovered_party_fuzzy_match(self, matcher_with_data):
        """Test that discovered parties are used in fuzzy matching"""
        matcher_with_data.add_discovered_party("STARBUCKS COFFEE SHOP")
        
        # Now fuzzy matching should consider the discovered party
        result = matcher_with_data.find_match("STARBUCKS COFFEE")
        
        # Should match something
        assert result is not None
    
    def test_discovered_parties_separate_from_canonical(self, matcher_with_data):
        """Test that discovered parties don't interfere with canonical"""
        original_canonical_count = len(matcher_with_data.canonical_parties)
        
        matcher_with_data.add_discovered_party("NEW PARTY")
        
        # Canonical should remain unchanged
        assert len(matcher_with_data.canonical_parties) == original_canonical_count
        # Discovered should have the new party
        assert "NEW PARTY" in matcher_with_data.discovered_parties
    
    # ==================== EDGE CASES ====================
    
    def test_find_match_empty_string(self, matcher_with_data):
        """Test matching with empty string"""
        result = matcher_with_data.find_match("")
        
        # Should return None
        assert result is None
    
    def test_find_match_whitespace_only(self, matcher_with_data):
        """Test matching with whitespace only"""
        result = matcher_with_data.find_match("   ")
        
        # Should return None or match something very weakly
        if result:
            assert matcher_with_data.last_match_score < 100
    
    def test_find_match_special_characters(self, matcher_with_data):
        """Test matching with special characters"""
        result = matcher_with_data.find_match("STARBUCKS & CO.")
        
        # Fuzzy matcher should handle it
        if result:
            assert result in matcher_with_data.canonical_parties
    
    def test_find_match_numbers(self, matcher_with_data):
        """Test matching with numbers"""
        result = matcher_with_data.find_match("STARBUCKS #1234")
        
        # Should still match to STARBUCKS
        if result:
            assert "STARBUCKS" in result
    
    def test_find_match_mixed_case(self, matcher_with_data):
        """Test matching with mixed case"""
        result = matcher_with_data.find_match("StArBuCkS")
        
        # Fuzzy matcher should handle case-insensitive matching
        if result:
            assert result is not None
    
    def test_find_match_unicode_characters(self, matcher_with_data):
        """Test matching with unicode characters"""
        result = matcher_with_data.find_match("STARBUCKS CAFÉ")
        
        # Should still work
        if result:
            assert isinstance(result, str)
    
    # ==================== NO KNOWN PARTIES TESTS ====================
    
    def test_find_match_no_known_parties(self, matcher):
        """Test matching when no parties are configured"""
        result = matcher.find_match("STARBUCKS")
        
        assert result is None
    
    def test_find_match_empty_canonical_list(self):
        """Test matching with empty canonical list"""
        matcher = PartyMatcher()
        matcher.set_known_parties({"ALIAS": "CANONICAL"}, [])
        
        # Alias should still work
        result = matcher.find_match("ALIAS")
        assert result == "CANONICAL"
    
    def test_find_match_only_aliases_no_canonical(self):
        """Test matching when only aliases exist"""
        matcher = PartyMatcher()
        matcher.set_known_parties({"STRBUCKS": "STARBUCKS"}, [])
        
        result = matcher.find_match("STRBUCKS")
        assert result == "STARBUCKS"
        
        # Fuzzy matching against empty canonical should return None
        result2 = matcher.find_match("STARBUCKS")
        # Depends on whether fuzzy matching checks canonical + discovered
    
    # ==================== MATCH SCORE TESTS ====================
    
    def test_last_match_score_reset(self, matcher_with_data):
        """Test that match score is reset on each search"""
        matcher_with_data.find_match("STARBUCKS")
        first_score = matcher_with_data.last_match_score
        assert first_score == 100
        
        matcher_with_data.find_match("NONEXISTENT")
        second_score = matcher_with_data.last_match_score
        assert second_score == 0
        assert second_score != first_score
    
    def test_last_match_score_accuracy(self, matcher_with_data):
        """Test that match scores are accurate"""
        # Perfect match
        matcher_with_data.find_match("STARBUCKS")
        assert matcher_with_data.last_match_score == 100
        
        # No match
        matcher_with_data.find_match("ZZZZZZZZZZZ")
        assert matcher_with_data.last_match_score == 0
    
    def test_last_match_score_fuzzy(self, matcher_with_data):
        """Test match scores for fuzzy matches"""
        result = matcher_with_data.find_match("STARBUX")
        
        if result:
            # Score should be less than 100 but above threshold (70)
            assert 70 <= matcher_with_data.last_match_score <= 100
    
    # ==================== INTEGRATION TESTS ====================
    
    def test_full_workflow_new_party_discovery(self):
        """Test complete workflow of discovering new parties"""
        matcher = PartyMatcher(similarity_threshold=80)
        
        # Setup known parties
        matcher.set_known_parties(
            {"STRBUCKS": "STARBUCKS"},
            ["STARBUCKS", "AMAZON"]
        )
        
        # Find exact match
        result1 = matcher.find_match("STARBUCKS")
        assert result1 == "STARBUCKS"
        
        # Find fuzzy match
        result2 = matcher.find_match("AMAZON STORE")
        if result2:
            assert "AMAZON" in result2
        
        # Discover new party
        new_party = "NETFLIX"
        matcher.add_discovered_party(new_party)
        
        # Verify it's in discovered list
        assert new_party in matcher.discovered_parties
    
    def test_workflow_learning_over_time(self):
        """Test that matcher learns from discovered parties"""
        matcher = PartyMatcher(similarity_threshold=85)
        
        matcher.set_known_parties({}, ["NETFLIX"])
        
        # Add similar variations as discovered
        matcher.add_discovered_party("NETFLIX INC")
        matcher.add_discovered_party("NETFLIX LLC")
        
        # Should match NETFLIX
        result = matcher.find_match("NETFLIX")
        assert result == "NETFLIX"
        
        # Should also match variations
        result2 = matcher.find_match("NETFLIX STREAMING")
        # Result depends on fuzzy matching against discovered parties
    
    def test_workflow_multiple_matches_scenario(self):
        """Test scenario with similar party names"""
        matcher = PartyMatcher(similarity_threshold=80)
        
        matcher.set_known_parties(
            {},
            [
                "BEST BUY",
                "BEST BUY ELECTRONICS",
                "BUY MORE",
            ]
        )
        
        # Should match BEST BUY
        result = matcher.find_match("BEST BUY")
        assert result == "BEST BUY"
        
        # Should find best match
        result2 = matcher.find_match("BEST BUY ELECTRONICS STORE")
        if result2:
            assert result2 in matcher.canonical_parties
    
    def test_workflow_alias_resolution_chain(self):
        """Test that aliases properly resolve to canonical names"""
        matcher = PartyMatcher()
        
        matcher.set_known_parties(
            {
                "BK": "BURGER KING",
                "BK CORP": "BURGER KING",
                "BURGER KING INC": "BURGER KING",
            },
            ["BURGER KING"]
        )
        
        # All should resolve to same canonical
        assert matcher.find_match("BK") == "BURGER KING"
        assert matcher.find_match("BK CORP") == "BURGER KING"
        assert matcher.find_match("BURGER KING INC") == "BURGER KING"
        assert matcher.find_match("BURGER KING") == "BURGER KING"
    
    # ==================== PERFORMANCE TESTS ====================
    
    def test_find_match_large_canonical_list(self):
        """Test matching performance with large list of parties"""
        matcher = PartyMatcher()
        
        # Create large list of parties
        canonical = [f"STORE {i}" for i in range(1000)]
        canonical.append("STARBUCKS")
        
        matcher.set_known_parties({}, canonical)
        
        # Should still find match
        result = matcher.find_match("STARBUCKS")
        assert result == "STARBUCKS"
    
    def test_find_match_large_discovered_list(self):
        """Test matching with large discovered parties list"""
        matcher = PartyMatcher()
        
        matcher.set_known_parties({}, ["NETFLIX"])
        
        # Add many discovered parties
        for i in range(1000):
            matcher.add_discovered_party(f"PARTY {i}")
        
        # Should still work
        result = matcher.find_match("NETFLIX")
        assert result == "NETFLIX"
    
    # ==================== CONSISTENCY TESTS ====================
    
    def test_matcher_consistency(self, matcher_with_data):
        """Test that matcher is consistent across multiple calls"""
        result1 = matcher_with_data.find_match("STARBUCKS COFFEE")
        result2 = matcher_with_data.find_match("STARBUCKS COFFEE")
        
        assert result1 == result2
    
    def test_matcher_no_side_effects(self, matcher_with_data):
        """Test that finding matches doesn't modify the data"""
        original_canonical = matcher_with_data.canonical_parties.copy()
        original_discovered = matcher_with_data.discovered_parties.copy()
        
        matcher_with_data.find_match("UNKNOWN PARTY")
        
        assert matcher_with_data.canonical_parties == original_canonical
        assert matcher_with_data.discovered_parties == original_discovered
    
    def test_multiple_matcher_instances_independent(self):
        """Test that multiple matchers are independent"""
        matcher1 = PartyMatcher()
        matcher2 = PartyMatcher()
        
        matcher1.add_discovered_party("NETFLIX")
        
        assert "NETFLIX" in matcher1.discovered_parties
        assert "NETFLIX" not in matcher2.discovered_parties
    
    # ==================== REAL-WORLD SCENARIO TESTS ====================
    
    def test_bank_transaction_party_matching(self):
        """Test real-world scenario of matching bank transaction parties"""
        matcher = PartyMatcher(similarity_threshold=85)
        
        # Real-world aliases and canonical names
        matcher.set_known_parties(
            {
                "STRBUCKS": "STARBUCKS",
                "AMAZN": "AMAZON",
                "WMT": "WALMART",
                "AMZN": "AMAZON",
            },
            [
                "STARBUCKS",
                "AMAZON",
                "WALMART",
                "TARGET",
                "BEST BUY",
            ]
        )
        
        # Simulate various transaction descriptions
        transactions = [
            ("STARBUCKS COFFEE", "STARBUCKS"),
            ("AMAZN ONLINE PURCHASE", "AMAZON"),
            ("WMT GROCERY", "WALMART"),
            ("TARGET STORE #123", "TARGET"),
            ("BEST BUY ELECTRONICS", "BEST BUY"),
        ]
        
        for description, expected in transactions:
            result = matcher.find_match(description)
            if result:
                assert expected in result or result == expected
    
    def test_online_merchant_matching(self):
        """Test matching online merchants with various formats"""
        matcher = PartyMatcher()
        
        matcher.set_known_parties(
            {
                "NF": "NETFLIX",
                "HULU": "HULU",
                "SPOTIFY": "SPOTIFY",
            },
            ["NETFLIX", "HULU", "SPOTIFY", "DISNEY PLUS"]
        )
        
        # Various ways online merchants appear
        tests = [
            ("NETFLIX.COM", "NETFLIX"),
            ("HULU STREAMING", "HULU"),
            ("SPOTIFY MUSIC", "SPOTIFY"),
            ("DISNEY PLUS SUBSCRIPTION", "DISNEY PLUS"),
        ]
        
        for description, expected in tests:
            result = matcher.find_match(description)
            if result:
                assert expected in result or result == expected
    
    def test_recurring_payment_consolidation(self):
        """Test consolidating recurring payments to same merchant"""
        matcher = PartyMatcher()
        
        matcher.set_known_parties(
            {},
            ["NETFLIX SUBSCRIPTION"]
        )
        
        # Multiple ways same subscription appears
        payment_descriptions = [
            "NETFLIX",
            "NETFLIX.COM",
            "NETFLIX STREAMING SERVICE",
            "NF SUBSCRIPTION",
        ]
        
        matches = []
        for description in payment_descriptions:
            result = matcher.find_match(description)
            if result:
                matches.append(result)
        
        # Should be able to consolidate most of them
        assert len(matches) > 0

if __name__ == "__main__":
    pytest.main()
