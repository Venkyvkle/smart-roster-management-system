from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import CompensatoryOff, Employee, LeaveRequest, PublicHoliday, RosterMonth, User
from app.schemas.common import CompOffCreate, HolidayCreate, LeaveActionRequest, LeaveRequestCreate
from app.services.conflict_detector import validate_and_detect_conflicts

router = APIRouter(prefix="/api", tags=["Leaves, Comp-Offs & Public Holidays"])


@router.get("/leaves")
def list_leaves(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = (
        db.query(LeaveRequest)
        .options(joinedload(LeaveRequest.employee))
        .order_by(LeaveRequest.start_date.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "employee_id": l.employee_id,
            "employee_name": l.employee.name if l.employee else "",
            "employee_code": l.employee.employee_code if l.employee else "",
            "pod_id": l.employee.pod_id if l.employee else None,
            "start_date": str(l.start_date),
            "end_date": str(l.end_date),
            "leave_type": l.leave_type,
            "reason": l.reason,
            "status": l.status,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in rows
    ]


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
def apply_leave(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date cannot be before start date")
    if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
        raise HTTPException(status_code=404, detail="Employee not found")
    leave = LeaveRequest(**payload.model_dump(), status="pending")
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return {"id": leave.id, "status": leave.status}


@router.put("/leaves/{leave_id}/action")
def review_leave(
    leave_id: int,
    payload: LeaveActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    leave = db.query(LeaveRequest).filter(LeaveRequest.id == leave_id).first()
    if not leave:
        raise HTTPException(status_code=404, detail="Leave request not found")
    if payload.status not in ("approved", "rejected", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid leave action status")

    leave.status = payload.status
    leave.reviewed_by = current_user.id
    leave.reviewed_at = datetime.now(timezone.utc)
    db.commit()

    # Immediately revalidate any generated roster covering these dates
    affected_rosters = (
        db.query(RosterMonth)
        .filter(
            (RosterMonth.year == leave.start_date.year) & (RosterMonth.month == leave.start_date.month)
            | (RosterMonth.year == leave.end_date.year) & (RosterMonth.month == leave.end_date.month)
        )
        .all()
    )
    for r in affected_rosters:
        validate_and_detect_conflicts(db, r.id)

    return {"id": leave.id, "status": leave.status, "revalidated_rosters": [r.id for r in affected_rosters]}


@router.get("/comp-offs")
def list_comp_offs(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = (
        db.query(CompensatoryOff)
        .options(joinedload(CompensatoryOff.employee))
        .order_by(CompensatoryOff.earned_date.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "employee_id": c.employee_id,
            "employee_name": c.employee.name if c.employee else "",
            "employee_code": c.employee.employee_code if c.employee else "",
            "earned_date": str(c.earned_date),
            "comp_off_date": str(c.comp_off_date) if c.comp_off_date else None,
            "status": c.status,
            "reason": c.reason,
        }
        for c in rows
    ]


@router.post("/comp-offs", status_code=status.HTTP_201_CREATED)
def create_comp_off(
    payload: CompOffCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
        raise HTTPException(status_code=404, detail="Employee not found")
    co = CompensatoryOff(**payload.model_dump(), approved_by=current_user.id)
    db.add(co)
    db.commit()
    db.refresh(co)
    if co.comp_off_date:
        r = db.query(RosterMonth).filter_by(year=co.comp_off_date.year, month=co.comp_off_date.month).first()
        if r:
            validate_and_detect_conflicts(db, r.id)
    return {"id": co.id, "status": co.status}


@router.get("/holidays")
def list_holidays(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rows = db.query(PublicHoliday).order_by(PublicHoliday.holiday_date).all()
    return [
        {
            "id": h.id,
            "holiday_date": str(h.holiday_date),
            "name": h.name,
            "holiday_type": h.holiday_type,
            "is_active": h.is_active,
        }
        for h in rows
    ]


@router.post("/holidays", status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if db.query(PublicHoliday).filter(PublicHoliday.holiday_date == payload.holiday_date).first():
        raise HTTPException(status_code=400, detail="A public holiday already exists on this date")
    h = PublicHoliday(**payload.model_dump())
    db.add(h)
    db.commit()
    db.refresh(h)
    return {"id": h.id, "holiday_date": str(h.holiday_date), "name": h.name}


@router.delete("/holidays/{holiday_id}")
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    h = db.query(PublicHoliday).filter(PublicHoliday.id == holiday_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found")
    db.delete(h)
    db.commit()
    return {"message": "Holiday deleted"}
