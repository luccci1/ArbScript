"""Main API Gateway application."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..data.database import get_database
from ..models.v2 import Event, Market, Quote, Plan, PlanLeg, Rejection, FxRate
from .auth import get_current_user, require_role, User, UserRole
from .schemas import (
    OpportunityResponse, PlanDetailResponse, QuoteResponse, 
    HealthResponse, SimulationRequest, SimulationResponse
)

app = FastAPI(
    title="Arbitrage Platform API",
    description="Sports Arbitrage Advisory Platform API",
    version="2.0.0"
)

security = HTTPBearer()


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with provider metrics."""
    # TODO: Implement actual health checks and metrics
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow(),
        providers={
            "betfair": {"status": "healthy", "last_success": datetime.utcnow()},
            "odds_api": {"status": "healthy", "last_success": datetime.utcnow()},
            "ukrainian": {"status": "healthy", "last_success": datetime.utcnow()}
        },
        metrics={
            "quotes_ingested_per_minute": 150,
            "stale_quote_rate": 0.05,
            "planner_plans_emitted": 25,
            "avg_edge_before": 0.8,
            "avg_edge_after": 0.6
        }
    )


@app.get("/api/opportunities", response_model=List[OpportunityResponse])
async def get_opportunities(
    min_edge_after: float = Query(0.1, description="Minimum edge after rounding"),
    sport: Optional[str] = Query(None, description="Filter by sport"),
    live: bool = Query(False, description="Include live events only"),
    limit: int = Query(100, description="Maximum number of results"),
    offset: int = Query(0, description="Offset for pagination"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_database)
):
    """Get current arbitrage opportunities."""
    
    query = select(Plan).where(
        Plan.status == "advised",
        Plan.edge_after_pct >= min_edge_after,
        Plan.created_at >= datetime.utcnow() - timedelta(hours=24)  # TTL
    )
    
    if sport:
        query = query.join(Event).where(Event.sport == sport)
    
    if live:
        query = query.join(Event).where(Event.start_time_utc <= datetime.utcnow())
    
    query = query.order_by(desc(Plan.edge_after_pct)).limit(limit).offset(offset)
    
    result = await db.execute(query)
    plans = result.scalars().all()
    
    opportunities = []
    for plan in plans:
        # Get event details
        event_result = await db.execute(
            select(Event).where(Event.event_id == plan.event_id)
        )
        event = event_result.scalar_one()
        
        # Get market details
        market_result = await db.execute(
            select(Market).where(Market.market_id == plan.market_id)
        )
        market = market_result.scalar_one()
        
        opportunities.append(OpportunityResponse(
            plan_id=plan.plan_id,
            event_id=plan.event_id,
            sport=event.sport,
            league=event.league,
            home=event.home,
            away=event.away,
            market_type=market.market_type,
            edge_after_pct=float(plan.edge_after_pct),
            roi_pct=float(plan.roi_pct),
            stake_total_gbp=float(plan.stake_total_gbp),
            created_at=plan.created_at
        ))
    
    return opportunities


@app.get("/api/opportunities/{plan_id}", response_model=PlanDetailResponse)
async def get_plan_detail(
    plan_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_database)
):
    """Get detailed plan information."""
    
    # Get plan
    plan_result = await db.execute(
        select(Plan).where(Plan.plan_id == plan_id)
    )
    plan = plan_result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    # Get event details
    event_result = await db.execute(
        select(Event).where(Event.event_id == plan.event_id)
    )
    event = event_result.scalar_one()
    
    # Get market details
    market_result = await db.execute(
        select(Market).where(Market.market_id == plan.market_id)
    )
    market = market_result.scalar_one()
    
    # Get plan legs
    legs_result = await db.execute(
        select(PlanLeg).where(PlanLeg.plan_id == plan_id)
    )
    legs = legs_result.scalars().all()
    
    return PlanDetailResponse(
        plan_id=plan.plan_id,
        event_id=plan.event_id,
        market_id=plan.market_id,
        sport=event.sport,
        league=event.league,
        home=event.home,
        away=event.away,
        market_type=market.market_type,
        line=float(market.line) if market.line else None,
        side=market.side,
        edge_before_pct=float(plan.edge_before_pct),
        edge_after_pct=float(plan.edge_after_pct),
        inv_sum_after=float(plan.inv_sum_after),
        stake_total_gbp=float(plan.stake_total_gbp),
        payout_uniform_gbp=float(plan.payout_uniform_gbp),
        roi_pct=float(plan.roi_pct),
        status=plan.status,
        legs=[
            {
                "outcome": leg.outcome,
                "book": leg.book,
                "quoted_price": float(leg.quoted_price),
                "net_price": float(leg.net_price),
                "stake_native": float(leg.stake_native),
                "stake_gbp": float(leg.stake_gbp),
                "currency": leg.currency,
                "fx_rate": float(leg.fx_rate),
                "notes": leg.notes
            }
            for leg in legs
        ],
        created_at=plan.created_at
    )


