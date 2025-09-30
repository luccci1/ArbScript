"""Base API provider class."""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional

import httpx


class BaseAPIProvider(ABC):
    """Base class for all API providers."""
    
    def __init__(self, api_key: str, base_url: str, timeout: int = 30):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)
        self.last_request_time = 0
        self.rate_limit_delay = 1.0  # seconds between requests
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def _rate_limit(self):
        """Apply rate limiting."""
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = asyncio.get_event_loop().time()
    
    @abstractmethod
    async def get_events(self, sport: str = "soccer") -> List[Dict]:
        """Get available events for a sport."""
        pass
    
    @abstractmethod
    async def get_odds(self, event_id: str) -> List[Dict]:
        """Get odds for a specific event."""
        pass
    
    @abstractmethod
    async def get_markets(self, event_id: str) -> List[str]:
        """Get available markets for an event."""
        pass
    
    def normalize_event_data(self, raw_data: Dict) -> Dict:
        """Normalize event data to standard format."""
        return {
            "event_id": raw_data.get("id"),
            "sport": raw_data.get("sport", "soccer"),
            "league": raw_data.get("league", ""),
            "home": raw_data.get("home_team", ""),
            "away": raw_data.get("away_team", ""),
            "start_time_utc": raw_data.get("start_time"),
            "status": raw_data.get("status", "upcoming")
        }
    
    def normalize_odds_data(self, raw_data: Dict) -> List[Dict]:
        """Normalize odds data to standard format."""
        normalized_odds = []
        
        for market in raw_data.get("markets", []):
            market_name = market.get("name", "ML")
            
            for outcome in market.get("outcomes", []):
                normalized_odds.append({
                    "event_id": raw_data.get("event_id"),
                    "market": market_name,
                    "outcome": outcome.get("name"),
                    "book": self.__class__.__name__,
                    "price": outcome.get("price"),
                    "commission": outcome.get("commission", 0),
                    "is_exchange": outcome.get("is_exchange", False),
                    "currency": outcome.get("currency", "GBP"),
                    "min_stake": outcome.get("min_stake", 1.0),
                    "stake_step": outcome.get("stake_step", 0.01),
                    "age_ms": raw_data.get("age_ms", 0)
                })
        
        return normalized_odds


