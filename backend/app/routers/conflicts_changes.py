from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import RosterMonth, SchedulingConflict, User
from app.schemas.roster import ConflictStatusUpdate, ReassignCoverageRequest, SimulateUnavailabilityRequest
from app.services.change_manager import approve_replacement_coverage, simulate_employee_unavailability
from app.services.conflict_detector import validate_and_detect_conflicts

router = APIRouter(prefix="/api", tags=["Conflicts & Change Management"])


@router.get("/conflicts")
def list_conflicts(
    roster_month_id: Optional[int] = Query(default=None),
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if not roster_month_id and year and month:
        rm = db.query(RosterMonth).filter_by(year=year, month=month).first()
        roster_month_id = rm.id if rm else -1
    elif not roster_month_id:
        rm = db.query(RosterMonth).order_by(RosterMonth.year.desc(), RosterMonth.month.desc()).first()
        roster_month_id = rm.id if rm else -1

    q = (
        db.query(SchedulingConflict)
        .options(
            joinedload(SchedulingConflict.brand),
            joinedload(SchedulingConflict.process),
            joinedload(SchedulingConflict.employee),
        )
        .filter(SchedulingConflict.roster_month_id == roster_month_id)
    )
    if status_filter:
        q = q.filter(SchedulingConflict.status == status_filter)
    rows = q.order_by(SchedulingConflict.conflict_date, SchedulingConflict.is_hard_constraint.desc()).all()

    return [
        {
            "id": c.id,
            "roster_month_id": c.roster_month_id,
            "conflict_date": str(c.conflict_date),
            "severity": c.severity,
            "conflict_type": c.conflict_type,
            "is_hard_constraint": c.is_hard_constraint,
            "brand_id": c.brand_id,
            "brand_name": c.brand.name if c.brand else None,
            "process_id": c.process_id,
            "process_name": c.process.name if c.process else None,
            "employee_id": c.employee_id,
            "employee_name": c.employee.name if c.employee else None,
            "description": c.description,
            "suggested_resolution": c.suggested_resolution,
            "status": c.status,
        }
        for c in rows
    ]


@router.post("/conflicts/revalidate/{roster_month_id}")
def revalidate_roster(
    roster_month_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    if not db.query(RosterMonth).filter(RosterMonth.id == roster_month_id).first():
        raise HTTPException(status_code=404, detail="Roster month not found")
    conflicts = validate_and_detect_conflicts(db, roster_month_id)
    rm = db.query(RosterMonth).filter(RosterMonth.id == roster_month_id).first()
    return {
        "roster_month_id": roster_month_id,
        "coverage_score": rm.coverage_score,
        "total_hard_conflicts": rm.total_conflicts,
        "total_detected_items": len(conflicts),
    }


@router.put("/conflicts/{conflict_id}")
def update_conflict_status(
    conflict_id: int,
    payload: ConflictStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    c = db.query(SchedulingConflict).filter(SchedulingConflict.id == conflict_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Conflict not found")
    c.status = payload.status
    if payload.status in ("resolved", "ignored"):
        c.resolved_by = current_user.id
        c.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": c.id, "status": c.status}


@router.post("/changes/simulate-unavailability")
def simulate_unavailability(
    payload: SimulateUnavailabilityRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    try:
        return simulate_employee_unavailability(
            db=db,
            roster_month_id=payload.roster_month_id,
            employee_id=payload.employee_id,
            target_date=payload.target_date,
            reason=payload.reason or "Unexpected unavailability",
            apply_unavailability=True,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/changes/approve-replacement")
def approve_replacement(
    payload: ReassignCoverageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    try:
        return approve_replacement_coverage(
            db=db,
            roster_month_id=payload.roster_month_id,
            roster_date=payload.roster_date,
            brand_id=payload.brand_id,
            process_id=payload.process_id,
            unavailable_employee_id=payload.unavailable_employee_id,
            replacement_employee_id=payload.replacement_employee_id,
            mark_original_unavailable=payload.mark_original_unavailable,
            reason=payload.reason or "Approved replacement",
            reviewer_user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
