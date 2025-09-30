"""Quote model for betting odds."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, DateTime, Numeric, Integer, Boolean, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Quote(Base):
    """Betting odds quote model."""
    
    __tablename__ = "quotes"
    
    quote_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("events.event_id"), nullable=False)
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.market_id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    book: Mapped[str] = mapped_column(String(50), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)  # 'A','B' or '1','X','2'
    price_dec: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    net_price_dec: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)  # after commission
    commission: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.0000"))
    is_exchange: Mapped[bool] = mapped_column(Boolean, default=False)
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    min_stake: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stake_step: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    age_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    ts_collected: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="quotes")
    market: Mapped["Market"] = relationship("Market", back_populates="quotes")
    
    # Indexes
    __table_args__ = (
        Index('idx_quotes_event_market_time', 'event_id', 'market_id', 'ts_collected'),
    )
    
    def __repr__(self) -> str:
        return f"<Quote(book={self.book}, {self.outcome}@{self.price_dec})>"
