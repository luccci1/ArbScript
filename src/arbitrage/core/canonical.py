"""Canonical payload definitions and validation."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, validator


class CanonicalEvent(BaseModel):
    """Canonical event payload."""
    event_id: UUID = Field(default_factory=uuid4)
    sport: str = Field(..., min_length=1, max_length=50)
    league: str = Field(..., min_length=1, max_length=100)
    home: str = Field(..., min_length=1, max_length=100)
    away: str = Field(..., min_length=1, max_length=100)
    start_time_utc: datetime = Field(..., description="UTC ISO-8601 timestamp")
    source_keys: Dict[str, str] = Field(default_factory=dict, description="provider -> provider_event_id map")
    
    @validator('start_time_utc')
    def validate_timezone(cls, v):
        if v.tzinfo is None:
            raise ValueError("start_time_utc must be timezone-aware")
        return v.astimezone(timezone.utc)


class CanonicalMarket(BaseModel):
    """Canonical market payload."""
    market_id: UUID = Field(default_factory=uuid4)
    event_id: UUID
    market_type: str = Field(..., pattern="^(ml|1x2|totals|spread)$")
    line: Optional[Decimal] = Field(None, ge=0, description="For totals/spreads")
    side: Optional[str] = Field(None, pattern="^(over|under|\\+|\\-)$", description="For totals/spreads")
    status: str = Field("open", pattern="^(open|suspended|settled)$")
    
    @validator('side')
    def validate_side_with_type(cls, v, values):
        market_type = values.get('market_type')
        if market_type in ['totals', 'spread'] and v is None:
            raise ValueError("side is required for totals/spread markets")
        if market_type == 'ml' and v is not None:
            raise ValueError("side should be None for ML markets")
        return v


class CanonicalQuote(BaseModel):
    """Canonical quote payload."""
    event_id: UUID
    market_id: UUID
    provider: str = Field(..., min_length=1, max_length=50)
    book: str = Field(..., min_length=1, max_length=50)
    outcome: str = Field(..., min_length=1, max_length=20)
    price_dec: Decimal = Field(..., gt=1.0, description="Decimal odds > 1.0")
    net_price_dec: Decimal = Field(..., gt=1.0, description="After commission")
    commission: Decimal = Field(0, ge=0, le=1, description="Commission rate 0-1")
    is_exchange: bool = Field(False)
    currency: str = Field("GBP", min_length=3, max_length=3)
    min_stake: Decimal = Field(..., gt=0)
    stake_step: Decimal = Field(..., ge=0)
    age_ms: int = Field(0, ge=0, description="Age in milliseconds")
    ts_collected: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    @validator('net_price_dec')
    def validate_net_price(cls, v, values):
        price_dec = values.get('price_dec')
        commission = values.get('commission', 0)
        if price_dec and commission:
            expected_net = price_dec * (1 - commission)
            if abs(v - expected_net) > Decimal('0.001'):
                raise ValueError(f"net_price_dec {v} doesn't match price_dec {price_dec} * (1 - {commission})")
        return v


class CanonicalPlan(BaseModel):
    """Canonical plan payload."""
    plan_id: UUID = Field(default_factory=uuid4)
    event_id: UUID
    market_id: UUID
    inv_sum_before: Decimal = Field(..., ge=0, le=1, description="Sum of 1/odds before rounding")
    edge_before_pct: Decimal = Field(..., ge=0, description="Edge percentage before rounding")
    inv_sum_after: Decimal = Field(..., ge=0, le=1, description="Sum of 1/odds after rounding")
    edge_after_pct: Decimal = Field(..., ge=0, description="Edge percentage after rounding")
    stake_total_gbp: Decimal = Field(..., gt=0)
    payout_uniform_gbp: Decimal = Field(..., gt=0)
    roi_pct: Decimal = Field(..., description="ROI percentage")
    status: str = Field("advised", pattern="^(advised|expired|settled)$")
    legs: List[Dict[str, Any]] = Field(..., min_items=2, description="Plan legs")
    
    @validator('payout_uniform_gbp')
    def validate_uniform_payout(cls, v, values):
        stake_total = values.get('stake_total_gbp')
        if stake_total and v < stake_total:
            raise ValueError("payout_uniform_gbp must be >= stake_total_gbp")
        return v


class CanonicalRejection(BaseModel):
    """Canonical rejection payload."""
    event_id: UUID
    market_id: UUID
    reason_code: str = Field(..., min_length=1, max_length=50)
    detail: Dict[str, Any] = Field(default_factory=dict)
    
    @validator('reason_code')
    def validate_reason_code(cls, v):
        valid_reasons = {
            'stale_quote', 'missing_outcome', 'edge_killed_by_rounding',
            'no_arbitrage', 'insufficient_outcomes', 'market_line_mismatch',
            'price_deviation_exceeded', 'provider_down', 'invalid_market_type',
            'planning_error'  # Add this for error handling
        }
        if v not in valid_reasons:
            raise ValueError(f"reason_code must be one of {valid_reasons}")
        return v


# Payload transformation functions
def normalize_odds_to_decimal(odds: Any, from_format: str = "decimal") -> Decimal:
    """Convert odds to decimal format."""
    if from_format == "decimal":
        return Decimal(str(odds))
    elif from_format == "fractional":
        if "/" in str(odds):
            numerator, denominator = map(Decimal, str(odds).split("/"))
            return (numerator / denominator) + 1
        else:
            return Decimal(str(odds)) + 1
    elif from_format == "american":
        odds_decimal = Decimal(str(odds))
        if odds_decimal > 0:
            return (odds_decimal / 100) + 1
        else:
            return (100 / abs(odds_decimal)) + 1
    else:
        raise ValueError(f"Unsupported odds format: {from_format}")


def create_upsert_key(provider: str, provider_event_id: str, market: str, outcome: str, ts_ms: int) -> str:
    """Create idempotent upsert key."""
    return f"{provider}:{provider_event_id}:{market}:{outcome}:{ts_ms}"


def validate_canonical_quote(quote: CanonicalQuote) -> List[str]:
    """Validate canonical quote and return any issues."""
    issues = []
    
    # Check age is reasonable
    if quote.age_ms > 300000:  # 5 minutes
        issues.append(f"Quote age {quote.age_ms}ms exceeds 5 minutes")
    
    # Check price is reasonable
    if quote.price_dec > Decimal('1000') or quote.price_dec < Decimal('1.01'):
        issues.append(f"Price {quote.price_dec} outside reasonable range")
    
    # Check commission makes sense
    if quote.is_exchange and quote.commission == 0:
        issues.append("Exchange quote has zero commission")
    
    # Check currency is valid
    valid_currencies = {'GBP', 'USD', 'EUR', 'UAH', 'PLN'}
    if quote.currency not in valid_currencies:
        issues.append(f"Currency {quote.currency} not in supported list")
    
    return issues
