from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Pod(Base):
    __tablename__ = "pods"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    code = Column(String(20), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    responsibilities = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employees = relationship("Employee", back_populates="pod")
    brands = relationship("Brand", back_populates="pod")
    pod_lead = relationship("PodLead", back_populates="pod", uselist=False, cascade="all, delete-orphan")


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_code = Column(String(30), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    phone = Column(String(30), nullable=True)
    designation = Column(String(100), nullable=False)
    pod_id = Column(Integer, ForeignKey("pods.id", ondelete="SET NULL"), nullable=True, index=True)
    is_pod_lead = Column(Boolean, default=False, nullable=False)
    preferred_weekly_off = Column(String(20), default="Sunday", nullable=True)
    secondary_weekly_off = Column(String(20), nullable=True)
    weekly_off_pattern = Column(String(50), default="1_day_fixed", nullable=False)
    employment_status = Column(String(30), default="active", nullable=False)
    max_brands_capacity = Column(Integer, default=3, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="employee")
    pod = relationship("Pod", back_populates="employees")
    brand_assignments = relationship("EmployeeBrandAssignment", back_populates="employee", cascade="all, delete-orphan")
    process_assignments = relationship("EmployeeProcessAssignment", back_populates="employee", cascade="all, delete-orphan")
    availability_records = relationship("EmployeeAvailability", back_populates="employee", cascade="all, delete-orphan")
    weekly_offs = relationship("WeeklyOff", back_populates="employee", cascade="all, delete-orphan")
    leave_requests = relationship("LeaveRequest", back_populates="employee", cascade="all, delete-orphan")
    compensatory_offs = relationship("CompensatoryOff", back_populates="employee", cascade="all, delete-orphan")


class PodLead(Base):
    __tablename__ = "pod_leads"

    id = Column(Integer, primary_key=True, index=True)
    pod_id = Column(Integer, ForeignKey("pods.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    assigned_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    pod = relationship("Pod", back_populates="pod_lead")
    employee = relationship("Employee")


class Brand(Base):
    __tablename__ = "brands"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), unique=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    category = Column(String(100), nullable=True)
    pod_id = Column(Integer, ForeignKey("pods.id", ondelete="SET NULL"), nullable=True)
    operating_calendar_type = Column(String(50), default="365_days", nullable=False)
    staffing_tier = Column(String(30), default="single_dedicated", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    pod = relationship("Pod", back_populates="brands")
    employee_assignments = relationship("EmployeeBrandAssignment", back_populates="brand", cascade="all, delete-orphan")
    process_assignments = relationship("EmployeeProcessAssignment", back_populates="brand", cascade="all, delete-orphan")
    working_rules = relationship("WorkingRule", back_populates="brand", cascade="all, delete-orphan")
    coverage_requirements = relationship("CoverageRequirement", back_populates="brand", cascade="all, delete-orphan")


class Process(Base):
    __tablename__ = "processes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
