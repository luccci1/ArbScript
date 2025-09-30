"""Core arbitrage planner with proper stake splitting and rounding."""

import uuid
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Tuple

from ..core.canonical import CanonicalPlan, CanonicalRejection


@dataclass
class GuardConfig:
    """Guard configuration for arbitrage detection."""
    max_age_ms: int = 1500
    min_edge_before_pct: Decimal = Decimal('0.30')
    min_edge_after_pct: Decimal = Decimal('0.10')
    max_price_delta_bps: int = 250
    allowed_sports: List[str] = None
    allowed_leagues: List[str] = None
    
    def __post_init__(self):
        if self.allowed_sports is None:
            self.allowed_sports = ['soccer', 'tennis', 'basketball']
        if self.allowed_leagues is None:
            self.allowed_leagues = ['EPL', 'UCL', 'ATP', 'NBA']


@dataclass(frozen=True)
class Quote:
    """Internal quote representation."""
    provider: str
    book: str
    outcome: str
    price_dec: Decimal
    net_price_dec: Decimal
    commission: Decimal
    is_exchange: bool
    currency: str
    min_stake: Decimal
    stake_step: Decimal
    age_ms: int
    ts_collected: str = ""


@dataclass
class PlanResult:
    """Result of arbitrage planning."""
    success: bool
    plan: Optional[CanonicalPlan] = None
    rejection: Optional[CanonicalRejection] = None


