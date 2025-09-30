"""The Odds API integration."""

from typing import Dict, List

from .base import BaseAPIProvider


class OddsAPI(BaseAPIProvider):
    """The Odds API provider."""
    
    def __init__(self, api_key: str):
        super().__init__(api_key, "https://api.the-odds-api.com/v4")
        self.rate_limit_delay = 0.1  # 10 requests per second
    
    async def get_events(self, sport: str = "soccer") -> List[Dict]:
        """Get available events for a sport."""
        url = f"{self.base_url}/sports/{sport}/events"
        params = {
            "apiKey": self.api_key,
            "all": "true"
        }
        
        try:
            await self._rate_limit()
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            
            result = response.json()
            events = []
            
            for event in result:
                events.append({
                    "id": event.get("id"),
                    "sport": event.get("sport_key", sport),
                    "league": event.get("sport_title", ""),
                    "home_team": event.get("home_team", ""),
                    "away_team": event.get("away_team", ""),
                    "start_time": event.get("commence_time"),
                    "status": "upcoming"
                })
            
            return events
        except Exception as e:
            print(f"Error fetching Odds API events: {e}")
            return []
    
    async def get_odds(self, event_id: str) -> List[Dict]:
        """Get odds for a specific event."""
        # The Odds API doesn't support getting odds for a specific event
        # We need to get all odds and filter
        return await self.get_all_odds()
    
    async def get_all_odds(self, sport: str = "soccer") -> List[Dict]:
        """Get all odds for a sport."""
        url = f"{self.base_url}/sports/{sport}/odds"
        params = {
            "apiKey": self.api_key,
            "regions": "uk,us",
            "markets": "h2h",
            "oddsFormat": "decimal",
            "dateFormat": "iso"
        }
        
        try:
            await self._rate_limit()
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            
            result = response.json()
            all_odds = []
            
            for event in result:
                event_id = event.get("id")
                home_team = event.get("home_team")
                away_team = event.get("away_team")
                
                for bookmaker in event.get("bookmakers", []):
                    book_name = bookmaker.get("title")
                    
                    for market in bookmaker.get("markets", []):
                        market_name = market.get("key", "ML")
                        
                        for outcome in market.get("outcomes", []):
                            all_odds.append({
                                "event_id": event_id,
                                "market": market_name,
                                "outcome": outcome.get("name"),
                                "book": book_name,
                                "price": outcome.get("price"),
                                "commission": 0.0,  # Bookmakers don't charge commission
                                "is_exchange": False,
                                "currency": "GBP",
                                "min_stake": 1.0,
                                "stake_step": 0.01,
                                "age_ms": 0
                            })
            
            return all_odds
        except Exception as e:
            print(f"Error fetching Odds API odds: {e}")
            return []
    
    async def get_markets(self, event_id: str) -> List[str]:
        """Get available markets for an event."""
        return ["ML"]  # Simplified for now


