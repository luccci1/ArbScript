"""Main application entry point."""

import asyncio
import os
from decimal import Decimal
from typing import List

from .core import ArbitrageEngine, QuoteProcessor, PlanGenerator
from .api import BetfairAPI, OddsAPI, UkrainianAPIs
from .data import get_database_manager
from .models import Event, Quote


class ArbitragePlatform:
    """Main arbitrage platform application."""
    
    def __init__(self):
        self.arbitrage_engine = ArbitrageEngine(
            min_edge_percentage=Decimal(os.getenv("MIN_EDGE_PERCENTAGE", "0.003")),
            min_edge_after_rounding=Decimal(os.getenv("MIN_EDGE_AFTER_ROUNDING", "0.001")),
            max_quote_age_ms=int(os.getenv("MAX_QUOTE_AGE_MS", "30000")),
            max_odds_deviation_bps=int(os.getenv("MAX_ODDS_DEVIATION_BPS", "50"))
        )
        self.quote_processor = QuoteProcessor()
        self.plan_generator = PlanGenerator()
        
        # Initialize API providers
        self.betfair = BetfairAPI(
            api_key=os.getenv("BETFAIR_API_KEY", ""),
            username=os.getenv("BETFAIR_USERNAME", ""),
            password=os.getenv("BETFAIR_PASSWORD", ""),
            app_key=os.getenv("BETFAIR_APP_KEY", "")
        )
        
        self.odds_api = OddsAPI(
            api_key=os.getenv("ODDS_API_KEY", "")
        )
        
        self.ukrainian_apis = UkrainianAPIs(
            parimatch_key=os.getenv("PARIMATCH_API_KEY", ""),
            vbet_key=os.getenv("VBET_API_KEY", ""),
            favbet_key=os.getenv("FAVBET_API_KEY", "")
        )
    
    async def run_arbitrage_scan(self, sport: str = "soccer") -> List[dict]:
        """Run a complete arbitrage scan."""
        print(f"Starting arbitrage scan for {sport}...")
        
        # Get events from all APIs
        all_events = []
        all_quotes = []
        
        # Betfair
        try:
            async with self.betfair as bf:
                events = await bf.get_events(sport)
                all_events.extend(events)
                
                for event in events:
                    odds = await bf.get_odds(event["id"])
                    all_quotes.extend(odds)
        except Exception as e:
            print(f"Error with Betfair: {e}")
        
        # Odds API
        try:
            async with self.odds_api as oa:
                events = await oa.get_events(sport)
                all_events.extend(events)
                
                odds = await oa.get_all_odds(sport)
                all_quotes.extend(odds)
        except Exception as e:
            print(f"Error with Odds API: {e}")
        
        # Ukrainian APIs
        try:
            async with self.ukrainian_apis as ua:
                events = await ua.get_events(sport)
                all_quotes.extend(events)
                
                for event in events:
                    odds = await ua.get_odds(event["id"])
                    all_quotes.extend(odds)
        except Exception as e:
            print(f"Error with Ukrainian APIs: {e}")
        
        print(f"Found {len(all_events)} events and {len(all_quotes)} quotes")
        
        # Process and normalize quotes
        normalized_quotes = self.quote_processor.normalize_quotes(all_quotes)
        print(f"Normalized {len(normalized_quotes)} quotes")
        
        # Group quotes by event
        quotes_by_event = {}
        for quote in normalized_quotes:
            event_id = quote.event_id
            if event_id not in quotes_by_event:
                quotes_by_event[event_id] = []
            quotes_by_event[event_id].append(quote)
        
        # Find arbitrage opportunities
        opportunities = []
        
        for event_id, quotes in quotes_by_event.items():
            # Create event object
            event_data = next((e for e in all_events if e["id"] == event_id), {})
            event = Event(
                event_id=event_id,
                sport=event_data.get("sport", "soccer"),
                league=event_data.get("league", ""),
                start_time_utc=event_data.get("start_time"),
                home=event_data.get("home_team", ""),
                away=event_data.get("away_team", ""),
                status=event_data.get("status", "upcoming")
            )
            
            # Check for arbitrage
            plan, rejection = self.arbitrage_engine.detect_arbitrage(event, quotes)
            
            if plan:
                opportunities.append(self.plan_generator.format_plan_for_json(plan))
                print(self.plan_generator.format_plan_for_cli(plan))
            elif rejection:
                print(f"Rejected {event_id}: {rejection.reason_code} - {rejection.detail}")
        
        return opportunities
    
    async def run_csv_scan(self, csv_file: str) -> List[dict]:
        """Run arbitrage scan from CSV file (Phase 1)."""
        import pandas as pd
        
        print(f"Loading data from {csv_file}...")
        
        # Load CSV data
        df = pd.read_csv(csv_file)
        
        # Convert to quotes
        quotes = []
        for _, row in df.iterrows():
            quote = Quote(
                event_id=row["event_id"],
                market=row.get("market", "ML"),
                outcome=row["outcome"],
                book=row["book"],
                price=Decimal(str(row["price"])),
                net_price=Decimal(str(row.get("net_price", row["price"]))),
                commission=Decimal(str(row.get("commission", "0"))),
                is_exchange=row.get("is_exchange", False),
                currency=row.get("currency", "GBP"),
                min_stake=Decimal(str(row.get("min_stake", "1.00"))),
                stake_step=Decimal(str(row.get("stake_step", "0.01"))),
                age_ms=row.get("age_ms", 0)
            )
            quotes.append(quote)
        
        # Group by event
        quotes_by_event = {}
        for quote in quotes:
            event_id = quote.event_id
            if event_id not in quotes_by_event:
                quotes_by_event[event_id] = []
            quotes_by_event[event_id].append(quote)
        
        # Find arbitrage opportunities
        opportunities = []
        
        for event_id, event_quotes in quotes_by_event.items():
            # Create dummy event
            event = Event(
                event_id=event_id,
                sport="soccer",
                league="Test League",
                start_time_utc="2024-01-01T12:00:00Z",
                home="Team A",
                away="Team B"
            )
            
            # Check for arbitrage
            plan, rejection = self.arbitrage_engine.detect_arbitrage(event, event_quotes)
            
            if plan:
                opportunities.append(self.plan_generator.format_plan_for_json(plan))
                print(self.plan_generator.format_plan_for_cli(plan))
            elif rejection:
                print(f"Rejected {event_id}: {rejection.reason_code} - {rejection.detail}")
        
        return opportunities


async def main():
    """Main entry point."""
    platform = ArbitragePlatform()
    
    # Check if CSV file is provided
    import sys
    if len(sys.argv) > 1 and sys.argv[1].endswith('.csv'):
        opportunities = await platform.run_csv_scan(sys.argv[1])
    else:
        opportunities = await platform.run_arbitrage_scan()
    
    print(f"\nFound {len(opportunities)} arbitrage opportunities")


if __name__ == "__main__":
    asyncio.run(main())