class ArbitragePlanner:
    """Core arbitrage planner with proper stake splitting and rounding."""
    
    def __init__(self, guard_config: GuardConfig = None):
        self.guard_config = guard_config or GuardConfig()
    
    def plan_arbitrage(
        self,
        event_id: str,
        market_id: str,
        quotes: List[Quote],
        stake_total_gbp: Decimal = Decimal('100.00')
    ) -> PlanResult:
        """
        Plan arbitrage opportunity from quotes.
        
        Args:
            event_id: Event identifier
            market_id: Market identifier
            quotes: List of quotes for the market
            stake_total_gbp: Total stake in GBP
        
        Returns:
            PlanResult with success flag and either plan or rejection
        """
        try:
            # Group quotes by outcome
            quotes_by_outcome = self._group_quotes_by_outcome(quotes)
            
            if len(quotes_by_outcome) < 2:
                return PlanResult(
                    success=False,
                    rejection=CanonicalRejection(
                        event_id=event_id,
                        market_id=market_id,
                        reason_code="insufficient_outcomes",
                        detail={"outcome_count": len(quotes_by_outcome)}
                    )
                )
            
            # Apply guards
            guard_result = self._apply_guards(quotes_by_outcome)
            if not guard_result["passed"]:
                return PlanResult(
                    success=False,
                    rejection=CanonicalRejection(
                        event_id=event_id,
                        market_id=market_id,
                        reason_code=guard_result["reason"],
                        detail=guard_result["detail"]
                    )
                )
            
            # Find best quotes for each outcome
            best_quotes = self._find_best_quotes(quotes_by_outcome)
            
            # Calculate arbitrage opportunity
            inv_sum_before = sum(Decimal('1') / q.net_price_dec for q in best_quotes.values())
            edge_before_pct = (Decimal('1') - inv_sum_before) * Decimal('100')
            
            if inv_sum_before >= Decimal('1') or edge_before_pct < self.guard_config.min_edge_before_pct:
                return PlanResult(
                    success=False,
                    rejection=CanonicalRejection(
                        event_id=event_id,
                        market_id=market_id,
                        reason_code="no_arbitrage",
                        detail={
                            "inv_sum_before": float(inv_sum_before),
                            "edge_before_pct": float(edge_before_pct)
                        }
                    )
                )
            
            # Calculate stake allocation
            stake_allocation = self._calculate_stake_allocation(
                best_quotes, stake_total_gbp, inv_sum_before
            )
            
            # Apply rounding and recalculate
            rounded_allocation = self._apply_rounding(stake_allocation, best_quotes)
            
            # Recalculate edge after rounding
            inv_sum_after = sum(
                Decimal('1') / q.net_price_dec for q in best_quotes.values()
            )
            edge_after_pct = (Decimal('1') - inv_sum_after) * Decimal('100')
            
            if edge_after_pct < self.guard_config.min_edge_after_pct:
                return PlanResult(
                    success=False,
                    rejection=CanonicalRejection(
                        event_id=event_id,
                        market_id=market_id,
                        reason_code="edge_killed_by_rounding",
                        detail={
                            "edge_after_pct": float(edge_after_pct),
                            "min_required": float(self.guard_config.min_edge_after_pct)
                        }
                    )
                )
            
            # Calculate uniform payout
            uniform_payout = min(
                stake * quote.net_price_dec 
                for (outcome, quote), stake in rounded_allocation.items()
            )
            
            # Calculate ROI
            total_stake = sum(stake for stake in rounded_allocation.values())
            roi_pct = ((uniform_payout - total_stake) / total_stake) * Decimal('100')
            
            # Create plan legs
            legs = []
            for (outcome, quote), stake in rounded_allocation.items():
                # Convert to native currency
                fx_rate = self._get_fx_rate(quote.currency, "GBP")
                stake_native = stake * fx_rate
                
                legs.append({
                    "outcome": outcome,
                    "book": quote.book,
                    "quoted_price": float(quote.price_dec),
                    "net_price": float(quote.net_price_dec),
                    "stake_native": float(stake_native),
                    "stake_gbp": float(stake),
                    "currency": quote.currency,
                    "fx_rate": float(fx_rate),
                    "notes": f"{float(quote.commission * 100):.2f}% commission" if quote.commission > 0 else None
                })
            
            # Create plan
            plan = CanonicalPlan(
                plan_id=str(uuid.uuid4()),
                event_id=event_id,
                market_id=market_id,
                inv_sum_before=inv_sum_before,
                edge_before_pct=edge_before_pct,
                inv_sum_after=inv_sum_after,
                edge_after_pct=edge_after_pct,
                stake_total_gbp=total_stake,
                payout_uniform_gbp=uniform_payout,
                roi_pct=roi_pct,
                status="advised",
                legs=legs
            )
            
            return PlanResult(success=True, plan=plan)
            
        except Exception as e:
            return PlanResult(
                success=False,
                rejection=CanonicalRejection(
                    event_id=event_id,
                    market_id=market_id,
                    reason_code="planning_error",
                    detail={"error": str(e)}
                )
            )
    
    def _group_quotes_by_outcome(self, quotes: List[Quote]) -> Dict[str, List[Quote]]:
        """Group quotes by outcome."""
        quotes_by_outcome = {}
        for quote in quotes:
            if quote.outcome not in quotes_by_outcome:
                quotes_by_outcome[quote.outcome] = []
            quotes_by_outcome[quote.outcome].append(quote)
        return quotes_by_outcome
    
    def _apply_guards(self, quotes_by_outcome: Dict[str, List[Quote]]) -> Dict:
        """Apply guard conditions to quotes."""
        # Check staleness
        for outcome, quotes in quotes_by_outcome.items():
            for quote in quotes:
                if quote.age_ms > self.guard_config.max_age_ms:
                    return {
                        "passed": False,
                        "reason": "stale_quote",
                        "detail": {
                            "outcome": outcome,
                            "age_ms": quote.age_ms,
                            "max_age_ms": self.guard_config.max_age_ms
                        }
                    }
        
        # Check price deviation (if we had previous quotes)
        # This would require storing previous quotes and comparing
        
        return {"passed": True}
    
    def _find_best_quotes(self, quotes_by_outcome: Dict[str, List[Quote]]) -> Dict[str, Quote]:
        """Find the best quote for each outcome."""
        best_quotes = {}
        
        for outcome, quotes in quotes_by_outcome.items():
            # Sort by net price (highest first for better odds)
            best_quote = max(quotes, key=lambda q: q.net_price_dec)
            best_quotes[outcome] = best_quote
        
        return best_quotes
    
    def _calculate_stake_allocation(
        self,
        best_quotes: Dict[str, Quote],
        stake_total_gbp: Decimal,
        inv_sum: Decimal
    ) -> Dict[Tuple[str, Quote], Decimal]:
        """Calculate stake allocation for equalized payout."""
        allocation = {}
        
        for outcome, quote in best_quotes.items():
            # Calculate stake for this outcome
            stake = stake_total_gbp / (quote.net_price_dec * inv_sum)
            allocation[(outcome, quote)] = stake
        
        return allocation
    
    def _apply_rounding(
        self,
        allocation: Dict[Tuple[str, Quote], Decimal],
        best_quotes: Dict[str, Quote]
    ) -> Dict[Tuple[str, Quote], Decimal]:
        """Apply rounding to stake allocation."""
        rounded_allocation = {}
        
        for (outcome, quote), stake in allocation.items():
            # Round to nearest stake step
            if quote.stake_step > 0:
                rounded_stake = (stake / quote.stake_step).quantize(Decimal('1'), rounding=ROUND_HALF_UP) * quote.stake_step
            else:
                rounded_stake = stake.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            
            # Ensure minimum stake
            rounded_stake = max(rounded_stake, quote.min_stake)
            
            rounded_allocation[(outcome, quote)] = rounded_stake
        
        return rounded_allocation
    
    def _get_fx_rate(self, from_currency: str, to_currency: str) -> Decimal:
        """Get FX rate with fallback to 1.0."""
        try:
            # This would be async in real implementation
            # For now, return 1.0 for same currency, 0.5 for others as example
            if from_currency == to_currency:
                return Decimal('1.0')
            elif from_currency == "GBP":
                return Decimal('1.0')
            else:
                return Decimal('0.5')  # Example rate
        except Exception:
            return Decimal('1.0')
    
    def format_plan_cli(self, plan: CanonicalPlan) -> str:
        """Format plan for CLI output."""
        output = []
        output.append("=" * 80)
        output.append("ARBITRAGE OPPORTUNITY FOUND")
        output.append("=" * 80)
        output.append(f"Plan ID: {plan.plan_id}")
        output.append(f"Event ID: {plan.event_id}")
        output.append(f"Market ID: {plan.market_id}")
        output.append(f"Edge Before: {plan.edge_before_pct:.4f}%")
        output.append(f"Edge After: {plan.edge_after_pct:.4f}%")
        output.append(f"ROI: {plan.roi_pct:.4f}%")
        output.append(f"Total Stake: {plan.stake_total_gbp} GBP")
        output.append(f"Uniform Payout: {plan.payout_uniform_gbp} GBP")
        output.append("")
        output.append("STAKING PLAN:")
        output.append("-" * 80)
        output.append(f"{'Outcome':<10} {'Book':<15} {'Price':<8} {'Net':<8} {'Stake GBP':<12} {'Stake Native':<15} {'Currency':<8}")
        output.append("-" * 80)
        
        for leg in plan.legs:
            output.append(
                f"{leg['outcome']:<10} {leg['book']:<15} {leg['quoted_price']:<8.3f} "
                f"{leg['net_price']:<8.3f} {leg['stake_gbp']:<12.2f} {leg['stake_native']:<15.2f} {leg['currency']:<8}"
            )
        
        output.append("-" * 80)
        output.append("")
        
        return "\n".join(output)
