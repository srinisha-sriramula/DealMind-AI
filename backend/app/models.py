from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, ForeignKey, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class Prospect(Base):
    __tablename__ = "prospects"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    company: Mapped[str] = mapped_column(String(160))
    role: Mapped[str] = mapped_column(String(120), default="Decision Maker")
    email: Mapped[str] = mapped_column(String(180), default="")
    deal_value: Mapped[float] = mapped_column(Float, default=0)
    stage: Mapped[str] = mapped_column(String(40), default="Discovery")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    interactions: Mapped[list["Interaction"]] = relationship(back_populates="prospect", cascade="all, delete-orphan", order_by="Interaction.created_at")

class Interaction(Base):
    __tablename__ = "interactions"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospects.id"))
    notes: Mapped[str] = mapped_column(Text)
    objection: Mapped[str] = mapped_column(Text, default="")
    next_step: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    prospect: Mapped[Prospect] = relationship(back_populates="interactions")

class DealOutcome(Base):
    __tablename__ = "deal_outcomes"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    prospect_id: Mapped[int] = mapped_column(ForeignKey("prospects.id"))
    outcome: Mapped[str] = mapped_column(String(20))
    strategy_used: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
