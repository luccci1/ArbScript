"""Quote model for betting odds."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, DateTime, Numeric, Integer, Boolean, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Quote(Base):
    """Betting odds quote model."""
    
    __tablename__ = "quotes"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(50), ForeignKey("events.event_id"), nullable=False)
    market: Mapped[str] = mapped_column(String(20), nullable=False)  # ML, 1X2, etc.
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)  # A, B, 1, X, 2, etc.
    book: Mapped[str] = mapped_column(String(50), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    net_price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    commission: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.0000"))
    is_exchange: Mapped[bool] = mapped_column(Boolean, default=False)
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    min_stake: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stake_step: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    age_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="quotes")
    
    def __repr__(self) -> str:
        return f"<Quote(book={self.book}, {self.outcome}@{self.price})>"
