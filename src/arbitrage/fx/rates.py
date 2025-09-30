"""Exchange rate providers and management."""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, Optional

import httpx
from sqlalchemy import select, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..data.database import get_database_manager
from ..data.redis_client import get_redis_client
from ..models.v2 import FxRate


class RateProvider(ABC):
    """Abstract base class for exchange rate providers."""
    
    @abstractmethod
    async def get_rates(self, base_currency: str = "GBP") -> Dict[str, Decimal]:
        """Get exchange rates for all supported currencies."""
        pass
    
    @abstractmethod
    async def get_rate(self, from_currency: str, to_currency: str) -> Optional[Decimal]:
        """Get exchange rate between two currencies."""
        pass


class ExchangeRatesAPI(RateProvider):
    """Exchange Rates API provider."""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.exchangerate-api.com/v4"
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def get_rates(self, base_currency: str = "GBP") -> Dict[str, Decimal]:
        """Get all exchange rates from Exchange Rates API."""
        url = f"{self.base_url}/latest/{base_currency}"
        params = {"access_key": self.api_key} if self.api_key else {}
        
        try:
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            
            rates = {}
            for currency, rate in data.get("rates", {}).items():
                if currency != base_currency:
                    rates[currency] = Decimal(str(rate))
            
            return rates
        except Exception as e:
            print(f"Error fetching rates from Exchange Rates API: {e}")
            return {}
    
    async def get_rate(self, from_currency: str, to_currency: str) -> Optional[Decimal]:
        """Get exchange rate between two currencies."""
        if from_currency == to_currency:
            return Decimal('1.0')
        
        rates = await self.get_rates(from_currency)
        return rates.get(to_currency)
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()


class FallbackProvider(RateProvider):
    """Fallback provider with static rates."""
    
    def __init__(self):
        # Static fallback rates (updated periodically)
        self.static_rates = {
            'USD': Decimal('1.27'),
            'EUR': Decimal('1.17'),
            'UAH': Decimal('0.021'),
            'PLN': Decimal('0.20'),
            'CAD': Decimal('0.95'),
            'AUD': Decimal('0.85'),
            'JPY': Decimal('0.0055'),
            'CHF': Decimal('1.15'),
            'NOK': Decimal('0.11'),
            'SEK': Decimal('0.10'),
        }
    
    async def get_rates(self, base_currency: str = "GBP") -> Dict[str, Decimal]:
        """Get static fallback rates."""
        return self.static_rates.copy()
    
    async def get_rate(self, from_currency: str, to_currency: str) -> Optional[Decimal]:
        """Get static exchange rate."""
        if from_currency == to_currency:
            return Decimal('1.0')
        
        if from_currency == "GBP":
            return self.static_rates.get(to_currency)
        elif to_currency == "GBP":
            rate = self.static_rates.get(from_currency)
            return Decimal('1') / rate if rate else None
        else:
            # Convert through GBP
            gbp_from = await self.get_rate(from_currency, "GBP")
            gbp_to = await self.get_rate("GBP", to_currency)
            if gbp_from and gbp_to:
                return gbp_from * gbp_to
            return None


