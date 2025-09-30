"""Settlement model for match results."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Settlement(Base):
    """Settlement model for match results."""
    
    __tablename__ = "settlements"
    
    settlement_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("events.event_id"), nullable=False)
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.market_id"), nullable=False)
    outcome_won: Mapped[str] = mapped_column(String(20), nullable=False)
    settled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="settlements")
    market: Mapped["Market"] = relationship("Market", back_populates="settlements")
    
    # Unique constraint
    __table_args__ = (
        UniqueConstraint('event_id', 'market_id', name='uq_settlement_event_market'),
    )
    
    def __repr__(self) -> str:
        return f"<Settlement(event={self.event_id}, outcome={self.outcome_won})>"


