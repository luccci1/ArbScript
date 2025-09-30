"""Acceptance tests for alias matching accuracy."""

import pytest

from src.arbitrage.core.alias_service import AliasService


class TestAliasAccuracy:
    """Test alias matching accuracy."""
    
    @pytest.fixture
    def alias_service(self):
        """Create alias service for testing."""
        service = AliasService(min_fuzzy_score=90)
        
        # Add test aliases
        service.add_alias('soccer', 'EPL', 'Manchester United', 'Man Utd')
        service.add_alias('soccer', 'EPL', 'Manchester United', 'Manchester Utd')
        service.add_alias('soccer', 'EPL', 'Manchester United', 'Man United')
        service.add_alias('soccer', 'EPL', 'Arsenal', 'Gunners')
        service.add_alias('soccer', 'EPL', 'Arsenal', 'Arsenal FC')
        service.add_alias('soccer', 'EPL', 'Tottenham Hotspur', 'Spurs')
        service.add_alias('soccer', 'EPL', 'Tottenham Hotspur', 'Tottenham')
        
        return service
    
    def test_exact_match(self, alias_service):
        """Test exact alias matching."""
        canonical, score = alias_service.find_canonical_name('Man Utd', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score == 100
    
    def test_fuzzy_match(self, alias_service):
        """Test fuzzy alias matching."""
        canonical, score = alias_service.find_canonical_name('Man Utd', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score >= 90
    
    def test_team_matching(self, alias_service):
        """Test team matching accuracy."""
        # Test cases: (team1, team2, expected_same)
        test_cases = [
            ('Manchester United', 'Man Utd', True),
            ('Arsenal', 'Gunners', True),
            ('Tottenham Hotspur', 'Spurs', True),
            ('Manchester United', 'Arsenal', False),
            ('Man Utd', 'Gunners', False),
        ]
        
        for team1, team2, expected_same in test_cases:
            is_same = alias_service.match_teams(team1, team2, 'soccer', 'EPL')
            assert is_same == expected_same, f"Failed for {team1} vs {team2}"
    
    def test_accuracy_validation(self, alias_service):
        """Test accuracy validation on test dataset."""
        # Create test events with known relationships
        test_events = [
            {'home': 'Manchester United', 'away': 'Man Utd', 'expected_same_team': True},
            {'home': 'Arsenal', 'away': 'Gunners', 'expected_same_team': True},
            {'home': 'Tottenham Hotspur', 'away': 'Spurs', 'expected_same_team': True},
            {'home': 'Manchester United', 'away': 'Arsenal', 'expected_same_team': False},
            {'home': 'Man Utd', 'away': 'Gunners', 'expected_same_team': False},
            {'home': 'Chelsea', 'away': 'Chelsea FC', 'expected_same_team': True},
        ]
        
        metrics = alias_service.validate_mapping_accuracy(test_events, 'soccer', 'EPL')
        
        # Should achieve high accuracy
        assert metrics['accuracy'] >= 0.99, f"Accuracy {metrics['accuracy']} below 99%"
        assert metrics['precision'] >= 0.99, f"Precision {metrics['precision']} below 99%"
        assert metrics['recall'] >= 0.99, f"Recall {metrics['recall']} below 99%"
    
    def test_sport_specific_normalization(self, alias_service):
        """Test sport-specific normalization rules."""
        # Test soccer normalization
        normalized = alias_service.normalize_team_name('Manchester United FC', 'soccer')
        assert 'fc' not in normalized.lower()
        assert 'manchester' in normalized.lower()
        
        # Test basketball normalization
        normalized = alias_service.normalize_team_name('Lakers Basketball Club', 'basketball')
        assert 'basketball' not in normalized.lower()
        assert 'club' not in normalized.lower()
    
    def test_unknown_teams(self, alias_service):
        """Test handling of unknown teams."""
        canonical, score = alias_service.find_canonical_name('Unknown Team', 'soccer', 'EPL')
        assert canonical is None
        assert score == 0
    
    def test_case_insensitive_matching(self, alias_service):
        """Test case insensitive matching."""
        canonical, score = alias_service.find_canonical_name('man utd', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score >= 90
    
    def test_whitespace_handling(self, alias_service):
        """Test whitespace handling in team names."""
        canonical, score = alias_service.find_canonical_name('  Man Utd  ', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score >= 90


