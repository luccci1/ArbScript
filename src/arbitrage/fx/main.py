"""FX service main application."""

import asyncio
import os
from datetime import datetime, timezone

from .rates import ExchangeRatesAPI, FallbackProvider, FXService


async def main():
    """Main FX service loop."""
    # Initialize providers
    primary_provider = ExchangeRatesAPI(os.getenv("EXCHANGE_RATES_API_KEY", ""))
    fallback_provider = FallbackProvider()
    
    # Create FX service
    fx_service = FXService(primary_provider, fallback_provider)
    
    try:
        print("Starting FX service...")
        
        while True:
            try:
                # Update all rates
                rates = await fx_service.get_all_rates("GBP")
                print(f"Updated {len(rates)} exchange rates at {datetime.now(timezone.utc)}")
                
                # Wait 5 minutes before next update
                await asyncio.sleep(300)
                
            except Exception as e:
                print(f"Error in FX service loop: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retry
                
    except KeyboardInterrupt:
        print("FX service stopped by user")
    finally:
        await fx_service.close()


if __name__ == "__main__":
    asyncio.run(main())


