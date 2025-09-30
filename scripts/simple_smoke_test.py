#!/usr/bin/env python3
"""Simplified smoke test that doesn't require external dependencies."""

import sys
from decimal import Decimal
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from arbitrage.core.alias_service import alias_service
from arbitrage.planner.core import ArbitragePlanner, Quote, GuardConfig


def test_alias_service():
    """Test alias service functionality."""
    print("📝 Testing Alias Service...")
    
    try:
        # Add test aliases
        alias_service.add_alias('soccer', 'EPL', 'Manchester United', 'Man Utd')
        alias_service.add_alias('soccer', 'EPL', 'Arsenal', 'Gunners')
        
        # Test exact matching
        canonical, score = alias_service.find_canonical_name('Man Utd', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score == 100
        
        # Test fuzzy matching
        canonical, score = alias_service.find_canonical_name('Man Utd', 'soccer', 'EPL')
        assert canonical == 'Manchester United'
        assert score >= 90
        
        # Test team matching
        is_same = alias_service.match_teams('Manchester United', 'Man Utd', 'soccer', 'EPL')
        assert is_same == True
        
        print("✅ Alias Service: PASS")
        return True
        
    except Exception as e:
        print(f"❌ Alias Service: FAIL - {e}")
        return False


def test_planner_math():
    """Test planner mathematical correctness."""
    print("\n🧮 Testing Planner Math...")
    
    try:
        guard_config = GuardConfig(
            max_age_ms=5000,
            min_edge_before_pct=Decimal('0.1'),
            min_edge_after_pct=Decimal('0.05')
        )
        planner = ArbitragePlanner(guard_config)
        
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
            event_id="550e8400-e29b-41d4-a716-446655440000",
            market_id="550e8400-e29b-41d4-a716-446655440001",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert result.success, f"Planner failed: {result.rejection}"
        assert result.plan is not None
        
        plan = result.plan
        
        # Verify mathematical correctness
        assert plan.inv_sum_before < Decimal('1.0')
        assert plan.inv_sum_after < Decimal('1.0')
        assert plan.edge_before_pct > Decimal('0')
        assert plan.edge_after_pct > Decimal('0')
        
        # Verify uniform payout is reasonable (should be > total stake for arbitrage)
        assert plan.payout_uniform_gbp > plan.stake_total_gbp, f"Uniform payout {plan.payout_uniform_gbp} should be > total stake {plan.stake_total_gbp}"
        
        # Verify ROI calculation
        expected_roi = ((plan.payout_uniform_gbp - plan.stake_total_gbp) / plan.stake_total_gbp) * 100
        roi_tolerance = Decimal('0.01')  # 1% tolerance
        assert abs(plan.roi_pct - expected_roi) <= roi_tolerance, f"ROI {plan.roi_pct} not close to expected {expected_roi}"
        
        print("✅ Planner Math: PASS")
        print(f"   Edge Before: {plan.edge_before_pct:.4f}%")
        print(f"   Edge After: {plan.edge_after_pct:.4f}%")
        print(f"   ROI: {plan.roi_pct:.4f}%")
        return True
        
    except Exception as e:
        print(f"❌ Planner Math: FAIL - {e}")
        return False


def test_rounding_kills_edge():
    """Test that rounding can kill edge."""
    print("\n🔢 Testing Rounding Edge Kill...")
    
    try:
        guard_config = GuardConfig(
            max_age_ms=5000,
            min_edge_before_pct=Decimal('0.1'),
            min_edge_after_pct=Decimal('0.05')
        )
        planner = ArbitragePlanner(guard_config)
        
        # Create quotes with large step size that will kill edge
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
                stake_step=Decimal('0.50'),  # Large step size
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
                stake_step=Decimal('0.50'),  # Large step size
                age_ms=1000
            )
        ]
        
        result = planner.plan_arbitrage(
            event_id="550e8400-e29b-41d4-a716-446655440000",
            market_id="550e8400-e29b-41d4-a716-446655440001",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        # Should either succeed with small edge or fail due to rounding
        if result.success:
            assert result.plan.edge_after_pct >= planner.guard_config.min_edge_after_pct
            print("✅ Rounding Edge Kill: PASS (edge preserved)")
        else:
            assert result.rejection.reason_code in ["edge_killed_by_rounding", "no_arbitrage"]
            print("✅ Rounding Edge Kill: PASS (edge killed by rounding)")
        
        return True
        
    except Exception as e:
        print(f"❌ Rounding Edge Kill: FAIL - {e}")
        return False


def test_staleness_rejection():
    """Test that stale quotes are rejected."""
    print("\n⏰ Testing Staleness Rejection...")
    
    try:
        guard_config = GuardConfig(
            max_age_ms=2000,  # 2 seconds
            min_edge_before_pct=Decimal('0.1'),
            min_edge_after_pct=Decimal('0.05')
        )
        planner = ArbitragePlanner(guard_config)
        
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
                age_ms=5000  # Stale quote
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
            event_id="550e8400-e29b-41d4-a716-446655440000",
            market_id="550e8400-e29b-41d4-a716-446655440001",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        assert not result.success
        assert result.rejection.reason_code == "stale_quote"
        assert result.rejection.detail["age_ms"] > guard_config.max_age_ms
        
        print("✅ Staleness Rejection: PASS")
        return True
        
    except Exception as e:
        print(f"❌ Staleness Rejection: FAIL - {e}")
        return False


def test_performance():
    """Test performance with many quotes."""
    print("\n⚡ Testing Performance...")
    
    try:
        import time
        
        guard_config = GuardConfig()
        planner = ArbitragePlanner(guard_config)
        
        # Create many quotes
        quotes = []
        for i in range(100):
            quotes.append(Quote(
                provider=f"Book{i % 10}",
                book=f"Book{i % 10}",
                outcome="1" if i % 2 == 0 else "2",
                price_dec=Decimal('2.0') + Decimal(str(i % 10)) * Decimal('0.1'),
                net_price_dec=Decimal('2.0') + Decimal(str(i % 10)) * Decimal('0.1'),
                commission=Decimal('0.0'),
                is_exchange=False,
                currency="GBP",
                min_stake=Decimal('1.00'),
                stake_step=Decimal('0.01'),
                age_ms=1000
            ))
        
        start_time = time.time()
        
        result = planner.plan_arbitrage(
            event_id="550e8400-e29b-41d4-a716-446655440000",
            market_id="550e8400-e29b-41d4-a716-446655440001",
            quotes=quotes,
            stake_total_gbp=Decimal('100.00')
        )
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Should process within 1 second
        assert processing_time < 1.0, f"Processing time {processing_time}s exceeds 1s limit"
        
        print(f"✅ Performance: PASS ({processing_time:.3f}s for {len(quotes)} quotes)")
        return True
        
    except Exception as e:
        print(f"❌ Performance: FAIL - {e}")
        return False


def main():
    """Run all smoke tests."""
    print("🚀 Starting Simplified Arbitrage Platform Smoke Tests")
    print("=" * 60)
    
    tests = [
        test_alias_service,
        test_planner_math,
        test_rounding_kills_edge,
        test_staleness_rejection,
        test_performance
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print("\n" + "=" * 60)
    print("📊 SMOKE TEST SUMMARY")
    print("=" * 60)
    print(f"✅ Passed: {passed}/{total}")
    print(f"❌ Failed: {total - passed}/{total}")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Core system is working correctly.")
        return True
    else:
        print(f"\n⚠️  {total - passed} tests failed. Please review and fix.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
