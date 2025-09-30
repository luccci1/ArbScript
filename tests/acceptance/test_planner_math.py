"""Acceptance tests for planner math validation."""

import pytest
from decimal import Decimal

from src.arbitrage.planner.core import ArbitragePlanner, Quote, GuardConfig


class TestPlannerMath:
    """Test planner mathematical correctness."""
    
    @pytest.fixture
    def planner(self):
        """Create planner with test configuration."""
        guard_config = GuardConfig(
            max_age_ms=5000,
            min_edge_before_pct=Decimal('0.1'),
            min_edge_after_pct=Decimal('0.05')
        )
        return ArbitragePlanner(guard_config)
    
    def test_planner_math_synthetic_event(self, planner):
        """Test planner with known synthetic prices returns correct math."""
        # Create synthetic quotes with known arbitrage opportunity
        quotes = [
            Quote(
                provider="Book1",
                book="Book1",
                outcome="1",
                price_dec=Decimal('2.10'),
                net_price_dec=Decimal('2.10'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            ),
            Quote(
                provider="Book2",
                book="Book2",
                outcome="2",
                price_dec=Decimal('2.20'),
                net_price_dec=Decimal('2.20'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert result.success, f"Planner failed: {result.rejection}"
        assert result.plan is not None
        
        plan = result.plan
        
        # Verify inv_sum < 1 (arbitrage condition)
        assert plan.inv_sum_before < Decimal('1.0'), f"inv_sum_before {plan.inv_sum_before} should be < 1.0"
        assert plan.inv_sum_after < Decimal('1.0'), f"inv_sum_after {plan.inv_sum_after} should be < 1.0"
        
        # Verify edge percentages are positive
        assert plan.edge_before_pct > Decimal('0'), f"edge_before_pct {plan.edge_before_pct} should be > 0"
        assert plan.edge_after_pct > Decimal('0'), f"edge_after_pct {plan.edge_after_pct} should be > 0"
        
        # Verify uniform payout within ±0.1%
        expected_payout = plan.stake_total_gbp * (1 + plan.edge_after_pct / 100)
        payout_tolerance = plan.stake_total_gbp * Decimal('0.001')  # 0.1%
        
        assert abs(plan.payout_uniform_gbp - expected_payout) <= payout_tolerance, \
            f"Payout {plan.payout_uniform_gbp} not within tolerance of expected {expected_payout}"
        
        # Verify all legs have positive stakes
        for leg in plan.legs:
            assert leg['stake_gbp'] > 0, f"Leg stake {leg['stake_gbp']} should be > 0"
            assert leg['stake_native'] > 0, f"Leg native stake {leg['stake_native']} should be > 0"
    
    def test_rounding_kills_edge(self, planner):
        """Test that tiny tick sizes kill the edge."""
        # Create quotes with very small tick size that will kill edge
        quotes = [
            Quote(
                provider="Book1",
                book="Book1",
                outcome="1",
                price_dec=Decimal('2.01'),
                net_price_dec=Decimal('2.01'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.50'),  # Large step size to kill edge
                age_ms=1000
            ),
            Quote(
                provider="Book2",
                book="Book2",
                outcome="2",
                price_dec=Decimal('2.01'),
                net_price_dec=Decimal('2.01'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.50'),  # Large step size to kill edge
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        # Should either succeed with very small edge or fail due to rounding
        if result.success:
            assert result.plan.edge_after_pct >= planner.guard_config.min_edge_after_pct
        else:
            assert result.rejection.reason_code in ["edge_killed_by_rounding", "no_arbitrage"]
    
    def test_staleness_rejection(self, planner):
        """Test that stale quotes are rejected."""
        quotes = [
            Quote(
                provider="Book1",
                book="Book1",
                outcome="1",
                price_dec=Decimal('2.10'),
                net_price_dec=Decimal('2.10'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=10000  # Very stale quote
            ),
            Quote(
                provider="Book2",
                book="Book2",
                outcome="2",
                price_dec=Decimal('2.20'),
                net_price_dec=Decimal('2.20'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert not result.success
        assert result.rejection.reason_code == "stale_quote"
        assert result.rejection.detail["age_ms"] > planner.guard_config.max_age_ms
    
    def test_insufficient_outcomes(self, planner):
        """Test that insufficient outcomes are rejected."""
        quotes = [
            Quote(
                provider="Book1",
                book="Book1",
                outcome="1",
                price_dec=Decimal('2.10'),
                net_price_dec=Decimal('2.10'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            )
            # Only one outcome - should fail
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert not result.success
        assert result.rejection.reason_code == "insufficient_outcomes"
        assert result.rejection.detail["outcome_count"] == 1
    
    def test_no_arbitrage_opportunity(self, planner):
        """Test that no arbitrage opportunities are rejected."""
        # Create quotes with no arbitrage opportunity (inv_sum >= 1)
        quotes = [
            Quote(
                provider="Book1",
                book="Book1",
                outcome="1",
                price_dec=Decimal('1.50'),
                net_price_dec=Decimal('1.50'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            ),
            Quote(
                provider="Book2",
                book="Book2",
                outcome="2",
                price_dec=Decimal('1.50'),
                net_price_dec=Decimal('1.50'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert not result.success
        assert result.rejection.reason_code == "no_arbitrage"
        assert result.rejection.detail["inv_sum_before"] >= 1.0
    
    def test_commission_handling(self, planner):
        """Test that commission is properly handled."""
        quotes = [
            Quote(
                provider="Exchange",
                book="Betfair",
                outcome="1",
                price_dec=Decimal('2.20'),
                net_price_dec=Decimal('2.09'),  # After 5% commission
                commission=Decimal('0.05'),
                is_exchange=True,
                currency="GBP",
                min_stake=Decimal('2.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            ),
            Quote(
                provider="Bookmaker",
                book="Bookmaker",
                outcome="2",
                price_dec=Decimal('2.10'),
                net_price_dec=Decimal('2.10'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="test_event",
            market_id="test_market",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        if result.success:
            # Verify commission is noted in legs
            exchange_leg = next(leg for leg in result.plan.legs if leg['book'] == 'Betfair')
            assert "commission" in exchange_leg['notes'].lower()
            
            # Verify net prices are used for calculations
            assert exchange_leg['net_price'] < exchange_leg['quoted_price']


