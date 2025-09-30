"""Quote processing and normalization."""

from decimal import Decimal
from typing import Dict, List, Optional

from rapidfuzz import fuzz

from ..models.quotes import Quote


class QuoteProcessor:
    """Process and normalize betting quotes."""
    
    def __init__(self, min_fuzzy_score: int = 80):
        self.min_fuzzy_score = min_fuzzy_score
        self.team_aliases = self._load_team_aliases()
    
    def normalize_quotes(self, raw_quotes: List[Dict]) -> List[Quote]:
        """Normalize raw quotes into Quote objects."""
        normalized_quotes = []
        
        for raw_quote in raw_quotes:
            try:
                quote = self._normalize_single_quote(raw_quote)
                if quote:
                    normalized_quotes.append(quote)
            except Exception as e:
                # Log error but continue processing
                print(f"Error normalizing quote: {e}")
                continue
        
        return normalized_quotes
    
    def _normalize_single_quote(self, raw_quote: Dict) -> Optional[Quote]:
        """Normalize a single raw quote."""
        # Extract and validate required fields
        event_id = raw_quote.get("event_id")
        market = raw_quote.get("market", "ML")
        outcome = raw_quote.get("outcome")
        book = raw_quote.get("book")
        price = raw_quote.get("price")
        
        if not all([event_id, outcome, book, price]):
            return None
        
        # Convert price to Decimal
        try:
            price_decimal = Decimal(str(price))
        except (ValueError, TypeError):
            return None
        
        # Calculate net price (accounting for commission)
        commission = Decimal(str(raw_quote.get("commission", "0")))
        net_price = price_decimal * (Decimal("1") - commission)
        
        # Extract other fields with defaults
        is_exchange = raw_quote.get("is_exchange", False)
        currency = raw_quote.get("currency", "GBP")
        min_stake = Decimal(str(raw_quote.get("min_stake", "1.00")))
        stake_step = Decimal(str(raw_quote.get("stake_step", "0.01")))
        age_ms = raw_quote.get("age_ms", 0)
        
        return Quote(
            event_id=event_id,
            market=market,
            outcome=outcome,
            book=book,
            price=price_decimal,
            net_price=net_price,
            commission=commission,
            is_exchange=is_exchange,
            currency=currency,
            min_stake=min_stake,
            stake_step=stake_step,
            age_ms=age_ms
        )
    
    def match_team_names(self, team1: str, team2: str) -> bool:
        """Check if two team names refer to the same team using fuzzy matching."""
        # Direct match
        if team1.lower() == team2.lower():
            return True
        
        # Check against aliases
        team1_aliases = self.team_aliases.get(team1.lower(), [team1])
        team2_aliases = self.team_aliases.get(team2.lower(), [team2])
        
        for alias1 in team1_aliases:
            for alias2 in team2_aliases:
                if fuzz.ratio(alias1.lower(), alias2.lower()) >= self.min_fuzzy_score:
                    return True
        
        return False
    
    def _load_team_aliases(self) -> Dict[str, List[str]]:
        """Load team name aliases for fuzzy matching."""
        # This would typically load from a database or config file
        # For now, return a basic example
        return {
            "manchester united": ["man utd", "manchester utd", "manchester united fc"],
            "manchester city": ["man city", "manchester city fc"],
            "real madrid": ["real madrid cf", "real madrid club"],
            "barcelona": ["fc barcelona", "barcelona fc"],
            "bayern munich": ["bayern", "fc bayern", "bayern munchen"],
        }
    
    def convert_odds_format(self, odds: float, from_format: str, to_format: str = "decimal") -> Decimal:
        """Convert odds between different formats."""
        if from_format == to_format:
            return Decimal(str(odds))
        
        if from_format == "fractional":
            # Convert fractional to decimal
            if "/" in str(odds):
                numerator, denominator = map(float, str(odds).split("/"))
                decimal_odds = (numerator / denominator) + 1
            else:
                decimal_odds = float(odds) + 1
        elif from_format == "american":
            # Convert American to decimal
            if odds > 0:
                decimal_odds = (odds / 100) + 1
            else:
                decimal_odds = (100 / abs(odds)) + 1
        else:
            decimal_odds = float(odds)
        
        return Decimal(str(decimal_odds)).quantize(Decimal("0.001"))


