from datetime import datetime, timezone
from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    leave_type = Column(String(40), default="planned", nullable=False)
    reason = Column(Text, nullable=True)
    status = Column(String(30), default="pending", nullable=False)  # 'pending', 'approved', 'rejected', 'cancelled'
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("Employee", back_populates="leave_requests")
    reviewer = relationship("User")


class CompensatoryOff(Base):
    __tablename__ = "compensatory_offs"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    earned_date = Column(Date, nullable=False)
    comp_off_date = Column(Date, nullable=True)
    status = Column(String(30), default="available", nullable=False)  # 'available', 'scheduled', 'used', 'expired'
    reason = Column(String(255), nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("Employee", back_populates="compensatory_offs")
    approver = relationship("User")
