from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Pods & Processes ---
class PodBase(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    responsibilities: Optional[str] = None
    is_active: bool = True


class PodCreate(PodBase):
    lead_employee_id: Optional[int] = None


class PodUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    responsibilities: Optional[str] = None
    is_active: Optional[bool] = None
    lead_employee_id: Optional[int] = None


class ProcessBase(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    is_active: bool = True


class ProcessCreate(ProcessBase):
    pass


class ProcessUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


# --- Employees ---
class EmployeeAssignmentInput(BaseModel):
    brand_id: int
    process_ids: List[int] = Field(default_factory=list)
    is_primary: bool = True
    handles_all_processes: bool = False


class EmployeeCreate(BaseModel):
    employee_code: str
    name: str
    email: EmailStr
    phone: Optional[str] = None
    designation: str
    pod_id: Optional[int] = None
    is_pod_lead: bool = False
    preferred_weekly_off: Optional[str] = "Sunday"
    secondary_weekly_off: Optional[str] = None
    weekly_off_pattern: str = "1_day_fixed"
    employment_status: str = "active"
    max_brands_capacity: int = 3
    notes: Optional[str] = None
    assignments: List[EmployeeAssignmentInput] = Field(default_factory=list)
    mandatory_weekly_off_days: List[int] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    designation: Optional[str] = None
    pod_id: Optional[int] = None
    is_pod_lead: Optional[bool] = None
    preferred_weekly_off: Optional[str] = None
    secondary_weekly_off: Optional[str] = None
    weekly_off_pattern: Optional[str] = None
    employment_status: Optional[str] = None
    max_brands_capacity: Optional[int] = None
    notes: Optional[str] = None
    assignments: Optional[List[EmployeeAssignmentInput]] = None
    mandatory_weekly_off_days: Optional[List[int]] = None


class AvailabilityCreate(BaseModel):
    date: date
    is_available: bool = True
    availability_type: str = "available"
    reason: Optional[str] = None


# --- Brands & Working Rules ---
class BrandProcessRuleInput(BaseModel):
    process_id: int
    rule_type: str = "365_days"
    operates_sundays: bool = True
    operates_public_holidays: bool = True
    active_days_mask: str = "1111111"
    min_daily_staff: int = 1
    allow_rotational_off: bool = True
    employee_ids: List[int] = Field(default_factory=list)


class BrandCreate(BaseModel):
    name: str
    code: str
    category: Optional[str] = None
    pod_id: Optional[int] = None
    operating_calendar_type: str = "365_days"
    staffing_tier: str = "single_dedicated"
    is_active: bool = True
    notes: Optional[str] = None
    process_rules: List[BrandProcessRuleInput] = Field(default_factory=list)


class BrandUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    category: Optional[str] = None
    pod_id: Optional[int] = None
    operating_calendar_type: Optional[str] = None
    staffing_tier: Optional[str] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class BrandAssignmentUpdate(BaseModel):
    employee_id: int
    process_ids: List[int]
    is_primary: bool = True
    handles_all_processes: bool = False


class WorkingRuleCreate(BaseModel):
    brand_id: int
    process_id: Optional[int] = None
    rule_type: str = "365_days"
    operates_sundays: bool = True
    operates_public_holidays: bool = True
    active_days_mask: str = "1111111"
    min_daily_staff: int = 1
    allow_rotational_off: bool = True
    notes: Optional[str] = None


class CoverageRequirementCreate(BaseModel):
    brand_id: int
    process_id: int
    day_of_week: Optional[int] = None
    specific_date: Optional[date] = None
    min_employees: int = 1
    is_mandatory: bool = True
    notes: Optional[str] = None


# --- Leaves, Comp-Offs, Holidays ---
class LeaveRequestCreate(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = "planned"
    reason: Optional[str] = None


class LeaveActionRequest(BaseModel):
    status: str  # 'approved' or 'rejected'


class CompOffCreate(BaseModel):
    employee_id: int
    earned_date: date
    comp_off_date: Optional[date] = None
    status: str = "scheduled"
    reason: Optional[str] = None


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str
    holiday_type: str = "national"
    is_active: bool = True
