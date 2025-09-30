"""The Odds API ingestion service with proper error handling."""

import asyncio
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Any, Optional

import httpx
from sqlalchemy import select, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.canonical import CanonicalEvent, CanonicalMarket, CanonicalQuote, create_upsert_key
from ..core.alias_service import alias_service
from .base import BaseIngestor


class OddsApiIngestor(BaseIngestor):
    """The Odds API ingestor with proper error handling and idempotent upserts."""
    
    def __init__(self, api_key: str):
        super().__init__(
            provider_name="OddsAPI",
            api_key=api_key,
            base_url="https://api.the-odds-api.com/v4",
            rate_limit_delay=0.1  # 10 requests per second
        )
        self.quota_remaining = None
        self.quota_reset = None
    
    async def fetch_events(self, sport: str = "soccer") -> List[Dict[str, Any]]:
        """Fetch events from The Odds API."""
        url = f"{self.base_url}/sports/{sport}/events"
        params = {
            "apiKey": self.api_key,
            "all": "true"
        }
        
        try:
            response = await self._make_request("GET", url, params=params)
            result = response.json()
            
            # Update quota info
            self.quota_remaining = int(response.headers.get('X-Requests-Remaining', 0))
            self.quota_reset = int(response.headers.get('X-Requests-Reset', 0))
            
            events = []
            for event in result:
                event_id = str(uuid.uuid4())
                
                # Use alias service to normalize team names
                home_canonical, _ = alias_service.find_canonical_name(
                    event.get('home_team', ''), sport, event.get('sport_title', '')
                )
                away_canonical, _ = alias_service.find_canonical_name(
                    event.get('away_team', ''), sport, event.get('sport_title', '')
                )
                
                events.append({
                    "event_id": event_id,
                    "sport": event.get('sport_key', sport),
                    "league": event.get('sport_title', ''),
                    "home": home_canonical or event.get('home_team', ''),
                    "away": away_canonical or event.get('away_team', ''),
                    "start_time_utc": event.get('commence_time'),
                    "source_keys": {
                        "odds_api": event.get('id')
                    }
                })
            
            return events
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                # Rate limited - wait and retry
                retry_after = int(e.response.headers.get('Retry-After', 60))
                await asyncio.sleep(retry_after)
                return await self.fetch_events(sport)
            elif e.response.status_code == 401:
                raise Exception("Invalid API key")
            else:
                raise Exception(f"HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            print(f"Error fetching Odds API events: {e}")
            return []
    
    async def fetch_odds(self, event_id: str) -> List[Dict[str, Any]]:
        """Fetch odds for a specific event."""
        # The Odds API doesn't support single event odds, so we fetch all and filter
        return await self.fetch_all_odds()
    
    async def fetch_all_odds(self, sport: str = "soccer") -> List[Dict[str, Any]]:
        """Fetch all odds for a sport."""
        url = f"{self.base_url}/sports/{sport}/odds"
        params = {
            "apiKey": self.api_key,
            "regions": "uk,us",
            "markets": "h2h",
            "oddsFormat": "decimal",
            "dateFormat": "iso"
        }
        
        try:
            response = await self._make_request("GET", url, params=params)
            result = response.json()
            
            # Update quota info
            self.quota_remaining = int(response.headers.get('X-Requests-Remaining', 0))
            self.quota_reset = int(response.headers.get('X-Requests-Reset', 0))
            
            all_quotes = []
            for event in result:
                event_id = str(uuid.uuid4())
                market_id = str(uuid.uuid4())
                
                # Create canonical event
                canonical_event = CanonicalEvent(
                    event_id=event_id,
                    sport=event.get('sport_key', sport),
                    league=event.get('sport_title', ''),
                    home=event.get('home_team', ''),
                    away=event.get('away_team', ''),
                    start_time_utc=datetime.fromisoformat(event.get('commence_time', '2024-01-01T00:00:00Z')),
                    source_keys={"odds_api": event.get('id')}
                )
                
                # Create canonical market
                canonical_market = CanonicalMarket(
                    market_id=market_id,
                    event_id=event_id,
                    market_type="1x2",
                    line=None,
                    side=None,
                    status="open"
                )
                
                for bookmaker in event.get('bookmakers', []):
                    book_name = bookmaker.get('title', 'Unknown')
                    
                    for market in bookmaker.get('markets', []):
                        market_name = market.get('key', 'h2h')
                        
                        for outcome in market.get('outcomes', []):
                            # Create canonical quote
                            price = Decimal(str(outcome.get('price', 0)))
                            commission = Decimal('0.0')  # Bookmakers don't charge commission
                            net_price = price * (1 - commission)
                            
                            # Map outcome names
                            outcome_name = self._map_outcome_name(outcome.get('name', ''))
                            
                            canonical_quote = CanonicalQuote(
                                event_id=event_id,
                                market_id=market_id,
                                provider=self.provider_name,
                                book=book_name,
                                outcome=outcome_name,
                                price_dec=price,
                                net_price_dec=net_price,
                                commission=commission,
                                is_exchange=False,
                                currency="GBP",
                                min_stake=Decimal('1.00'),
                                stake_step=Decimal('0.01'),
                                age_ms=0
                            )
                            
                            # Validate quote
                            issues = self._validate_quote(canonical_quote)
                            if issues:
                                print(f"Quote validation issues: {issues}")
                                continue
                            
                            # Create upsert key for idempotency
                            upsert_key = create_upsert_key(
                                self.provider_name,
                                event.get('id', ''),
                                market_name,
                                outcome_name,
                                int(datetime.now().timestamp() * 1000)
                            )
                            
                            quote_data = {
                                "upsert_key": upsert_key,
                                "event": canonical_event.dict(),
                                "market": canonical_market.dict(),
                                "quote": canonical_quote.dict(),
                                "source_keys": {"odds_api": event.get('id')}
                            }
                            
                            all_quotes.append(quote_data)
            
            return all_quotes
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                # Rate limited
                retry_after = int(e.response.headers.get('Retry-After', 60))
                await asyncio.sleep(retry_after)
                return await self.fetch_all_odds(sport)
            elif e.response.status_code == 401:
                raise Exception("Invalid API key")
            else:
                raise Exception(f"HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            print(f"Error fetching Odds API odds: {e}")
            return []
    
    def _map_outcome_name(self, outcome_name: str) -> str:
        """Map outcome name to standard format."""
        outcome_lower = outcome_name.lower()
        
        if 'home' in outcome_lower or '1' in outcome_lower:
            return '1'
        elif 'away' in outcome_lower or '2' in outcome_lower:
            return '2'
        elif 'draw' in outcome_lower or 'x' in outcome_lower:
            return 'X'
        else:
            return outcome_name
    
    def _validate_quote(self, quote: CanonicalQuote) -> List[str]:
        """Validate quote and return any issues."""
        issues = []
        
        # Check price is reasonable
        if quote.price_dec > Decimal('1000') or quote.price_dec < Decimal('1.01'):
            issues.append(f"Price {quote.price_dec} outside reasonable range")
        
        # Check age is reasonable
        if quote.age_ms > 300000:  # 5 minutes
            issues.append(f"Quote age {quote.age_ms}ms exceeds 5 minutes")
        
        return issues
    
    async def _store_quotes_idempotent(self, quotes: List[Dict[str, Any]]):
        """Store quotes with idempotent upserts."""
        if not quotes:
            return
        
        async with self.db_manager.async_session_maker() as session:
            try:
                # Group quotes by upsert key to avoid duplicates
                unique_quotes = {}
                for quote in quotes:
                    upsert_key = quote.get('upsert_key')
                    if upsert_key and upsert_key not in unique_quotes:
                        unique_quotes[upsert_key] = quote
                
                # Store events
                events_to_insert = []
                for quote in unique_quotes.values():
                    event_data = quote.get('event', {})
                    if event_data:
                        events_to_insert.append({
                            'event_id': event_data['event_id'],
                            'sport': event_data['sport'],
                            'league': event_data['league'],
                            'home': event_data['home'],
                            'away': event_data['away'],
                            'start_time_utc': event_data['start_time_utc'],
                            'source_keys': event_data['source_keys']
                        })
                
                if events_to_insert:
                    await session.execute(
                        pg_insert(Event).values(events_to_insert).on_conflict_do_nothing()
                    )
                
                # Store markets
                markets_to_insert = []
                for quote in unique_quotes.values():
                    market_data = quote.get('market', {})
                    if market_data:
                        markets_to_insert.append({
                            'market_id': market_data['market_id'],
                            'event_id': market_data['event_id'],
                            'market_type': market_data['market_type'],
                            'line': market_data.get('line'),
                            'side': market_data.get('side'),
                            'status': market_data['status']
                        })
                
                if markets_to_insert:
                    await session.execute(
                        pg_insert(Market).values(markets_to_insert).on_conflict_do_nothing()
                    )
                
                # Store quotes
                quotes_to_insert = []
                for quote in unique_quotes.values():
                    quote_data = quote.get('quote', {})
                    if quote_data:
                        quotes_to_insert.append({
                            'event_id': quote_data['event_id'],
                            'market_id': quote_data['market_id'],
                            'provider': quote_data['provider'],
                            'book': quote_data['book'],
                            'outcome': quote_data['outcome'],
                            'price_dec': quote_data['price_dec'],
                            'net_price_dec': quote_data['net_price_dec'],
                            'commission': quote_data['commission'],
                            'is_exchange': quote_data['is_exchange'],
                            'currency': quote_data['currency'],
                            'min_stake': quote_data['min_stake'],
                            'stake_step': quote_data['stake_step'],
                            'age_ms': quote_data['age_ms'],
                            'ts_collected': quote_data['ts_collected']
                        })
                
                if quotes_to_insert:
                    await session.execute(
                        pg_insert(Quote).values(quotes_to_insert).on_conflict_do_nothing()
                    )
                
                await session.commit()
                
                # Store in Redis Stream for real-time processing
                for quote in unique_quotes.values():
                    await self.redis_client.xadd(
                        "quotes_raw",
                        quote,
                        maxlen=10000
                    )
                
            except Exception as e:
                await session.rollback()
                raise e
    
    async def ingest(self, sport: str = "soccer"):
        """Main ingestion loop with proper error handling."""
        try:
            # Check quota before making requests
            if self.quota_remaining is not None and self.quota_remaining < 10:
                print(f"Low quota remaining: {self.quota_remaining}")
                if self.quota_reset:
                    wait_time = self.quota_reset - int(datetime.now().timestamp())
                    if wait_time > 0:
                        print(f"Waiting {wait_time} seconds for quota reset")
                        await asyncio.sleep(wait_time)
            
            # Fetch all odds (includes events)
            all_quotes = await self.fetch_all_odds(sport)
            
            # Store with idempotent upserts
            await self._store_quotes_idempotent(all_quotes)
            
            print(f"OddsAPI: Ingested {len(all_quotes)} quotes, quota remaining: {self.quota_remaining}")
            
        except Exception as e:
            print(f"Error in OddsAPI ingestion: {e}")
            raise e


async def main():
    """Main entry point for Odds API ingestor."""
    import os
    
    ingestor = OddsApiIngestor(
        api_key=os.getenv("ODDS_API_KEY", "")
    )
    
    async with ingestor:
        await ingestor.ingest("soccer")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())


