"""Betfair Exchange API integration."""

import json
from typing import Dict, List, Optional

from .base import BaseAPIProvider


class BetfairAPI(BaseAPIProvider):
    """Betfair Exchange API provider."""
    
    def __init__(self, api_key: str, username: str, password: str, app_key: str):
        super().__init__(api_key, "https://api.betfair.com/exchange/betting/rest/v1.0")
        self.username = username
        self.password = password
        self.app_key = app_key
        self.session_token = None
        self.rate_limit_delay = 0.1  # Betfair allows 200 requests per second
    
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
            response = await self.client.post(auth_url, data=data, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "SUCCESS":
                self.session_token = result.get("token")
                return True
            return False
        except Exception as e:
            print(f"Betfair authentication failed: {e}")
            return False
    
    async def get_events(self, sport: str = "soccer") -> List[Dict]:
        """Get available events for a sport."""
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
            await self._rate_limit()
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            events = []
            
            for event in result:
                events.append({
                    "id": event.get("event", {}).get("id"),
                    "sport": sport,
                    "league": event.get("event", {}).get("name", ""),
                    "home_team": event.get("event", {}).get("name", "").split(" v ")[0] if " v " in event.get("event", {}).get("name", "") else "",
                    "away_team": event.get("event", {}).get("name", "").split(" v ")[1] if " v " in event.get("event", {}).get("name", "") else "",
                    "start_time": event.get("event", {}).get("openDate"),
                    "status": "upcoming"
                })
            
            return events
        except Exception as e:
            print(f"Error fetching Betfair events: {e}")
            return []
    
    async def get_odds(self, event_id: str) -> List[Dict]:
        """Get odds for a specific event."""
        if not self.session_token:
            await self.authenticate()
        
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
            await self._rate_limit()
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
            result = response.json()
            odds = []
            
            for market in result:
                market_id = market.get("marketId")
                market_name = market.get("marketName", "ML")
                
                # Get market prices
                prices = await self._get_market_prices(market_id)
                
                for runner in market.get("runners", []):
                    runner_id = runner.get("id")
                    runner_name = runner.get("name")
                    
                    if runner_id in prices:
                        price_data = prices[runner_id]
                        odds.append({
                            "event_id": event_id,
                            "market": market_name,
                            "outcome": runner_name,
                            "book": "Betfair",
                            "price": price_data.get("price", 0),
                            "commission": 0.05,  # 5% commission for Betfair
                            "is_exchange": True,
                            "currency": "GBP",
                            "min_stake": 2.0,
                            "stake_step": 0.01,
                            "age_ms": 0
                        })
            
            return odds
        except Exception as e:
            print(f"Error fetching Betfair odds: {e}")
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
            await self._rate_limit()
            response = await self.client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            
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
            print(f"Error fetching Betfair prices: {e}")
            return {}
    
    async def get_markets(self, event_id: str) -> List[str]:
        """Get available markets for an event."""
        return ["ML"]  # Simplified for now


