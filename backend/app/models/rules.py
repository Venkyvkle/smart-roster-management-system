from sqlalchemy import Boolean, Column, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


class WorkingRule(Base):
    __tablename__ = "working_rules"
    __table_args__ = (UniqueConstraint("brand_id", "process_id", name="uq_working_rule_brand_proc"),)

    id = Column(Integer, primary_key=True, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id = Column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True)
    rule_type = Column(String(50), nullable=False, default="365_days")
    # '365_days' | 'daily_except_holidays' | 'sundays_and_holidays_off' | 'mon_to_sat' | 'custom'
    operates_sundays = Column(Boolean, default=True, nullable=False)
    operates_public_holidays = Column(Boolean, default=True, nullable=False)
    active_days_mask = Column(String(20), default="1111111", nullable=False)  # Mon..Sun 7 chars
    min_daily_staff = Column(Integer, default=1, nullable=False)
    allow_rotational_off = Column(Boolean, default=True, nullable=False)
    priority = Column(Integer, default=1, nullable=False)
    notes = Column(Text, nullable=True)

    brand = relationship("Brand", back_populates="working_rules")
    process = relationship("Process")


class CoverageRequirement(Base):
    __tablename__ = "coverage_requirements"

    id = Column(Integer, primary_key=True, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id = Column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    day_of_week = Column(Integer, nullable=True)  # 0=Mon..6=Sun, None=all days
    specific_date = Column(Date, nullable=True)
    min_employees = Column(Integer, default=1, nullable=False)
    is_mandatory = Column(Boolean, default=True, nullable=False)
    notes = Column(String(255), nullable=True)

    brand = relationship("Brand", back_populates="coverage_requirements")
    process = relationship("Process")


class EmployeeAvailability(Base):
    __tablename__ = "employee_availability"
    __table_args__ = (UniqueConstraint("employee_id", "date", name="uq_emp_avail_date"),)

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    date = Column(Date, nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)
    availability_type = Column(String(40), default="available", nullable=False)
    reason = Column(String(255), nullable=True)

    employee = relationship("Employee", back_populates="availability_records")


class WeeklyOff(Base):
    __tablename__ = "weekly_offs"
    __table_args__ = (UniqueConstraint("employee_id", "day_of_week", name="uq_emp_weekly_off"),)

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    day_of_week = Column(Integer, nullable=False)  # 0=Monday .. 6=Sunday
    is_mandatory = Column(Boolean, default=False, nullable=False)
    effective_from = Column(Date, nullable=True)
    effective_to = Column(Date, nullable=True)

    employee = relationship("Employee", back_populates="weekly_offs")


class PublicHoliday(Base):
    __tablename__ = "public_holidays"

    id = Column(Integer, primary_key=True, index=True)
    holiday_date = Column(Date, unique=True, nullable=False)
    name = Column(String(150), nullable=False)
    holiday_type = Column(String(50), default="national", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
