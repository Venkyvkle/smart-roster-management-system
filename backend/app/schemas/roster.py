from datetime import date
from typing import Optional
from pydantic import BaseModel


class GenerateRosterRequest(BaseModel):
    year: int
    month: int
    respect_preferences: bool = True
    overwrite_manual: bool = False


class RosterEntryEditRequest(BaseModel):
    roster_date: date
    employee_id: int
    entry_status: str  # 'WORKING', 'WEEKLY_OFF', 'PUBLIC_HOLIDAY', 'LEAVE', 'COMP_OFF', 'UNAVAILABLE'
    brand_id: Optional[int] = None
    process_id: Optional[int] = None
    notes: Optional[str] = None
    revalidate: bool = True


class ReassignCoverageRequest(BaseModel):
    roster_month_id: int
    roster_date: date
    brand_id: int
    process_id: Optional[int] = None
    unavailable_employee_id: int
    replacement_employee_id: int
    mark_original_unavailable: bool = True
    reason: Optional[str] = "Approved replacement via Change Management"


class SimulateUnavailabilityRequest(BaseModel):
    roster_month_id: int
    employee_id: int
    target_date: date
    reason: Optional[str] = "Unexpected unavailability"


class ConflictStatusUpdate(BaseModel):
    status: str  # 'resolved' or 'ignored' or 'open'