@app.post("/api/simulate", response_model=SimulationResponse)
async def simulate_arbitrage(
    request: SimulationRequest,
    current_user: User = Depends(require_role([UserRole.ANALYST, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_database)
):
    """Simulate arbitrage opportunity for given parameters."""
    
    # Get latest quotes for the event/market
    quotes_result = await db.execute(
        select(Quote).where(
            Quote.event_id == request.event_id,
            Quote.market_id == request.market_id
        ).order_by(desc(Quote.ts_collected))
    )
    quotes = quotes_result.scalars().all()
    
    if not quotes:
        return SimulationResponse(
            success=False,
            reason="No quotes available for this event/market"
        )
    
    # TODO: Implement actual arbitrage simulation logic
    # This is a placeholder implementation
    
    return SimulationResponse(
        success=True,
        plan_id=UUID("00000000-0000-0000-0000-000000000000"),
        edge_after_pct=0.5,
        roi_pct=0.5,
        stake_total_gbp=float(request.stake_total_gbp),
        legs=[]
    )


@app.get("/api/quotes/{event_id}", response_model=List[QuoteResponse])
async def get_quotes(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_database)
):
    """Get latest quotes for an event."""
    
    # Get latest quotes per outcome
    subquery = select(
        Quote.outcome,
        func.max(Quote.ts_collected).label('max_time')
    ).where(
        Quote.event_id == event_id
    ).group_by(Quote.outcome).subquery()
    
    quotes_result = await db.execute(
        select(Quote).join(
            subquery,
            (Quote.outcome == subquery.c.outcome) & 
            (Quote.ts_collected == subquery.c.max_time)
        ).where(Quote.event_id == event_id)
    )
    quotes = quotes_result.scalars().all()
    
    return [
        QuoteResponse(
            quote_id=quote.quote_id,
            provider=quote.provider,
            book=quote.book,
            outcome=quote.outcome,
            price_dec=float(quote.price_dec),
            net_price_dec=float(quote.net_price_dec),
            commission=float(quote.commission),
            is_exchange=quote.is_exchange,
            currency=quote.currency,
            min_stake=float(quote.min_stake),
            stake_step=float(quote.stake_step),
            age_ms=quote.age_ms,
            ts_collected=quote.ts_collected
        )
        for quote in quotes
    ]


# Admin-only endpoints
@app.post("/api/aliases/upload")
async def upload_aliases(
    current_user: User = Depends(require_role([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_database)
):
    """Upload CSV alias maps per sport/league."""
    # TODO: Implement alias upload
    return {"message": "Alias upload not yet implemented"}


@app.post("/api/fx/update")
async def update_fx_rates(
    current_user: User = Depends(require_role([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_database)
):
    """Override FX rates (staging only)."""
    # TODO: Implement FX rate override
    return {"message": "FX rate update not yet implemented"}


@app.post("/api/guards")
async def update_guards(
    current_user: User = Depends(require_role([UserRole.ANALYST, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_database)
):
    """Set global guard thresholds."""
    # TODO: Implement guard configuration
    return {"message": "Guard configuration not yet implemented"}


@app.post("/api/reindex")
async def reindex_matches(
    current_user: User = Depends(require_role([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_database)
):
    """Rebuild match keys."""
    # TODO: Implement reindexing
    return {"message": "Reindexing not yet implemented"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


