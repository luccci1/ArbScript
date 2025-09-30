"""Plan models for arbitrage opportunities."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import String, DateTime, Numeric, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Plan(Base):
    """Arbitrage plan model."""
    
    __tablename__ = "plans"
    
    plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("events.event_id"), nullable=False)
    market_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("markets.market_id"), nullable=False)
    inv_sum_before: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    edge_before_pct: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    inv_sum_after: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    edge_after_pct: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    stake_total_gbp: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payout_uniform_gbp: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    roi_pct: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="advised")  # 'advised'|'expired'|'settled'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    event: Mapped["Event"] = relationship("Event", back_populates="plans")
    market: Mapped["Market"] = relationship("Market", back_populates="plans")
    legs: Mapped[List["PlanLeg"]] = relationship("PlanLeg", back_populates="plan", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Plan(id={self.plan_id}, edge={self.edge_after_pct}%)>"


class PlanLeg(Base):
    """Individual leg of an arbitrage plan."""
    
    __tablename__ = "plan_legs"
    
    plan_leg_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plans.plan_id"), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    book: Mapped[str] = mapped_column(String(50), nullable=False)
    quoted_price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    net_price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    stake_native: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stake_gbp: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    fx_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # Relationships
    plan: Mapped["Plan"] = relationship("Plan", back_populates="legs")
    
    def __repr__(self) -> str:
        return f"<PlanLeg(book={self.book}, stake={self.stake_native} {self.currency})>"
