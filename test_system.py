#!/usr/bin/env python3
"""Test script to verify the arbitrage system works."""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from arbitrage.main import ArbitragePlatform


async def test_csv_scan():
    """Test the system with CSV data."""
    print("Testing arbitrage system with CSV data...")
    
    platform = ArbitragePlatform()
    
    # Test with sample data
    csv_file = "sample_data.csv"
    if not Path(csv_file).exists():
        print(f"Error: {csv_file} not found")
        return False
    
    try:
        opportunities = await platform.run_csv_scan(csv_file)
        print(f"\n✅ Test completed successfully!")
        print(f"Found {len(opportunities)} arbitrage opportunities")
        
        if opportunities:
            print("\nSample opportunity:")
            print(f"Event: {opportunities[0]['event_id']}")
            print(f"Edge: {opportunities[0]['edge_percentage']:.4f}%")
            print(f"ROI: {opportunities[0]['roi_percentage']:.4f}%")
        
        return True
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


async def test_arbitrage_engine():
    """Test the arbitrage engine directly."""
    print("\nTesting arbitrage engine directly...")
    
    from arbitrage.core.arbitrage_engine import ArbitrageEngine
    from arbitrage.models.events import Event
    from arbitrage.models.quotes import Quote
    from decimal import Decimal
    from datetime import datetime
    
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
        return True
    else:
        print(f"❌ Arbitrage engine test failed: {rejection.reason_code}")
        return False


async def main():
    """Run all tests."""
    print("🚀 Starting Sports Arbitrage Platform Tests")
    print("=" * 50)
    
    # Test arbitrage engine
    engine_test = await test_arbitrage_engine()
    
    # Test CSV scan
    csv_test = await test_csv_scan()
    
    print("\n" + "=" * 50)
    if engine_test and csv_test:
        print("🎉 All tests passed! The system is working correctly.")
        return 0
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)


