#!/usr/bin/env python3
"""Simple test script to verify the arbitrage system works without pandas."""

import asyncio
import sys
from pathlib import Path
from decimal import Decimal
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from arbitrage.core.arbitrage_engine import ArbitrageEngine
from arbitrage.core.quote_processor import QuoteProcessor
from arbitrage.core.plan_generator import PlanGenerator
from arbitrage.models.events import Event
from arbitrage.models.quotes import Quote


async def test_arbitrage_engine():
    """Test the arbitrage engine directly."""
    print("Testing arbitrage engine...")
    
    # Create test data
    event = Event(
        event_id="test_match",
        sport="soccer",
        league="Test League",
        start_time_utc=datetime.now(),
        home="Team A",
        away="Team B"
    )
    
    quotes = [
        Quote(
            event_id="test_match",
            market="ML",
            outcome="Team A",
            book="Bookmaker A",
            price=Decimal("2.10"),
            net_price=Decimal("2.10"),
            commission=Decimal("0.0"),
            is_exchange=False,
            currency="GBP",
            min_stake=Decimal("1.00"),
            stake_step=Decimal("0.01"),
            age_ms=5000
        ),
        Quote(
            event_id="test_match",
            market="ML",
            outcome="Team B",
            book="Bookmaker B",
            price=Decimal("2.20"),
            net_price=Decimal("2.20"),
            commission=Decimal("0.0"),
            is_exchange=False,
            currency="GBP",
            min_stake=Decimal("1.00"),
            stake_step=Decimal("0.01"),
            age_ms=3000
        )
    ]
    
    engine = ArbitrageEngine()
    plan, rejection = engine.detect_arbitrage(event, quotes)
    
    if plan:
        print("✅ Arbitrage engine test passed!")
        print(f"Found arbitrage with {plan.edge_percentage:.4f}% edge")
        print(f"ROI: {plan.roi_percentage:.4f}%")
        print(f"Total stake: {plan.stake_total} GBP")
        print(f"Number of legs: {len(plan.legs)}")
        return True
    else:
        print(f"❌ Arbitrage engine test failed: {rejection.reason_code}")
        return False


def test_quote_processor():
    """Test the quote processor."""
    print("\nTesting quote processor...")
    
    processor = QuoteProcessor()
    
    # Test odds conversion
    decimal_odds = processor.convert_odds_format(2.5, "decimal")
    assert decimal_odds == Decimal("2.5")
    
    fractional_odds = processor.convert_odds_format(3/2, "fractional")
    assert fractional_odds == Decimal("2.5")
    
    american_odds = processor.convert_odds_format(150, "american")
    assert american_odds == Decimal("2.5")
    
    print("✅ Quote processor test passed!")
    return True


def test_plan_generator():
    """Test the plan generator."""
    print("\nTesting plan generator...")
    
    generator = PlanGenerator()
    
    # Create a mock plan
    from arbitrage.models.plans import Plan, PlanLeg
    
    plan = Plan(
        plan_id="test_plan",
        event_id="test_match",
        market="ML",
        edge_percentage=Decimal("0.5"),
        inv_sum=Decimal("0.995"),
        stake_total=Decimal("100.00"),
        roi_percentage=Decimal("0.5")
    )
    
    plan.legs = [
        PlanLeg(
            plan_id="test_plan",
            outcome="Team A",
            book="Bookmaker A",
            quoted_price=Decimal("2.10"),
            net_price=Decimal("2.10"),
            currency="GBP",
            stake=Decimal("47.62"),
            stake_native=Decimal("47.62"),
            fx_rate=Decimal("1.0"),
            expected_payout=Decimal("100.00")
        )
    ]
    
    # Test CLI formatting
    cli_output = generator.format_plan_for_cli(plan)
    assert "ARBITRAGE OPPORTUNITY FOUND" in cli_output
    assert "Team A" in cli_output
    
    # Test JSON formatting
    json_output = generator.format_plan_for_json(plan)
    assert json_output["plan_id"] == "test_plan"
    assert json_output["edge_percentage"] == 0.5
    
    print("✅ Plan generator test passed!")
    return True


async def main():
    """Run all tests."""
    print("🚀 Starting Sports Arbitrage Platform Tests")
    print("=" * 50)
    
    # Test quote processor
    processor_test = test_quote_processor()
    
    # Test plan generator
    generator_test = test_plan_generator()
    
    # Test arbitrage engine
    engine_test = await test_arbitrage_engine()
    
    print("\n" + "=" * 50)
    if processor_test and generator_test and engine_test:
        print("🎉 All tests passed! The core system is working correctly.")
        return 0
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)


