"""Planner service main application."""

import asyncio
import os
from datetime import datetime, timezone

from .core import ArbitragePlanner, GuardConfig


class PlannerService:
    """Main planner service."""
    
    def __init__(self):
        self.guard_config = GuardConfig(
            max_age_ms=int(os.getenv("MAX_AGE_MS", "1500")),
            min_edge_before_pct=float(os.getenv("MIN_EDGE_BEFORE_PCT", "0.30")),
            min_edge_after_pct=float(os.getenv("MIN_EDGE_AFTER_PCT", "0.10")),
            max_price_delta_bps=int(os.getenv("MAX_PRICE_DELTA_BPS", "250"))
        )
        self.planner = ArbitragePlanner(self.guard_config)
    
    async def run(self):
        """Run the planner service."""
        print("Starting planner service...")
        
        while True:
            try:
                # This would normally consume from Redis Streams
                # For now, just wait
                await asyncio.sleep(1)
                
            except KeyboardInterrupt:
                print("Planner service stopped by user")
                break
            except Exception as e:
                print(f"Error in planner service: {e}")
                await asyncio.sleep(5)


async def main():
    """Main entry point for planner service."""
    service = PlannerService()
    await service.run()


if __name__ == "__main__":
    asyncio.run(main())


