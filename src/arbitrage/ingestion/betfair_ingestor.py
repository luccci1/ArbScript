"""Betfair Exchange API ingestion service."""

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Any

from .base import BaseIngestor


class BetfairIngestor(BaseIngestor):
    """Betfair Exchange API ingestor."""
    
    def __init__(
        self,
        api_key: str,
        username: str,
        password: str,
        app_key: str
    ):
        super().__init__(
            provider_name="Betfair",
            api_key=api_key,
            base_url="https://api.betfair.com/exchange/betting/rest/v1.0",
            rate_limit_delay=0.1  # 200 requests per second
        )
        self.username = username
        self.password = password
        self.app_key = app_key
        self.session_token = None
    
    async def authenticate(self) -> bool:
        """Authenticate with Betfair API."""
        auth_url = "https://identitysso.betfair.com/api/login"
        
        data = {
            "username": self.username,
            "password": self.password
        }
        
        headers = {
            "X-Application": self.app_key,
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        try:
            response = await self._make_request("POST", auth_url, data=data, headers=headers)
            result = response.json()
            
            if result.get("status") == "SUCCESS":
                self.session_token = result.get("token")
                return True
            return False
        except Exception as e:
            print(f"Betfair authentication failed: {e}")
            return False
    
    async def fetch_events(self, sport: str = "soccer") -> List[Dict[str, Any]]:
        """Fetch events from Betfair."""
        if not self.session_token:
            await self.authenticate()
        
        # Map sport names to Betfair event type IDs
        sport_mapping = {
            "soccer": "1",
            "tennis": "2",
            "basketball": "4",
            "american_football": "6422"
        }
        
        event_type_id = sport_mapping.get(sport, "1")
        
        url = f"{self.base_url}/listEvents"
        headers = {
            "X-Application": self.app_key,
            "X-Authentication": self.session_token,
            "Content-Type": "application/json"
        }
        
        payload = {
            "filter": {
                "eventTypeIds": [event_type_id],
                "marketStartTime": {
                    "from": "2024-01-01T00:00:00Z",
                    "to": "2024-12-31T23:59:59Z"
                }
            }
        }
        
        try:
            response = await self._make_request("POST", url, json=payload, headers=headers)
            result = response.json()
            
            events = []
            for event in result:
                event_name = event.get("event", {}).get("name", "")
                home_team, away_team = self._parse_team_names(event_name)
                
                event_id = str(uuid.uuid4())  # Generate UUID for our system
                
                events.append({
                    "event_id": event_id,
                    "sport": sport,
                    "league": event.get("event", {}).get("name", ""),
                    "home": home_team,
                    "away": away_team,
                    "start_time_utc": event.get("event", {}).get("openDate"),
                    "source_keys": {
                        "betfair": event.get("event", {}).get("id")
                    }
                })
            
            return events
        except Exception as e:
            print(f"Error fetching Betfair events: {e}")
            return []
    
    async def fetch_odds(self, event_id: str) -> List[Dict[str, Any]]:
        """Fetch odds for a specific event."""
        if not self.session_token:
            await self.authenticate()
        
        # Get market catalogue
        markets = await self._get_market_catalogue(event_id)
        
        all_quotes = []
        for market in markets:
            market_id = market.get("marketId")
            market_name = market.get("marketName", "ML")
            
            # Get market prices
            prices = await self._get_market_prices(market_id)
            
            # Generate our market ID
            our_market_id = str(uuid.uuid4())
            
            for runner in market.get("runners", []):
                runner_id = runner.get("id")
                runner_name = runner.get("name")
                
                if runner_id in prices:
                    price_data = prices[runner_id]
                    price = price_data.get("price", 0)
                    commission = 0.05  # 5% commission for Betfair
                    net_price = price * (1 - commission)
                    
                    # Map outcome names
                    outcome = self._map_outcome(runner_name, market_name)
                    
                    quote = {
                        "event_id": event_id,
                        "market_id": our_market_id,
                        "event": {
                            "event_id": event_id,
                            "sport": "soccer",
                            "league": "",
                            "home": "",
                            "away": "",
                            "start_time_utc": datetime.now(timezone.utc).isoformat()
                        },
                        "market": {
                            "market_id": our_market_id,
                            "type": self._map_market_type(market_name),
                            "line": None,
                            "side": None,
                            "status": "open"
                        },
                        "outcome": outcome,
                        "book": "Betfair",
                        "price_dec": price,
                        "net_price_dec": net_price,
                        "commission": commission,
                        "is_exchange": True,
                        "currency": "GBP",
                        "min_stake": 2.0,
                        "stake_step": 0.01,
                        "age_ms": 0,
                        "source_keys": {
                            "betfair": event_id
                        }
                    }
                    all_quotes.append(quote)
        
        return all_quotes
    
    async def _get_market_catalogue(self, event_id: str) -> List[Dict]:
        """Get market catalogue for an event."""
        url = f"{self.base_url}/listMarketCatalogue"
        headers = {
            "X-Application": self.app_key,
            "X-Authentication": self.session_token,
            "Content-Type": "application/json"
        }
        
        payload = {
            "filter": {
                "eventIds": [event_id],
                "marketTypeCodes": ["MATCH_ODDS"]
            },
            "marketProjection": ["RUNNER_DESCRIPTION", "MARKET_DESCRIPTION"],
            "maxResults": 100
        }
        
        try:
            response = await self._make_request("POST", url, json=payload, headers=headers)
            return response.json()
        except Exception as e:
            print(f"Error fetching market catalogue: {e}")
            return []
    
    async def _get_market_prices(self, market_id: str) -> Dict:
        """Get current market prices."""
        url = f"{self.base_url}/listMarketBook"
        headers = {
            "X-Application": self.app_key,
            "X-Authentication": self.session_token,
            "Content-Type": "application/json"
        }
        
        payload = {
            "marketIds": [market_id],
            "priceProjection": {
                "priceData": ["EX_BEST_OFFERS"]
            }
        }
        
        try:
            response = await self._make_request("POST", url, json=payload, headers=headers)
            result = response.json()
            
            prices = {}
            for market in result:
                for runner in market.get("runners", []):
                    runner_id = runner.get("id")
                    best_back = runner.get("ex", {}).get("availableToBack", [])
                    
                    if best_back:
                        prices[runner_id] = {
                            "price": best_back[0].get("price", 0)
                        }
            
            return prices
        except Exception as e:
            print(f"Error fetching market prices: {e}")
            return {}
    
    def _parse_team_names(self, event_name: str) -> tuple[str, str]:
        """Parse team names from event name."""
        if " v " in event_name:
            parts = event_name.split(" v ")
            return parts[0].strip(), parts[1].strip()
        return "", ""
    
    def _map_outcome(self, runner_name: str, market_name: str) -> str:
        """Map runner name to outcome code."""
        if "Home" in runner_name or "1" in runner_name:
            return "1"
        elif "Away" in runner_name or "2" in runner_name:
            return "2"
        elif "Draw" in runner_name or "X" in runner_name:
            return "X"
        return runner_name
    
    def _map_market_type(self, market_name: str) -> str:
        """Map market name to market type."""
        if "MATCH_ODDS" in market_name:
            return "1x2"
        elif "OVER_UNDER" in market_name:
            return "totals"
        return "ml"


async def main():
    """Main entry point for Betfair ingestor."""
    import os
    
    ingestor = BetfairIngestor(
        api_key=os.getenv("BETFAIR_API_KEY", ""),
        username=os.getenv("BETFAIR_USERNAME", ""),
        password=os.getenv("BETFAIR_PASSWORD", ""),
        app_key=os.getenv("BETFAIR_APP_KEY", "")
    )
    
    async with ingestor:
        await ingestor.ingest("soccer")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())


