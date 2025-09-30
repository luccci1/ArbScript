# Sports Arbitrage Advisory Platform

A comprehensive system that continuously scans odds from UK and Ukrainian bookmakers and exchanges, identifies arbitrage opportunities, and produces advisory instructions without placing bets.

## Features

- **Multi-API Integration**: Supports Betfair Exchange, The Odds API, and Ukrainian bookmakers
- **Real-time Odds Processing**: Continuous scanning with configurable intervals
- **Arbitrage Detection**: Advanced algorithms to identify surebet opportunities
- **Stake Optimization**: Calculates optimal stake distribution for guaranteed profit
- **Multiple Output Formats**: CLI, JSON, Telegram, and Slack integration
- **Comprehensive Guardrails**: Staleness checks, edge thresholds, and validation
- **Monitoring & Alerts**: Built-in monitoring with Prometheus metrics

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 13+
- Redis 6+
- API keys for bookmakers/exchanges

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd Arbitrage
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp config.env.example .env
# Edit .env with your API keys and database credentials
```

4. Set up the database:
```bash
# Create database
createdb arbitrage_db

# Run migrations
alembic upgrade head
```

### Usage

#### Phase 1: CSV Input/Output (Current)

Test the arbitrage engine with sample data:

```bash
python -m src.arbitrage.main sample_data.csv
```

#### Phase 2: Live API Integration

Run with live API data:

```bash
python -m src.arbitrage.main
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:password@localhost:5432/arbitrage_db` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `MIN_EDGE_PERCENTAGE` | Minimum edge before rounding | `0.3%` |
| `MIN_EDGE_AFTER_ROUNDING` | Minimum edge after rounding | `0.1%` |
| `MAX_QUOTE_AGE_MS` | Maximum quote age in milliseconds | `30000` |

### API Keys

Configure the following API keys in your `.env` file:

- **Betfair**: `BETFAIR_API_KEY`, `BETFAIR_USERNAME`, `BETFAIR_PASSWORD`, `BETFAIR_APP_KEY`
- **The Odds API**: `ODDS_API_KEY`
- **Ukrainian Bookmakers**: `PARIMATCH_API_KEY`, `VBET_API_KEY`, `FAVBET_API_KEY`

## Architecture

### Core Components

1. **Arbitrage Engine** (`src/arbitrage/core/arbitrage_engine.py`)
   - Detects arbitrage opportunities
   - Calculates optimal stake distribution
   - Applies guardrails and validation

2. **Quote Processor** (`src/arbitrage/core/quote_processor.py`)
   - Normalizes odds from different sources
   - Handles fuzzy team name matching
   - Converts between odds formats

3. **API Providers** (`src/arbitrage/api/`)
   - Betfair Exchange integration
   - The Odds API integration
   - Ukrainian bookmaker APIs

4. **Data Models** (`src/arbitrage/models/`)
   - Event, Quote, Plan, and Rejection models
   - SQLAlchemy ORM with async support

### Database Schema

- **events**: Sports events with teams and start times
- **quotes**: Betting odds from various sources
- **plans**: Generated arbitrage opportunities
- **plan_legs**: Individual betting instructions
- **rejections**: Failed arbitrage attempts with reasons

## Development

### Running Tests

```bash
pytest tests/
```

### Code Formatting

```bash
black src/
isort src/
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head
```

## API Output Examples

### CLI Output

```
================================================================================
ARBITRAGE OPPORTUNITY FOUND
================================================================================
Event ID: match_1
Market: ML
Edge: 0.4523%
ROI: 0.4523%
Total Stake: 100.00 GBP

STAKING PLAN:
--------------------------------------------------------------------------------
Outcome     Book             Price    Stake        Payout
--------------------------------------------------------------------------------
Team A      Betfair          2.200    47.62        104.76
Team B      Bet365           1.800    52.38        94.28
--------------------------------------------------------------------------------
```

### JSON Output

```json
{
  "plan_id": "uuid-here",
  "event_id": "match_1",
  "market": "ML",
  "edge_percentage": 0.4523,
  "roi_percentage": 0.4523,
  "stake_total": 100.0,
  "currency": "GBP",
  "legs": [
    {
      "outcome": "Team A",
      "book": "Betfair",
      "quoted_price": 2.200,
      "net_price": 2.090,
      "stake": 47.62,
      "stake_native": 47.62,
      "currency": "GBP",
      "expected_payout": 104.76,
      "fx_rate": 1.000000
    }
  ]
}
```

## Roadmap

### Phase 1: Core Engine ✅
- [x] Database schema and models
- [x] Arbitrage detection engine
- [x] CSV input/output support
- [x] Basic CLI interface

### Phase 2: API Integration (In Progress)
- [x] Betfair Exchange API
- [x] The Odds API integration
- [ ] Ukrainian bookmaker APIs
- [ ] Real-time WebSocket feeds

### Phase 3: Advisory Output
- [ ] Enhanced CLI formatting
- [ ] JSON API endpoints
- [ ] Telegram bot integration
- [ ] Slack notifications

### Phase 4: Monitoring & Dashboard
- [ ] Prometheus metrics
- [ ] Grafana dashboards
- [ ] Alert management
- [ ] Performance monitoring

### Phase 5: Extended Markets
- [ ] Totals/Over-Under markets
- [ ] Handicap/Spread markets
- [ ] Asian Handicap
- [ ] Live betting support

## Legal Disclaimer

This software is for educational and research purposes only. Users are responsible for ensuring compliance with local gambling laws and regulations. The software does not place bets automatically and requires manual intervention for all betting activities.

## License

[Add your license here]

## Support

For questions or issues, please [create an issue](link-to-issues) or contact the development team.


