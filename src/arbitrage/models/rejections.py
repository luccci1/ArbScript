"""Rejection model for failed arbitrage opportunities."""

from datetime import datetime
from typing import Optional

from sqlalchemy import String, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Rejection(Base):
    """Rejection model for failed arbitrage opportunities."""
    
    __tablename__ = "rejections"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(50), ForeignKey("events.event_id"), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(50), nullable=False)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self) -> str:
        return f"<Rejection(event={self.event_id}, reason={self.reason_code})>"
