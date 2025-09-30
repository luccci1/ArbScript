"""Base ingestion service with circuit breaker pattern."""

import asyncio
import json
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional, Any

import httpx
import redis.asyncio as redis
from sqlalchemy import select, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..data.database import get_database_manager
from ..data.redis_client import get_redis_client
from ..models.v2 import Event, Market, Quote, FxRate


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker implementation for API resilience."""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.failure_count = 0
        self.last_failure_time = None
        self.state = CircuitState.CLOSED
    
    def can_execute(self) -> bool:
        """Check if the circuit breaker allows execution."""
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.OPEN:
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                return True
            return False
        else:  # HALF_OPEN
            return True
    
    def record_success(self):
        """Record successful execution."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED
    
    def record_failure(self):
        """Record failed execution."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN


class BaseIngestor(ABC):
    """Base class for all ingestion services."""
    
    def __init__(
        self,
        provider_name: str,
        api_key: str,
        base_url: str,
        rate_limit_delay: float = 1.0,
        max_retries: int = 3
    ):
        self.provider_name = provider_name
        self.api_key = api_key
        self.base_url = base_url
        self.rate_limit_delay = rate_limit_delay
        self.max_retries = max_retries
        
        self.circuit_breaker = CircuitBreaker()
        self.last_request_time = 0
        self.client = httpx.AsyncClient(timeout=30.0)
        self.redis_client = get_redis_client()
        
        # Database manager
        self.db_manager = get_database_manager()
    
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
    
    async def _make_request(self, method: str, url: str, **kwargs) -> httpx.Response:
        """Make HTTP request with circuit breaker and retries."""
        if not self.circuit_breaker.can_execute():
            raise Exception(f"Circuit breaker is OPEN for {self.provider_name}")
        
        for attempt in range(self.max_retries):
            try:
                await self._rate_limit()
                response = await self.client.request(method, url, **kwargs)
                response.raise_for_status()
                self.circuit_breaker.record_success()
                return response
            except Exception as e:
                if attempt == self.max_retries - 1:
                    self.circuit_breaker.record_failure()
                    raise e
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
    
    async def _store_quotes(self, quotes: List[Dict[str, Any]]):
        """Store quotes in database and Redis Stream."""
        if not quotes:
            return
        
        # Store in Redis Stream for real-time processing
        for quote in quotes:
            await self.redis_client.xadd(
                "quotes_raw",
                quote,
                maxlen=10000  # Keep last 10k quotes
            )
        
        # Store in PostgreSQL
        async with self.db_manager.async_session_maker() as session:
            try:
                # Upsert events
                for quote in quotes:
                    event_data = quote.get("event", {})
                    if event_data:
                        await self._upsert_event(session, event_data, quote.get("source_keys", {}))
                
                # Upsert markets
                for quote in quotes:
                    market_data = quote.get("market", {})
                    if market_data:
                        await self._upsert_market(session, market_data, quote.get("event_id"))
                
                # Insert quotes
                quote_records = []
                for quote in quotes:
                    quote_record = {
                        "event_id": quote.get("event_id"),
                        "market_id": quote.get("market_id"),
                        "provider": self.provider_name,
                        "book": quote.get("book", self.provider_name),
                        "outcome": quote.get("outcome"),
                        "price_dec": Decimal(str(quote.get("price_dec", 0))),
                        "net_price_dec": Decimal(str(quote.get("net_price_dec", 0))),
                        "commission": Decimal(str(quote.get("commission", 0))),
                        "is_exchange": quote.get("is_exchange", False),
                        "currency": quote.get("currency", "GBP"),
                        "min_stake": Decimal(str(quote.get("min_stake", 1.0))),
                        "stake_step": Decimal(str(quote.get("stake_step", 0.01))),
                        "age_ms": quote.get("age_ms", 0),
                        "ts_collected": datetime.now(timezone.utc)
                    }
                    quote_records.append(quote_record)
                
                if quote_records:
                    await session.execute(
                        insert(Quote).values(quote_records)
                    )
                
                await session.commit()
                
            except Exception as e:
                await session.rollback()
                raise e
    
    async def _upsert_event(self, session: AsyncSession, event_data: Dict, source_keys: Dict):
        """Upsert event in database."""
        event_id = event_data.get("event_id")
        if not event_id:
            return
        
        # Check if event exists
        result = await session.execute(
            select(Event).where(Event.event_id == event_id)
        )
        existing_event = result.scalar_one_or_none()
        
        if not existing_event:
            # Create new event
            event = Event(
                event_id=event_id,
                sport=event_data.get("sport", "soccer"),
                league=event_data.get("league", ""),
                home=event_data.get("home", ""),
                away=event_data.get("away", ""),
                start_time_utc=datetime.fromisoformat(event_data.get("start_time_utc", "2024-01-01T00:00:00Z")),
                source_keys=source_keys
            )
            session.add(event)
    
    async def _upsert_market(self, session: AsyncSession, market_data: Dict, event_id: str):
        """Upsert market in database."""
        market_id = market_data.get("market_id")
        if not market_id or not event_id:
            return
        
        # Check if market exists
        result = await session.execute(
            select(Market).where(Market.market_id == market_id)
        )
        existing_market = result.scalar_one_or_none()
        
        if not existing_market:
            # Create new market
            market = Market(
                market_id=market_id,
                event_id=event_id,
                market_type=market_data.get("type", "ml"),
                line=market_data.get("line"),
                side=market_data.get("side"),
                status=market_data.get("status", "open")
            )
            session.add(market)
    
    @abstractmethod
    async def fetch_events(self, sport: str = "soccer") -> List[Dict[str, Any]]:
        """Fetch events from the provider."""
        pass
    
    @abstractmethod
    async def fetch_odds(self, event_id: str) -> List[Dict[str, Any]]:
        """Fetch odds for a specific event."""
        pass
    
    async def ingest(self, sport: str = "soccer"):
        """Main ingestion loop."""
        try:
            # Fetch events
            events = await self.fetch_events(sport)
            
            # Fetch odds for each event
            all_quotes = []
            for event in events:
                event_id = event.get("event_id")
                if event_id:
                    quotes = await self.fetch_odds(event_id)
                    all_quotes.extend(quotes)
            
            # Store all data
            await self._store_quotes(all_quotes)
            
        except Exception as e:
            print(f"Error in {self.provider_name} ingestion: {e}")
            raise e


