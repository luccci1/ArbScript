"""Core arbitrage detection engine."""

import uuid
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from ..models.events import Event
from ..models.quotes import Quote
from ..models.plans import Plan, PlanLeg
from ..models.rejections import Rejection


class ArbitrageEngine:
    """Main arbitrage detection and calculation engine."""
    
    def __init__(
        self,
        min_edge_percentage: Decimal = Decimal("0.003"),  # 0.3%
        min_edge_after_rounding: Decimal = Decimal("0.001"),  # 0.1%
        max_quote_age_ms: int = 30000,  # 30 seconds
        max_odds_deviation_bps: int = 50,  # 50 basis points
    ):
        self.min_edge_percentage = min_edge_percentage
        self.min_edge_after_rounding = min_edge_after_rounding
        self.max_quote_age_ms = max_quote_age_ms
        self.max_odds_deviation_bps = max_odds_deviation_bps
    
    def detect_arbitrage(
        self,
        event: Event,
        quotes: List[Quote],
        market: str = "ML"
    ) -> Tuple[Optional[Plan], Optional[Rejection]]:
        """
        Detect arbitrage opportunities for a given event and market.
        
        Args:
            event: The sports event
            quotes: List of quotes for the event
            market: Market type (ML, 1X2, etc.)
            
        Returns:
            Tuple of (Plan if arbitrage found, Rejection if not viable)
        """
        # Filter quotes by market and check staleness
        market_quotes = [q for q in quotes if q.market == market]
        
        if not market_quotes:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="NO_QUOTES",
                detail=f"No quotes found for market {market}"
            )
            return None, rejection
        
        # Check for stale quotes
        stale_quotes = [q for q in market_quotes if q.age_ms > self.max_quote_age_ms]
        if stale_quotes:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="STALE_QUOTES",
                detail=f"Found {len(stale_quotes)} stale quotes"
            )
            return None, rejection
        
        # Group quotes by outcome
        quotes_by_outcome = self._group_quotes_by_outcome(market_quotes)
        
        if len(quotes_by_outcome) < 2:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="INSUFFICIENT_OUTCOMES",
                detail=f"Only {len(quotes_by_outcome)} outcomes available"
            )
            return None, rejection
        
        # Find best quotes for each outcome
        best_quotes = self._find_best_quotes(quotes_by_outcome)
        
        if not best_quotes:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="NO_BEST_QUOTES",
                detail="Could not determine best quotes"
            )
            return None, rejection
        
        # Calculate arbitrage opportunity
        inv_sum = sum(Decimal("1") / q.net_price for q in best_quotes.values())
        edge_percentage = (Decimal("1") - inv_sum) * Decimal("100")
        
        if inv_sum >= Decimal("1") or edge_percentage < self.min_edge_percentage:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="NO_ARBITRAGE",
                detail=f"Inv sum: {inv_sum}, Edge: {edge_percentage}%"
            )
            return None, rejection
        
        # Generate stake allocation plan
        plan = self._generate_plan(event, best_quotes, market, edge_percentage, inv_sum)
        
        # Check if plan is viable after rounding
        if plan.edge_percentage < self.min_edge_after_rounding:
            rejection = Rejection(
                event_id=event.event_id,
                reason_code="EDGE_KILLED_BY_ROUNDING",
                detail=f"Edge after rounding: {plan.edge_percentage}%"
            )
            return None, rejection
        
        return plan, None
    
    def _group_quotes_by_outcome(self, quotes: List[Quote]) -> Dict[str, List[Quote]]:
        """Group quotes by outcome."""
        quotes_by_outcome = {}
        for quote in quotes:
            if quote.outcome not in quotes_by_outcome:
                quotes_by_outcome[quote.outcome] = []
            quotes_by_outcome[quote.outcome].append(quote)
        return quotes_by_outcome
    
    def _find_best_quotes(self, quotes_by_outcome: Dict[str, List[Quote]]) -> Dict[str, Quote]:
        """Find the best quote for each outcome."""
        best_quotes = {}
        
        for outcome, quotes in quotes_by_outcome.items():
            # Sort by net price (highest first for better odds)
            best_quote = max(quotes, key=lambda q: q.net_price)
            best_quotes[outcome] = best_quote
        
        return best_quotes
    
    def _generate_plan(
        self,
        event: Event,
        best_quotes: Dict[str, Quote],
        market: str,
        edge_percentage: Decimal,
        inv_sum: Decimal
    ) -> Plan:
        """Generate arbitrage plan with stake allocation."""
        plan_id = str(uuid.uuid4())
        
        # Calculate total stake (using 100 GBP as base)
        total_stake = Decimal("100.00")
        
        # Calculate stakes for each outcome
        plan_legs = []
        for outcome, quote in best_quotes.items():
            # Calculate stake for this outcome
            stake = total_stake / (quote.net_price * inv_sum)
            
            # Round to nearest stake step
            stake_rounded = self._round_to_stake_step(stake, quote.stake_step)
            
            # Calculate expected payout
            expected_payout = stake_rounded * quote.net_price
            
            # Create plan leg
            plan_leg = PlanLeg(
                plan_id=plan_id,
                outcome=outcome,
                book=quote.book,
                quoted_price=quote.price,
                net_price=quote.net_price,
                currency=quote.currency,
                stake=stake_rounded,
                stake_native=stake_rounded,  # Assuming same currency for now
                fx_rate=Decimal("1.000000"),  # No FX conversion for now
                expected_payout=expected_payout
            )
            plan_legs.append(plan_leg)
        
        # Calculate actual edge after rounding
        actual_inv_sum = sum(Decimal("1") / leg.net_price for leg in plan_legs)
        actual_edge = (Decimal("1") - actual_inv_sum) * Decimal("100")
        
        # Calculate ROI
        total_investment = sum(leg.stake for leg in plan_legs)
        guaranteed_payout = min(leg.expected_payout for leg in plan_legs)
        roi_percentage = ((guaranteed_payout - total_investment) / total_investment) * Decimal("100")
        
        # Create plan
        plan = Plan(
            plan_id=plan_id,
            event_id=event.event_id,
            market=market,
            edge_percentage=actual_edge,
            inv_sum=actual_inv_sum,
            stake_total=total_stake,
            roi_percentage=roi_percentage
        )
        
        # Add legs to plan
        plan.legs = plan_legs
        
        return plan
    
    def _round_to_stake_step(self, stake: Decimal, stake_step: Decimal) -> Decimal:
        """Round stake to nearest stake step."""
        if stake_step == Decimal("0"):
            return stake
        
        rounded = (stake / stake_step).quantize(Decimal("1")) * stake_step
        return rounded.quantize(Decimal("0.01"))


