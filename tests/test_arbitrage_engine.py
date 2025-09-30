"""Tests for the arbitrage engine."""

import pytest
from decimal import Decimal
from datetime import datetime

from src.arbitrage.core.arbitrage_engine import ArbitrageEngine
from src.arbitrage.models.events import Event
from src.arbitrage.models.quotes import Quote


@pytest.fixture
def arbitrage_engine():
    """Create arbitrage engine for testing."""
    return ArbitrageEngine(
        min_edge_percentage=Decimal("0.001"),  # 0.1%
        min_edge_after_rounding=Decimal("0.0005"),  # 0.05%
        max_quote_age_ms=60000,  # 60 seconds
        max_odds_deviation_bps=100  # 100 basis points
    )


@pytest.fixture
def sample_event():
    """Create sample event for testing."""
    return Event(
        event_id="test_match_1",
        sport="soccer",
        league="Premier League",
        start_time_utc=datetime.now(),
        home="Team A",
        away="Team B",
        status="upcoming"
    )


@pytest.fixture
def arbitrage_quotes():
    """Create quotes that should produce an arbitrage opportunity."""
    return [
        Quote(
            event_id="test_match_1",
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
            event_id="test_match_1",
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


@pytest.fixture
def no_arbitrage_quotes():
    """Create quotes that should NOT produce an arbitrage opportunity."""
    return [
        Quote(
            event_id="test_match_1",
            market="ML",
            outcome="Team A",
            book="Bookmaker A",
            price=Decimal("1.50"),
            net_price=Decimal("1.50"),
            commission=Decimal("0.0"),
            is_exchange=False,
            currency="GBP",
            min_stake=Decimal("1.00"),
            stake_step=Decimal("0.01"),
            age_ms=5000
        ),
        Quote(
            event_id="test_match_1",
            market="ML",
            outcome="Team B",
            book="Bookmaker B",
            price=Decimal("1.50"),
            net_price=Decimal("1.50"),
            commission=Decimal("0.0"),
            is_exchange=False,
            currency="GBP",
            min_stake=Decimal("1.00"),
            stake_step=Decimal("0.01"),
            age_ms=3000
        )
    ]


def test_detect_arbitrage_success(arbitrage_engine, sample_event, arbitrage_quotes):
    """Test successful arbitrage detection."""
    plan, rejection = arbitrage_engine.detect_arbitrage(sample_event, arbitrage_quotes)
    
    assert plan is not None
    assert rejection is None
    assert plan.event_id == "test_match_1"
    assert plan.market == "ML"
    assert plan.edge_percentage > Decimal("0")
    assert len(plan.legs) == 2


def test_detect_arbitrage_no_opportunity(arbitrage_engine, sample_event, no_arbitrage_quotes):
    """Test arbitrage detection with no opportunity."""
    plan, rejection = arbitrage_engine.detect_arbitrage(sample_event, no_arbitrage_quotes)
    
    assert plan is None
    assert rejection is not None
    assert rejection.reason_code == "NO_ARBITRAGE"


def test_detect_arbitrage_stale_quotes(arbitrage_engine, sample_event):
    """Test arbitrage detection with stale quotes."""
    stale_quotes = [
        Quote(
            event_id="test_match_1",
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
            age_ms=70000  # Stale quote
        )
    ]
    
    plan, rejection = arbitrage_engine.detect_arbitrage(sample_event, stale_quotes)
    
    assert plan is None
    assert rejection is not None
    assert rejection.reason_code == "STALE_QUOTES"


def test_detect_arbitrage_insufficient_outcomes(arbitrage_engine, sample_event):
    """Test arbitrage detection with insufficient outcomes."""
    single_outcome_quotes = [
        Quote(
            event_id="test_match_1",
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
        )
    ]
    
    plan, rejection = arbitrage_engine.detect_arbitrage(sample_event, single_outcome_quotes)
    
    assert plan is None
    assert rejection is not None
    assert rejection.reason_code == "INSUFFICIENT_OUTCOMES"


def test_round_to_stake_step(arbitrage_engine):
    """Test stake rounding functionality."""
    # Test rounding to nearest 0.01
    stake = Decimal("47.623")
    stake_step = Decimal("0.01")
    rounded = arbitrage_engine._round_to_stake_step(stake, stake_step)
    assert rounded == Decimal("47.62")
    
    # Test rounding to nearest 0.10
    stake = Decimal("47.623")
    stake_step = Decimal("0.10")
    rounded = arbitrage_engine._round_to_stake_step(stake, stake_step)
    assert rounded == Decimal("47.60")
    
    # Test rounding to nearest 1.00
    stake = Decimal("47.623")
    stake_step = Decimal("1.00")
    rounded = arbitrage_engine._round_to_stake_step(stake, stake_step)
    assert rounded == Decimal("48.00")


