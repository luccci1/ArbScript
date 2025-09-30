"""Foreign exchange rates model."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import String, DateTime, Numeric, PrimaryKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class FxRate(Base):
    """Foreign exchange rates model."""
    
    __tablename__ = "fx_rates"
    
    ccy: Mapped[str] = mapped_column(String(3), nullable=False)  # Currency code
    rate_to_gbp: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    asof: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    # Composite primary key
    __table_args__ = (
        PrimaryKeyConstraint('ccy', 'asof'),
    )
    
    def __repr__(self) -> str:
        return f"<FxRate({self.ccy}->GBP: {self.rate_to_gbp})>"


