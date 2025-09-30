"""Plan models for arbitrage opportunities."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import String, DateTime, Numeric, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Plan(Base):
    """Arbitrage plan model."""
    
    __tablename__ = "plans"
    
    plan_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(50), ForeignKey("events.event_id"), nullable=False)
    market: Mapped[str] = mapped_column(String(20), nullable=False)
    edge_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    inv_sum: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    stake_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    roi_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    legs: Mapped[List["PlanLeg"]] = relationship("PlanLeg", back_populates="plan", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<Plan(id={self.plan_id}, edge={self.edge_percentage}%)>"


class PlanLeg(Base):
    """Individual leg of an arbitrage plan."""
    
    __tablename__ = "plan_legs"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(String(50), ForeignKey("plans.plan_id"), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    book: Mapped[str] = mapped_column(String(50), nullable=False)
    quoted_price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    net_price: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    stake: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stake_native: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    fx_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    expected_payout: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    
    # Relationships
    plan: Mapped["Plan"] = relationship("Plan", back_populates="legs")
    
    def __repr__(self) -> str:
        return f"<PlanLeg(book={self.book}, stake={self.stake_native} {self.currency})>"
