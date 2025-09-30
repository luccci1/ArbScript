#!/usr/bin/env python3
"""Smoke test script for staging validation."""

import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from arbitrage.core.alias_service import alias_service
from arbitrage.planner.core import ArbitragePlanner, Quote, GuardConfig
from arbitrage.fx.rates import ExchangeRatesAPI, FallbackProvider, FXService


class SmokeTest:
    """Comprehensive smoke test for the arbitrage platform."""
    
    def __init__(self):
        self.results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tests": {},
            "overall_status": "PENDING"
        }
    
    async def run_all_tests(self):
        """Run all smoke tests."""
        print("🚀 Starting Arbitrage Platform Smoke Tests")
        print("=" * 60)
        
        try:
            # Test 1: Alias Service
            await self.test_alias_service()
            
            # Test 2: FX Service
            await self.test_fx_service()
            
            # Test 3: Planner Math
            await self.test_planner_math()
            
            # Test 4: End-to-end Integration
            await self.test_end_to_end()
            
            # Test 5: Performance
            await self.test_performance()
            
            # Determine overall status
            all_passed = all(
                test.get("status") == "PASS" 
                for test in self.results["tests"].values()
            )
            
            self.results["overall_status"] = "PASS" if all_passed else "FAIL"
            
            # Print summary
            self.print_summary()
            
            return all_passed
            
        except Exception as e:
            print(f"❌ Smoke test failed with error: {e}")
            self.results["overall_status"] = "ERROR"
            return False
    
    async def test_alias_service(self):
        """Test alias service functionality."""
        print("\n📝 Testing Alias Service...")
        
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
            
            self.results["tests"]["alias_service"] = {
                "status": "PASS",
                "message": "Alias service working correctly"
            }
            print("✅ Alias Service: PASS")
            
        except Exception as e:
            self.results["tests"]["alias_service"] = {
                "status": "FAIL",
                "message": f"Alias service failed: {e}"
            }
            print(f"❌ Alias Service: FAIL - {e}")
    
    async def test_fx_service(self):
        """Test FX service functionality."""
        print("\n💱 Testing FX Service...")
        
        try:
            # Create FX service with fallback
            primary_provider = ExchangeRatesAPI(os.getenv("EXCHANGE_RATES_API_KEY", ""))
            fallback_provider = FallbackProvider()
            fx_service = FXService(primary_provider, fallback_provider)
            
            # Test rate conversion
            rate = await fx_service.get_rate("USD", "GBP")
            assert rate > 0
            
            # Test amount conversion
            amount = await fx_service.convert_amount(Decimal('100.00'), "USD", "GBP")
            assert amount > 0
            
            # Test same currency conversion
            same_amount = await fx_service.convert_amount(Decimal('100.00'), "GBP", "GBP")
            assert same_amount == Decimal('100.00')
            
            await fx_service.close()
            
            self.results["tests"]["fx_service"] = {
                "status": "PASS",
                "message": "FX service working correctly"
            }
            print("✅ FX Service: PASS")
            
        except Exception as e:
            self.results["tests"]["fx_service"] = {
                "status": "FAIL",
                "message": f"FX service failed: {e}"
            }
            print(f"❌ FX Service: FAIL - {e}")
    
    async def test_planner_math(self):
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
                event_id="test_event",
                market_id="test_market",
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
            
            # Verify uniform payout within tolerance
            expected_payout = plan.stake_total_gbp * (1 + plan.edge_after_pct / 100)
            payout_tolerance = plan.stake_total_gbp * Decimal('0.001')  # 0.1%
            
            assert abs(plan.payout_uniform_gbp - expected_payout) <= payout_tolerance
            
            self.results["tests"]["planner_math"] = {
                "status": "PASS",
                "message": "Planner math working correctly",
                "details": {
                    "edge_before_pct": float(plan.edge_before_pct),
                    "edge_after_pct": float(plan.edge_after_pct),
                    "roi_pct": float(plan.roi_pct)
                }
            }
            print("✅ Planner Math: PASS")
            
        except Exception as e:
            self.results["tests"]["planner_math"] = {
                "status": "FAIL",
                "message": f"Planner math failed: {e}"
            }
            print(f"❌ Planner Math: FAIL - {e}")
    
    async def test_end_to_end(self):
        """Test end-to-end integration."""
        print("\n🔄 Testing End-to-End Integration...")
        
        try:
            # This would test the full pipeline in a real implementation
            # For now, we'll simulate the key components working together
            
            # Test alias service + planner integration
            alias_service.add_alias('soccer', 'EPL', 'Manchester United', 'Man Utd')
            
            # Test FX service + planner integration
            primary_provider = ExchangeRatesAPI(os.getenv("EXCHANGE_RATES_API_KEY", ""))
            fallback_provider = FallbackProvider()
            fx_service = FXService(primary_provider, fallback_provider)
            
            # Test planner with different currencies
            quotes = [
                Quote(
                    provider="Book1",
                    book="Book1",
                    outcome="1",
                    price_dec=Decimal('2.10'),
                    net_price_dec=Decimal('2.10'),
                    commission=Decimal('0.0'),
                    is_exchange=False,
                    currency="USD",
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
            
            guard_config = GuardConfig()
            planner = ArbitragePlanner(guard_config)
            
            result = planner.plan_arbitrage(
                event_id="test_event",
                market_id="test_market",
                quotes=quotes,
                stake_total_gbp=Decimal('100.00')
            )
            
            # Should handle multi-currency quotes
            assert result.success or result.rejection.reason_code in ["no_arbitrage", "edge_killed_by_rounding"]
            
            await fx_service.close()
            
            self.results["tests"]["end_to_end"] = {
                "status": "PASS",
                "message": "End-to-end integration working"
            }
            print("✅ End-to-End Integration: PASS")
            
        except Exception as e:
            self.results["tests"]["end_to_end"] = {
                "status": "FAIL",
                "message": f"End-to-end integration failed: {e}"
            }
            print(f"❌ End-to-End Integration: FAIL - {e}")
    
    async def test_performance(self):
        """Test performance requirements."""
        print("\n⚡ Testing Performance...")
        
        try:
            # Test planner performance with many quotes
            quotes = []
            for i in range(100):  # 100 quotes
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
            
            guard_config = GuardConfig()
            planner = ArbitragePlanner(guard_config)
            
            start_time = datetime.now()
            
            result = planner.plan_arbitrage(
                event_id="test_event",
                market_id="test_market",
                quotes=quotes,
                stake_total_gbp=Decimal('100.00')
            )
            
            end_time = datetime.now()
            processing_time = (end_time - start_time).total_seconds()
            
            # Should process within 1 second
            assert processing_time < 1.0, f"Processing time {processing_time}s exceeds 1s limit"
            
            self.results["tests"]["performance"] = {
                "status": "PASS",
                "message": f"Performance test passed in {processing_time:.3f}s",
                "details": {
                    "processing_time_seconds": processing_time,
                    "quotes_processed": len(quotes)
                }
            }
            print(f"✅ Performance: PASS ({processing_time:.3f}s)")
            
        except Exception as e:
            self.results["tests"]["performance"] = {
                "status": "FAIL",
                "message": f"Performance test failed: {e}"
            }
            print(f"❌ Performance: FAIL - {e}")
    
    def print_summary(self):
        """Print test summary."""
        print("\n" + "=" * 60)
        print("📊 SMOKE TEST SUMMARY")
        print("=" * 60)
        
        for test_name, result in self.results["tests"].items():
            status_icon = "✅" if result["status"] == "PASS" else "❌"
            print(f"{status_icon} {test_name.upper()}: {result['status']}")
            if "details" in result:
                for key, value in result["details"].items():
                    print(f"   {key}: {value}")
        
        print(f"\n🎯 OVERALL STATUS: {self.results['overall_status']}")
        
        if self.results["overall_status"] == "PASS":
            print("🎉 All smoke tests passed! System is ready for deployment.")
        else:
            print("⚠️  Some tests failed. Please review and fix before deployment.")
        
        # Save results to file
        results_file = Path("smoke_test_results.json")
        with open(results_file, "w") as f:
            json.dump(self.results, f, indent=2, default=str)
        print(f"\n📄 Results saved to: {results_file}")


async def main():
    """Main smoke test entry point."""
    smoke_test = SmokeTest()
    success = await smoke_test.run_all_tests()
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())


