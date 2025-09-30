"""Market model for betting markets."""

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import String, DateTime, Numeric, ForeignKey, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Market(Base):
    """Betting market model."""
    
    __tablename__ = "markets"
    
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("events.event_id"), nullable=False)
    market_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'ml' | '1x2' | 'totals' | 'spread'
    line: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)  # totals/spreads
    side: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)  # 'over'|'under' or '+'|'-'
    status: Mapped[str] = mapped_column(String(20), default="open")  # 'open'|'suspended'|'settled'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="markets")
    quotes: Mapped[List["Quote"]] = relationship("Quote", back_populates="market")
    plans: Mapped[List["Plan"]] = relationship("Plan", back_populates="market")
    rejections: Mapped[List["Rejection"]] = relationship("Rejection", back_populates="market")
    settlements: Mapped[List["Settlement"]] = relationship("Settlement", back_populates="market")
    
    # Unique constraint
    __table_args__ = (
        UniqueConstraint(
            'event_id', 'market_type', 'line', 'side',
            name='uq_market_event_type_line_side'
        ),
    )
    
    def __repr__(self) -> str:
        return f"<Market(id={self.market_id}, type={self.market_type}, line={self.line})>"