class FXService:
    """Main FX service for managing exchange rates."""
    
    def __init__(self, primary_provider: RateProvider, fallback_provider: RateProvider):
        self.primary_provider = primary_provider
        self.fallback_provider = fallback_provider
        self.db_manager = get_database_manager()
        self.redis_client = get_redis_client()
        self.cache_ttl = 300  # 5 minutes
    
    async def get_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """Get exchange rate with caching and fallback."""
        if from_currency == to_currency:
            return Decimal('1.0')
        
        # Try cache first
        cache_key = f"fx_rate:{from_currency}:{to_currency}"
        cached_rate = await self.redis_client.get(cache_key)
        if cached_rate:
            return Decimal(cached_rate)
        
        # Try primary provider
        try:
            rate = await self.primary_provider.get_rate(from_currency, to_currency)
            if rate:
                await self._cache_rate(cache_key, rate)
                await self._store_rate_in_db(from_currency, to_currency, rate)
                return rate
        except Exception as e:
            print(f"Primary FX provider failed: {e}")
        
        # Try fallback provider
        try:
            rate = await self.fallback_provider.get_rate(from_currency, to_currency)
            if rate:
                await self._cache_rate(cache_key, rate)
                await self._store_rate_in_db(from_currency, to_currency, rate)
                return rate
        except Exception as e:
            print(f"Fallback FX provider failed: {e}")
        
        # Last resort: return 1.0 (assume same currency)
        print(f"Warning: Could not get FX rate for {from_currency} -> {to_currency}, using 1.0")
        return Decimal('1.0')
    
    async def get_all_rates(self, base_currency: str = "GBP") -> Dict[str, Decimal]:
        """Get all exchange rates with caching."""
        cache_key = f"fx_rates_all:{base_currency}"
        cached_rates = await self.redis_client.get(cache_key)
        if cached_rates:
            import json
            return {k: Decimal(v) for k, v in json.loads(cached_rates).items()}
        
        # Try primary provider
        try:
            rates = await self.primary_provider.get_rates(base_currency)
            if rates:
                await self._cache_rates(cache_key, rates)
                await self._store_rates_in_db(rates)
                return rates
        except Exception as e:
            print(f"Primary FX provider failed: {e}")
        
        # Try fallback provider
        try:
            rates = await self.fallback_provider.get_rates(base_currency)
            if rates:
                await self._cache_rates(cache_key, rates)
                await self._store_rates_in_db(rates)
                return rates
        except Exception as e:
            print(f"Fallback FX provider failed: {e}")
        
        return {}
    
    async def convert_amount(self, amount: Decimal, from_currency: str, to_currency: str) -> Decimal:
        """Convert amount from one currency to another."""
        if from_currency == to_currency:
            return amount
        
        rate = await self.get_rate(from_currency, to_currency)
        return amount * rate
    
    async def _cache_rate(self, cache_key: str, rate: Decimal):
        """Cache exchange rate in Redis."""
        await self.redis_client.setex(cache_key, self.cache_ttl, str(rate))
    
    async def _cache_rates(self, cache_key: str, rates: Dict[str, Decimal]):
        """Cache all exchange rates in Redis."""
        import json
        rates_dict = {k: str(v) for k, v in rates.items()}
        await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(rates_dict))
    
    async def _store_rate_in_db(self, from_currency: str, to_currency: str, rate: Decimal):
        """Store exchange rate in database."""
        async with self.db_manager.async_session_maker() as session:
            try:
                # Store rate from base currency to target
                if from_currency == "GBP":
                    fx_rate = FxRate(
                        ccy=to_currency,
                        rate_to_gbp=rate,
                        asof=datetime.now(timezone.utc)
                    )
                    session.add(fx_rate)
                
                # Store inverse rate
                elif to_currency == "GBP":
                    fx_rate = FxRate(
                        ccy=from_currency,
                        rate_to_gbp=Decimal('1') / rate,
                        asof=datetime.now(timezone.utc)
                    )
                    session.add(fx_rate)
                
                await session.commit()
            except Exception as e:
                await session.rollback()
                print(f"Error storing FX rate in DB: {e}")
    
    async def _store_rates_in_db(self, rates: Dict[str, Decimal]):
        """Store all exchange rates in database."""
        async with self.db_manager.async_session_maker() as session:
            try:
                rates_to_insert = []
                for currency, rate in rates.items():
                    rates_to_insert.append({
                        'ccy': currency,
                        'rate_to_gbp': rate,
                        'asof': datetime.now(timezone.utc)
                    })
                
                if rates_to_insert:
                    await session.execute(
                        pg_insert(FxRate).values(rates_to_insert).on_conflict_do_nothing()
                    )
                
                await session.commit()
            except Exception as e:
                await session.rollback()
                print(f"Error storing FX rates in DB: {e}")
    
    async def get_latest_rate_from_db(self, currency: str) -> Optional[Decimal]:
        """Get latest exchange rate from database."""
        async with self.db_manager.async_session_maker() as session:
            try:
                result = await session.execute(
                    select(FxRate.rate_to_gbp)
                    .where(FxRate.ccy == currency)
                    .order_by(FxRate.asof.desc())
                    .limit(1)
                )
                rate = result.scalar_one_or_none()
                return rate
            except Exception as e:
                print(f"Error getting FX rate from DB: {e}")
                return None
    
    async def close(self):
        """Close the service."""
        if hasattr(self.primary_provider, 'close'):
            await self.primary_provider.close()
        if hasattr(self.fallback_provider, 'close'):
            await self.fallback_provider.close()


# Global FX service instance
fx_service = None


def get_fx_service() -> FXService:
    """Get global FX service instance."""
    global fx_service
    if fx_service is None:
        import os
        primary = ExchangeRatesAPI(os.getenv("EXCHANGE_RATES_API_KEY", ""))
        fallback = FallbackProvider()
        fx_service = FXService(primary, fallback)
    return fx_service


