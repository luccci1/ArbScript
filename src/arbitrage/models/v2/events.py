"""Event model for sports events."""

import uuid
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import String, DateTime, Text, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Event(Base):
    """Sports event model."""
    
    __tablename__ = "events"
    
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sport: Mapped[str] = mapped_column(String(50), nullable=False)
    league: Mapped[str] = mapped_column(String(100), nullable=False)
    home: Mapped[str] = mapped_column(String(100), nullable=False)
    away: Mapped[str] = mapped_column(String(100), nullable=False)
    start_time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_keys: Mapped[Dict] = mapped_column(JSON, nullable=False, default=dict)  # provider to provider_event_id map
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    markets: Mapped[List["Market"]] = relationship("Market", back_populates="event", cascade="all, delete-orphan")
    quotes: Mapped[List["Quote"]] = relationship("Quote", back_populates="event")
    plans: Mapped[List["Plan"]] = relationship("Plan", back_populates="event")
    rejections: Mapped[List["Rejection"]] = relationship("Rejection", back_populates="event")
    settlements: Mapped[List["Settlement"]] = relationship("Settlement", back_populates="event")
    
    def __repr__(self) -> str:
        return f"<Event(id={self.event_id}, {self.home} vs {self.away})>"
