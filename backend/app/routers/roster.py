from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import (
    Brand,
    CoverageRequirement,
    Employee,
    EmployeeProcessAssignment,
    Pod,
    Process,
    PublicHoliday,
    RosterEntry,
    RosterMonth,
    SchedulingConflict,
    User,
    WorkingRule,
)
from app.schemas.roster import GenerateRosterRequest, RosterEntryEditRequest
from app.services.conflict_detector import (
    get_effective_rule,
    get_required_staff_count,
    is_process_operating_on_date,
    validate_and_detect_conflicts,
)
from app.services.scheduler import generate_monthly_roster

router = APIRouter(prefix="/api/roster", tags=["Roster Management"])


@router.get("/months")
def list_roster_months(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    months = (
        db.query(RosterMonth)
        .order_by(RosterMonth.year.desc(), RosterMonth.month.desc())
        .all()
    )
    return [
        {
            "id": m.id,
            "year": m.year,
            "month": m.month,
            "status": m.status,
            "coverage_score": m.coverage_score,
            "total_conflicts": m.total_conflicts,
            "generated_at": m.generated_at.isoformat() if m.generated_at else None,
            "published_at": m.published_at.isoformat() if m.published_at else None,
        }
        for m in months
    ]


@router.post("/generate")
def generate_roster(
    payload: GenerateRosterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    if not (1 <= payload.month <= 12) or not (2020 <= payload.year <= 2035):
        raise HTTPException(status_code=400, detail="Invalid year or month")
    roster = generate_monthly_roster(
        db=db,
        year=payload.year,
        month=payload.month,
        user_id=current_user.id,
        respect_preferences=payload.respect_preferences,
        overwrite_manual=payload.overwrite_manual,
    )
    return {
        "id": roster.id,
        "year": roster.year,
        "month": roster.month,
        "status": roster.status,
        "coverage_score": roster.coverage_score,
        "total_conflicts": roster.total_conflicts,
    }


@router.get("/{year}/{month}")
def get_roster_view(
    year: int,
    month: int,
    pod_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    process_id: Optional[int] = Query(default=None),
    employee_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    roster = db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    if not roster:
        return {"exists": False, "year": year, "month": month}

    _, num_days = monthrange(year, month)
    all_dates = [date(year, month, d) for d in range(1, num_days + 1)]

    pods_by_id = {p.id: p for p in db.query(Pod).all()}
    brands_by_id = {b.id: b for b in db.query(Brand).filter(Brand.is_active == True).all()}
    procs_by_id = {p.id: p for p in db.query(Process).filter(Process.is_active == True).all()}

    emp_q = db.query(Employee).filter(Employee.employment_status == "active")
    if pod_id:
        emp_q = emp_q.filter(Employee.pod_id == pod_id)
    if employee_id:
        emp_q = emp_q.filter(Employee.id == employee_id)
    employees = emp_q.order_by(Employee.pod_id, Employee.employee_code).all()

    entries = db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster.id).all()

    # Optional brand/process filtering for rows
    emp_ids_matching_brand_proc = None
    if brand_id or process_id:
        emp_ids_matching_brand_proc = set()
        for epa in db.query(EmployeeProcessAssignment).all():
            if brand_id and epa.brand_id != brand_id:
                continue
            if process_id and epa.process_id != process_id:
                continue
            emp_ids_matching_brand_proc.add(epa.employee_id)
        for e in entries:
            if e.entry_status == "WORKING":
                if brand_id and e.brand_id != brand_id:
                    continue
                if process_id and e.process_id != process_id:
                    continue
                emp_ids_matching_brand_proc.add(e.employee_id)

    if emp_ids_matching_brand_proc is not None:
        employees = [e for e in employees if e.id in emp_ids_matching_brand_proc]

    emp_day_entries = defaultdict(list)
    slot_working = defaultdict(set)
    for e in entries:
        emp_day_entries[(e.employee_id, str(e.roster_date))].append(e)
        if e.entry_status == "WORKING" and e.brand_id and e.process_id:
            slot_working[(str(e.roster_date), e.brand_id, e.process_id)].add(e.employee_id)

    rows = []
    for emp in employees:
        pod = pods_by_id.get(emp.pod_id)
        days_cells = {}
        for d in all_dates:
            ds = str(d)
            day_list = emp_day_entries.get((emp.id, ds), [])
            if not day_list:
                days_cells[ds] = {"status": "UNSCHEDULED", "assignments": [], "is_manual": False, "is_backup": False}
            else:
                working_items = [x for x in day_list if x.entry_status == "WORKING"]
                if working_items:
                    assignments = []
                    for wi in working_items:
                        if brand_id and wi.brand_id != brand_id:
                            continue
                        if process_id and wi.process_id != process_id:
                            continue
                        b = brands_by_id.get(wi.brand_id)
                        p = procs_by_id.get(wi.process_id)
                        assignments.append(
                            {
                                "brand_id": wi.brand_id,
                                "brand_code": b.code if b else "",
                                "brand_name": b.name if b else "",
                                "process_id": wi.process_id,
                                "process_code": p.code if p else "",
                                "process_name": p.name if p else "",
                                "is_backup": wi.is_backup_assignment,
                            }
                        )
                    days_cells[ds] = {
                        "status": "WORKING",
                        "assignments": assignments,
                        "is_manual": any(x.is_manual_override for x in working_items),
                        "is_backup": any(x.is_backup_assignment for x in working_items),
                        "notes": working_items[0].notes,
                    }
                else:
                    first = day_list[0]
                    days_cells[ds] = {
                        "status": first.entry_status,
                        "assignments": [],
                        "is_manual": first.is_manual_override,
                        "is_backup": False,
                        "notes": first.notes,
                    }

        rows.append(
            {
                "employee_id": emp.id,
                "employee_code": emp.employee_code,
                "name": emp.name,
                "designation": emp.designation,
                "pod_id": emp.pod_id,
                "pod_name": pod.name if pod else "",
                "pod_code": pod.code if pod else "",
                "preferred_weekly_off": emp.preferred_weekly_off,
                "days": days_cells,
            }
        )

    # Build brand daily coverage matrix for Brand-wise / Process-wise views
    holiday_dates = {
        h.holiday_date
        for h in db.query(PublicHoliday)
        .filter(
            PublicHoliday.is_active == True,
            PublicHoliday.holiday_date >= all_dates[0],
            PublicHoliday.holiday_date <= all_dates[-1],
        )
        .all()
    }
    rules_by_key = {(r.brand_id, r.process_id): r for r in db.query(WorkingRule).all()}
    cov_reqs = db.query(CoverageRequirement).all()
    brand_procs = defaultdict(set)
    for epa in db.query(EmployeeProcessAssignment).all():
        brand_procs[epa.brand_id].add(epa.process_id)

    brand_coverage_matrix = []
    target_brands = [brands_by_id[brand_id]] if brand_id and brand_id in brands_by_id else list(brands_by_id.values())
    if pod_id and not brand_id:
        target_brands = [b for b in target_brands if b.pod_id == pod_id]

    for b in target_brands:
        proc_list = sorted(brand_procs.get(b.id, set()))
        if process_id:
            proc_list = [p for p in proc_list if p == process_id]
        if not proc_list:
            continue
        days_cov = {}
        for d in all_dates:
            ds = str(d)
            req_total = 0
            cov_total = 0
            proc_statuses = []
            for pid in proc_list:
                rule = get_effective_rule(b, pid, rules_by_key)
                operating = is_process_operating_on_date(rule, d, holiday_dates)
                if operating:
                    req = get_required_staff_count(b.id, pid, d, rule, cov_reqs)
                    actual = len(slot_working.get((ds, b.id, pid), set()))
                    req_total += req
                    cov_total += min(req, actual)
                    p_obj = procs_by_id.get(pid)
                    proc_statuses.append(
                        {
                            "process_code": p_obj.code if p_obj else str(pid),
                            "required": req,
                            "actual": actual,
                            "ok": actual >= req,
                        }
                    )
            days_cov[ds] = {
                "operating": req_total > 0,
                "required": req_total,
                "covered": cov_total,
                "ok": cov_total >= req_total,
                "processes": proc_statuses,
            }
        brand_coverage_matrix.append(
            {
                "brand_id": b.id,
                "brand_code": b.code,
                "brand_name": b.name,
                "staffing_tier": b.staffing_tier,
                "operating_calendar": b.operating_calendar_type,
                "days": days_cov,
            }
        )

    conflicts = (
        db.query(SchedulingConflict)
        .filter(SchedulingConflict.roster_month_id == roster.id, SchedulingConflict.status == "open")
        .order_by(SchedulingConflict.conflict_date, SchedulingConflict.severity)
        .all()
    )

    return {
        "exists": True,
        "id": roster.id,
        "year": roster.year,
        "month": roster.month,
        "status": roster.status,
        "coverage_score": roster.coverage_score,
        "total_conflicts": roster.total_conflicts,
        "dates": [
            {
                "date": str(d),
                "day": d.day,
                "weekday": d.strftime("%a"),
                "is_sunday": d.weekday() == 6,
                "is_holiday": d in holiday_dates,
            }
            for d in all_dates
        ],
        "rows": rows,
        "brand_coverage": brand_coverage_matrix,
        "open_conflicts": [
            {
                "id": c.id,
                "date": str(c.conflict_date),
                "severity": c.severity,
                "conflict_type": c.conflict_type,
                "is_hard_constraint": c.is_hard_constraint,
                "brand_id": c.brand_id,
                "process_id": c.process_id,
                "employee_id": c.employee_id,
                "description": c.description,
                "suggested_resolution": c.suggested_resolution,
            }
            for c in conflicts
        ],
    }


@router.put("/{year}/{month}/entry")
def edit_roster_entry(
    year: int,
    month: int,
    payload: RosterEntryEditRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    roster = db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster month not found. Generate roster first.")

    if payload.roster_date.year != year or payload.roster_date.month != month:
        raise HTTPException(status_code=400, detail="Date does not belong to selected roster month")

    valid_statuses = {"WORKING", "WEEKLY_OFF", "PUBLIC_HOLIDAY", "LEAVE", "COMP_OFF", "UNAVAILABLE"}
    if payload.entry_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of {sorted(valid_statuses)}")

    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Replace existing entries for (employee, date)
    db.query(RosterEntry).filter(
        RosterEntry.roster_month_id == roster.id,
        RosterEntry.employee_id == payload.employee_id,
        RosterEntry.roster_date == payload.roster_date,
    ).delete(synchronize_session=False)

    if payload.entry_status == "WORKING":
        if payload.brand_id and payload.process_id:
            db.add(
                RosterEntry(
                    roster_month_id=roster.id,
                    roster_date=payload.roster_date,
                    employee_id=payload.employee_id,
                    brand_id=payload.brand_id,
                    process_id=payload.process_id,
                    entry_status="WORKING",
                    is_manual_override=True,
                    notes=payload.notes or "Manual edit",
                )
            )
        else:
            # Assign to employee's primary assigned brand/process slots
            epas = db.query(EmployeeProcessAssignment).filter(
                EmployeeProcessAssignment.employee_id == payload.employee_id
            ).all()
            if payload.brand_id:
                epas = [e for e in epas if e.brand_id == payload.brand_id]
            if not epas:
                raise HTTPException(
                    status_code=400,
                    detail="Please specify brand_id and process_id when setting WORKING for an unassigned employee.",
                )
            for epa in epas:
                db.add(
                    RosterEntry(
                        roster_month_id=roster.id,
                        roster_date=payload.roster_date,
                        employee_id=payload.employee_id,
                        brand_id=epa.brand_id,
                        process_id=epa.process_id,
                        entry_status="WORKING",
                        is_manual_override=True,
                        notes=payload.notes or "Manual edit",
                    )
                )
    else:
        db.add(
            RosterEntry(
                roster_month_id=roster.id,
                roster_date=payload.roster_date,
                employee_id=payload.employee_id,
                entry_status=payload.entry_status,
                is_manual_override=True,
                notes=payload.notes or f"Manually set to {payload.entry_status}",
            )
        )

    db.flush()
    conflicts = []
    if payload.revalidate:
        conflicts = validate_and_detect_conflicts(db, roster.id, target_dates=[payload.roster_date])
    else:
        db.commit()

    db.refresh(roster)
    return {
        "status": "updated",
        "coverage_score": roster.coverage_score,
        "total_conflicts": roster.total_conflicts,
        "date_conflicts": [
            {
                "id": c.id,
                "conflict_type": c.conflict_type,
                "severity": c.severity,
                "is_hard_constraint": c.is_hard_constraint,
                "description": c.description,
                "suggested_resolution": c.suggested_resolution,
            }
            for c in conflicts
        ],
    }


@router.post("/{year}/{month}/publish")
def publish_roster(
    year: int,
    month: int,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    roster = db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster month not found")

    validate_and_detect_conflicts(db, roster.id)
    db.refresh(roster)

    if roster.total_conflicts > 0 and not force:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot publish roster with {roster.total_conflicts} open hard constraint conflict(s). Resolve them first or pass force=true.",
        )

    roster.status = "published"
    roster.published_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "published", "coverage_score": roster.coverage_score, "total_conflicts": roster.total_conflicts}
