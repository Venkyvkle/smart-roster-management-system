from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


class RosterMonth(Base):
    __tablename__ = "roster_months"
    __table_args__ = (UniqueConstraint("year", "month", name="uq_roster_year_month"),)

    id = Column(Integer, primary_key=True, index=True)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    status = Column(String(30), default="draft", nullable=False)  # 'draft', 'validated', 'published', 'needs_attention'
    generated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    published_at = Column(DateTime(timezone=True), nullable=True)
    coverage_score = Column(Float, default=0.0, nullable=False)
    total_conflicts = Column(Integer, default=0, nullable=False)
    notes = Column(Text, nullable=True)

    entries = relationship("RosterEntry", back_populates="roster_month", cascade="all, delete-orphan")
    conflicts = relationship("SchedulingConflict", back_populates="roster_month", cascade="all, delete-orphan")


class RosterEntry(Base):
    __tablename__ = "roster_entries"

    id = Column(Integer, primary_key=True, index=True)
    roster_month_id = Column(Integer, ForeignKey("roster_months.id", ondelete="CASCADE"), nullable=False, index=True)
    roster_date = Column(Date, nullable=False, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=True, index=True)
    process_id = Column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True)
    entry_status = Column(String(30), default="WORKING", nullable=False)
    # 'WORKING' | 'WEEKLY_OFF' | 'PUBLIC_HOLIDAY' | 'LEAVE' | 'COMP_OFF' | 'UNAVAILABLE'
    is_manual_override = Column(Boolean, default=False, nullable=False)
    is_backup_assignment = Column(Boolean, default=False, nullable=False)
    notes = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    roster_month = relationship("RosterMonth", back_populates="entries")
    employee = relationship("Employee")
    brand = relationship("Brand")
    process = relationship("Process")


class SchedulingConflict(Base):
    __tablename__ = "scheduling_conflicts"

    id = Column(Integer, primary_key=True, index=True)
    roster_month_id = Column(Integer, ForeignKey("roster_months.id", ondelete="CASCADE"), nullable=False, index=True)
    conflict_date = Column(Date, nullable=False)
    severity = Column(String(20), default="high", nullable=False)
    conflict_type = Column(String(60), nullable=False)
    is_hard_constraint = Column(Boolean, default=True, nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=True)
    process_id = Column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=True)
    description = Column(Text, nullable=False)
    suggested_resolution = Column(Text, nullable=True)
    status = Column(String(30), default="open", nullable=False)  # 'open', 'resolved', 'ignored'
    resolved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    roster_month = relationship("RosterMonth", back_populates="conflicts")
    brand = relationship("Brand")
    process = relationship("Process")
    employee = relationship("Employee")
