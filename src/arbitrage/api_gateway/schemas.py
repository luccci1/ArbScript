"""Pydantic schemas for API Gateway."""

from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel


class OpportunityResponse(BaseModel):
    """Response schema for opportunities list."""
    plan_id: UUID
    event_id: UUID
    sport: str
    league: str
    home: str
    away: str
    market_type: str
    edge_after_pct: float
    roi_pct: float
    stake_total_gbp: float
    created_at: datetime


class PlanLegResponse(BaseModel):
    """Response schema for plan leg."""
    outcome: str
    book: str
    quoted_price: float
    net_price: float
    stake_native: float
    stake_gbp: float
    currency: str
    fx_rate: float
    notes: Optional[str] = None


class PlanDetailResponse(BaseModel):
    """Response schema for detailed plan."""
    plan_id: UUID
    event_id: UUID
    market_id: UUID
    sport: str
    league: str
    home: str
    away: str
    market_type: str
    line: Optional[float] = None
    side: Optional[str] = None
    edge_before_pct: float
    edge_after_pct: float
    inv_sum_after: float
    stake_total_gbp: float
    payout_uniform_gbp: float
    roi_pct: float
    status: str
    legs: List[PlanLegResponse]
    created_at: datetime


class QuoteResponse(BaseModel):
    """Response schema for quote."""
    quote_id: int
    provider: str
    book: str
    outcome: str
    price_dec: float
    net_price_dec: float
    commission: float
    is_exchange: bool
    currency: str
    min_stake: float
    stake_step: float
    age_ms: int
    ts_collected: datetime


class HealthResponse(BaseModel):
    """Response schema for health check."""
    status: str
    timestamp: datetime
    providers: Dict[str, Dict[str, str]]
    metrics: Dict[str, float]


class SimulationRequest(BaseModel):
    """Request schema for arbitrage simulation."""
    event_id: UUID
    market_id: UUID
    stake_total_gbp: Decimal
    guard_params: Optional[Dict[str, float]] = None


class SimulationResponse(BaseModel):
    """Response schema for arbitrage simulation."""
    success: bool
    plan_id: Optional[UUID] = None
    edge_after_pct: Optional[float] = None
    roi_pct: Optional[float] = None
    stake_total_gbp: Optional[float] = None
    legs: List[PlanLegResponse] = []
    reason: Optional[str] = None


