"""Alias service for team name matching and normalization."""

import json
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple, Optional

from rapidfuzz import fuzz, process


class AliasService:
    """Service for team name alias matching and normalization."""
    
    def __init__(self, min_fuzzy_score: int = 90):
        self.min_fuzzy_score = min_fuzzy_score
        self.aliases: Dict[str, Dict[str, List[str]]] = {}
        self.sport_tokenization_rules: Dict[str, Dict[str, str]] = {
            'soccer': {
                'remove_patterns': [r'\b(FC|CF|Club|United|City|Town|Rovers|Wanderers)\b'],
                'normalize_patterns': [
                    (r'\bMan\b', 'Manchester'),
                    (r'\bUtd\b', 'United'),
                    (r'\bSpurs\b', 'Tottenham'),
                    (r'\bGunners\b', 'Arsenal'),
                ]
            },
            'tennis': {
                'remove_patterns': [],
                'normalize_patterns': []
            },
            'basketball': {
                'remove_patterns': [r'\b(Basketball|Basket|Club)\b'],
                'normalize_patterns': []
            }
        }
    
    def load_aliases_from_file(self, file_path: Path) -> None:
        """Load aliases from JSON file."""
        if not file_path.exists():
            return
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for sport, leagues in data.items():
            if sport not in self.aliases:
                self.aliases[sport] = {}
            
            for league, teams in leagues.items():
                if league not in self.aliases[sport]:
                    self.aliases[sport][league] = {}
                
                for canonical_name, aliases in teams.items():
                    self.aliases[sport][league][canonical_name] = aliases
    
    def save_aliases_to_file(self, file_path: Path) -> None:
        """Save aliases to JSON file."""
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(self.aliases, f, indent=2, ensure_ascii=False)
    
    def add_alias(self, sport: str, league: str, canonical_name: str, alias: str) -> None:
        """Add an alias for a team."""
        if sport not in self.aliases:
            self.aliases[sport] = {}
        if league not in self.aliases[sport]:
            self.aliases[sport][league] = {}
        if canonical_name not in self.aliases[sport][league]:
            self.aliases[sport][league][canonical_name] = []
        
        if alias not in self.aliases[sport][league][canonical_name]:
            self.aliases[sport][league][canonical_name].append(alias)
    
    def normalize_team_name(self, name: str, sport: str) -> str:
        """Normalize team name using sport-specific rules."""
        if sport not in self.sport_tokenization_rules:
            return name.lower().strip()
        
        rules = self.sport_tokenization_rules[sport]
        normalized = name.strip()
        
        # Apply normalization patterns
        for pattern, replacement in rules['normalize_patterns']:
            normalized = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
        
        # Remove common words
        for pattern in rules['remove_patterns']:
            normalized = re.sub(pattern, '', normalized, flags=re.IGNORECASE)
        
        return normalized.lower().strip()
    
    def find_canonical_name(self, team_name: str, sport: str, league: str) -> Tuple[Optional[str], int]:
        """
        Find canonical name for a team.
        
        Returns:
            Tuple of (canonical_name, confidence_score)
        """
        if sport not in self.aliases or league not in self.aliases[sport]:
            return None, 0
        
        normalized_input = self.normalize_team_name(team_name, sport)
        
        # First try exact match
        for canonical, aliases in self.aliases[sport][league].items():
            if normalized_input == self.normalize_team_name(canonical, sport):
                return canonical, 100
            
            for alias in aliases:
                if normalized_input == self.normalize_team_name(alias, sport):
                    return canonical, 100
        
        # Then try fuzzy matching
        candidates = []
        for canonical, aliases in self.aliases[sport][league].items():
            # Check against canonical name
            canonical_normalized = self.normalize_team_name(canonical, sport)
            score = fuzz.ratio(normalized_input, canonical_normalized)
            if score >= self.min_fuzzy_score:
                candidates.append((canonical, score))
            
            # Check against aliases
            for alias in aliases:
                alias_normalized = self.normalize_team_name(alias, sport)
                score = fuzz.ratio(normalized_input, alias_normalized)
                if score >= self.min_fuzzy_score:
                    candidates.append((canonical, score))
        
        if candidates:
            # Return the best match
            best_canonical, best_score = max(candidates, key=lambda x: x[1])
            return best_canonical, best_score
        
        return None, 0
    
    def match_teams(self, team1: str, team2: str, sport: str, league: str) -> bool:
        """Check if two team names refer to the same team."""
        canonical1, score1 = self.find_canonical_name(team1, sport, league)
        canonical2, score2 = self.find_canonical_name(team2, sport, league)
        
        if canonical1 and canonical2:
            return canonical1 == canonical2
        
        # Fallback to direct fuzzy matching
        normalized1 = self.normalize_team_name(team1, sport)
        normalized2 = self.normalize_team_name(team2, sport)
        return fuzz.ratio(normalized1, normalized2) >= self.min_fuzzy_score
    
    def get_all_aliases(self, sport: str, league: str) -> Dict[str, List[str]]:
        """Get all aliases for a sport/league."""
        if sport not in self.aliases or league not in self.aliases[sport]:
            return {}
        return self.aliases[sport][league].copy()
    
    def create_alias_mapping(self, events: List[Dict], sport: str, league: str) -> Dict[str, str]:
        """
        Create alias mapping from a list of events.
        
        Args:
            events: List of events with 'home' and 'away' fields
            sport: Sport name
            league: League name
        
        Returns:
            Dictionary mapping team names to canonical names
        """
        team_names = set()
        for event in events:
            team_names.add(event.get('home', ''))
            team_names.add(event.get('away', ''))
        
        team_names.discard('')  # Remove empty strings
        
        mapping = {}
        for team in team_names:
            canonical, score = self.find_canonical_name(team, sport, league)
            if canonical and score >= self.min_fuzzy_score:
                mapping[team] = canonical
            else:
                # Create new canonical name
                canonical = team
                mapping[team] = canonical
                self.add_alias(sport, league, canonical, team)
        
        return mapping
    
    def validate_mapping_accuracy(self, test_events: List[Dict], sport: str, league: str) -> Dict[str, float]:
        """
        Validate mapping accuracy on test data.
        
        Returns:
            Dictionary with accuracy metrics
        """
        correct_matches = 0
        total_matches = 0
        false_positives = 0
        false_negatives = 0
        
        for event in test_events:
            home = event.get('home', '')
            away = event.get('away', '')
            expected_same = event.get('expected_same_team', False)
            
            if not home or not away:
                continue
            
            is_same = self.match_teams(home, away, sport, league)
            
            if expected_same and is_same:
                correct_matches += 1
            elif not expected_same and not is_same:
                correct_matches += 1
            elif expected_same and not is_same:
                false_negatives += 1
            elif not expected_same and is_same:
                false_positives += 1
            
            total_matches += 1
        
        accuracy = correct_matches / total_matches if total_matches > 0 else 0
        
        return {
            'accuracy': accuracy,
            'correct_matches': correct_matches,
            'total_matches': total_matches,
            'false_positives': false_positives,
            'false_negatives': false_negatives,
            'precision': correct_matches / (correct_matches + false_positives) if (correct_matches + false_positives) > 0 else 0,
            'recall': correct_matches / (correct_matches + false_negatives) if (correct_matches + false_negatives) > 0 else 0
        }


# Global alias service instance
alias_service = AliasService()
