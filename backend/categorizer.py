from pathlib import Path
import json
import logging
from typing import Optional, Tuple, Dict
from collections import Counter
import pandas as pd

from config_loader import ConfigurationLoader
from cleaner import DescriptionCleaner
from matcher import PartyMatcher

class BankStatementCategorizer:
    """Main categorizer class that orchestrates the categorization process."""
    
    def __init__(
        self,
        similarity_threshold: int = 80,
        custom_terms_path: Optional[Path] = None,
        known_parties_path: Optional[Path] = None,
        use_database: bool = False,
        database_path: Optional[Path] = None
    ):
        """Initialize the categorizer."""
        # Load configurations
        patterns, stop_words = ConfigurationLoader.load_custom_terms(custom_terms_path)
              
        # Database setup
        self.use_database = use_database
        self.db = None
        if use_database:
            from database import Database
            self.db = Database(database_path or 'data.db')

        # Load known parties from JSON and/or database
        aliases, canonical = ConfigurationLoader.load_known_parties(
            known_parties_path, 
            self.db
        )
        
        # Initialize components
        self.cleaner = DescriptionCleaner(patterns, stop_words)
        self.matcher = PartyMatcher(similarity_threshold)
        self.matcher.set_known_parties(aliases, canonical)
        
        self.transaction_mappings: Dict[int, str] = {}
        self.alias_mappings: Dict[int, Tuple[str, float]] = {}  # Track aliases with confidence scores
        

    
    def categorize(self, df: pd.DataFrame, description_column: str = 'Description') -> pd.DataFrame:
        """Categorize all transactions in the dataframe."""
        if description_column not in df.columns:
            available = ', '.join(df.columns)
            raise ValueError(
                f"Column '{description_column}' not found. Available columns: {available}"
            )
        
        logging.info("Starting categorization process")
        result_df = df.copy()
        
        # Process each transaction
        for idx, description in enumerate(df[description_column]):
            if (idx + 1) % 100 == 0:
                logging.info(f"Processing transaction {idx + 1}/{len(df)}")
            
            # Clean and extract party name
            cleaned = self.cleaner.clean(description)
            extracted = self.cleaner.extract_party_name(cleaned)
            
            if extracted == "UNKNOWN":
                self.transaction_mappings[idx] = "UNKNOWN"
                continue
            
            # Find or create party mapping
            matched = self.matcher.find_match(extracted)
            
            if matched:
                # Get the confidence score from the last match
                confidence = self.matcher.last_match_score / 100.0 if hasattr(self.matcher, 'last_match_score') else 1.0
                self.transaction_mappings[idx] = matched
                # Store the alias mapping with confidence
                if extracted != matched:  # Only store if it's actually an alias
                    self.alias_mappings[idx] = (extracted, confidence)
            else:
                self.matcher.add_discovered_party(extracted)
                self.transaction_mappings[idx] = extracted
        
        # Apply mappings
        result_df['Other_Party'] = [
            self.transaction_mappings.get(i, "UNKNOWN") 
            for i in range(len(df))
        ]
        
        self._log_statistics(result_df)
        return result_df
    
    def _log_statistics(self, df: pd.DataFrame) -> None:
        """Log categorization statistics."""
        total_parties = len(self.matcher.canonical_parties) + len(self.matcher.discovered_parties)
        party_counts = Counter(df['Other_Party'].values)
        
        logging.info(f"Categorization complete: {len(df)} transactions")
        logging.info(f"Unique parties identified: {total_parties}")
        logging.info(f"Pre-defined parties: {len(self.matcher.canonical_parties)}")
        logging.info(f"Newly discovered parties: {len(self.matcher.discovered_parties)}")
        
        logging.info("Top 10 most frequent parties:")
        for party, count in party_counts.most_common(10):
            logging.info(f"  {party}: {count} transactions")
    
    def export_parties(self, df: pd.DataFrame, output_path: Path) -> None:
        """
        Export all identified parties to JSON file.
        
        Args:
            df: Categorized DataFrame with Other_Party column
            output_path: Path for output JSON file
        """
        if 'Other_Party' not in df.columns:
            logging.error("No 'Other_Party' column found")
            return
        
        # Build reverse mapping of discovered aliases
        description_to_party = {}
        for idx, desc in enumerate(df['Description']):
            party = self.transaction_mappings.get(idx)
            if party and party != "UNKNOWN":
                cleaned = self.cleaner.clean(desc)
                if cleaned and cleaned != party:
                    if party not in description_to_party:
                        description_to_party[party] = set()
                    description_to_party[party].add(cleaned)
        
        # Build parties list
        party_counts = Counter(df['Other_Party'].values)
        parties_data = []
        
        # Add existing known parties
        processed_parties = set()
        for canonical in self.matcher.canonical_parties:
            if canonical in party_counts and canonical != "UNKNOWN":
                aliases = [
                    alias for alias, canon in self.matcher.known_aliases.items()
                    if canon == canonical and alias != canonical
                ]
                parties_data.append({
                    "name": canonical,
                    "aliases": sorted(set(aliases)),
                    "transaction_count": party_counts[canonical]
                })
                processed_parties.add(canonical)
        
        # Add newly discovered parties
        for party in self.matcher.discovered_parties:
            if party in party_counts and party != "UNKNOWN" and party not in processed_parties:
                # Find potential aliases from descriptions
                potential_aliases = list(description_to_party.get(party, set()))
                parties_data.append({
                    "name": party,
                    "aliases": sorted(potential_aliases)[:10],  # Limit to 10 most common
                    "transaction_count": party_counts[party]
                })
        
        # Sort by transaction count
        parties_data.sort(key=lambda x: x['transaction_count'], reverse=True)
        
        # Create output structure
        output = {
            "parties": parties_data,
            "metadata": {
                "total_parties": len(parties_data),
                "total_transactions": len(df),
                "generated_date": pd.Timestamp.now().isoformat()
            }
        }
        
        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        logging.info(f"Exported {len(parties_data)} parties to {output_path}")

    def save_to_database(self, df: pd.DataFrame) -> None:
        """Save categorized transactions and aliases to database."""
        if not self.db:
            logging.warning("Database not initialized")
            return
        
        # First, do the bulk insert of transactions
        self.db.bulk_insert_transactions(df)
        
        logging.info("Transactions and aliases saved to database")