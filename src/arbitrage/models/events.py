"""Event model for sports events."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import String, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Event(Base):
    """Sports event model."""
    
    __tablename__ = "events"
    
    event_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    sport: Mapped[str] = mapped_column(String(50), nullable=False)
    league: Mapped[str] = mapped_column(String(100), nullable=False)
    start_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    home: Mapped[str] = mapped_column(String(100), nullable=False)
    away: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="upcoming")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    quotes: Mapped[List["Quote"]] = relationship("Quote", back_populates="event")
    
    def __repr__(self) -> str:
        return f"<Event(id={self.event_id}, {self.home} vs {self.away})>"
