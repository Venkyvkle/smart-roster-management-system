from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database import Base


class EmployeeBrandAssignment(Base):
    __tablename__ = "employee_brand_assignments"
    __table_args__ = (UniqueConstraint("employee_id", "brand_id", name="uq_emp_brand"),)

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    is_primary = Column(Boolean, default=True, nullable=False)
    handles_all_processes = Column(Boolean, default=False, nullable=False)
    assigned_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("Employee", back_populates="brand_assignments")
    brand = relationship("Brand", back_populates="employee_assignments")


class EmployeeProcessAssignment(Base):
    __tablename__ = "employee_process_assignments"
    __table_args__ = (UniqueConstraint("employee_id", "brand_id", "process_id", name="uq_emp_brand_proc"),)

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id = Column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    proficiency_level = Column(String(20), default="primary", nullable=False)
    assigned_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    employee = relationship("Employee", back_populates="process_assignments")
    brand = relationship("Brand", back_populates="process_assignments")
    process = relationship("Process")
