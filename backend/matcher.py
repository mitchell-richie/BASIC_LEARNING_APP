from typing import Dict, List, Optional
from fuzzywuzzy import fuzz, process


class PartyMatcher:
    """Handles party identification and fuzzy matching."""
    
    def __init__(self, similarity_threshold: int = 70):
        """Initialize the matcher with similarity threshold."""
        self.similarity_threshold = similarity_threshold
        self.known_aliases: Dict[str, str] = {}
        self.canonical_parties: List[str] = []
        self.discovered_parties: List[str] = []
        self.last_match_score: int = 0  # Track the last match score
    
    def set_known_parties(self, aliases: Dict[str, str], canonical: List[str]) -> None:
        """Set the known parties and their aliases."""
        self.known_aliases = aliases
        self.canonical_parties = canonical
    
    def find_match(self, party_name: str) -> Optional[str]:
        """Find the best matching party for a given name."""
        # Reset last match score
        self.last_match_score = 0
        
        # Check direct alias match
        if party_name in self.known_aliases:
            self.last_match_score = 100  # Perfect match
            return self.known_aliases[party_name]
        
        # Check canonical party match
        if party_name in self.canonical_parties:
            self.last_match_score = 100  # Perfect match
            return party_name
        
        # Fuzzy match against all known parties
        all_parties = self.canonical_parties + self.discovered_parties
        if not all_parties:
            return None
        
        best_match = process.extractOne(
            party_name,
            all_parties,
            scorer=fuzz.token_sort_ratio
        )
        
        if best_match and best_match[1] >= self.similarity_threshold:
            self.last_match_score = best_match[1]  # Store the confidence score
            return best_match[0]
        
        return None
    
    def add_discovered_party(self, party_name: str) -> None:
        """Add a newly discovered party to the list."""
        if party_name not in self.discovered_parties:
            self.discovered_parties.append(party_name)