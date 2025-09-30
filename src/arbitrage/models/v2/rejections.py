"""Rejection model for failed arbitrage opportunities."""

import uuid
from datetime import datetime
from typing import Dict, Optional

from sqlalchemy import String, DateTime, JSON, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Rejection(Base):
    """Rejection model for failed arbitrage opportunities."""
    
    __tablename__ = "rejections"
    
    reject_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("events.event_id"), nullable=False)
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.market_id"), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(50), nullable=False)  # 'stale_quote','missing_outcome','edge_killed_by_rounding', etc.
    detail: Mapped[Dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="rejections")
    market: Mapped["Market"] = relationship("Market", back_populates="rejections")
    
    def __repr__(self) -> str:
        return f"<Rejection(event={self.event_id}, reason={self.reason_code})>"
