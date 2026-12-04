from calendar import monthrange
from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import (
    Brand,
    CompensatoryOff,
    CoverageRequirement,
    Employee,
    EmployeeProcessAssignment,
    LeaveRequest,
    Pod,
    Process,
    PublicHoliday,
    RosterEntry,
    RosterMonth,
    SchedulingConflict,
    WorkingRule,
)
from app.services.conflict_detector import (
    get_effective_rule,
    get_required_staff_count,
    is_process_operating_on_date,
)


def _resolve_target_roster(db: Session, year: Optional[int], month: Optional[int]) -> Optional[RosterMonth]:
    if year and month:
        return db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    return (
        db.query(RosterMonth)
        .order_by(RosterMonth.year.desc(), RosterMonth.month.desc())
        .first()
    )


def get_dashboard_summary(
    db: Session,
    year: Optional[int] = None,
    month: Optional[int] = None,
    target_date: Optional[date] = None,
) -> Dict:
    total_employees = db.query(Employee).filter(Employee.employment_status == "active").count()
    total_brands = db.query(Brand).filter(Brand.is_active == True).count()
    total_pods = db.query(Pod).filter(Pod.is_active == True).count()
    total_processes = db.query(Process).filter(Process.is_active == True).count()

    roster = _resolve_target_roster(db, year, month)
    ref_date = target_date or date.today()

    working_today = 0
    on_leave_today = 0
    weekly_offs_today = 0
    public_holiday_today = 0
    coverage_percentage = 0.0
    scheduling_conflicts_count = 0
    monthly_overview = []

    if roster:
        _, num_days = monthrange(roster.year, roster.month)
        # If ref_date is not inside the selected roster month, pick the 1st of that month or today if in month
        if ref_date.year != roster.year or ref_date.month != roster.month:
            ref_date = date(roster.year, roster.month, min(date.today().day, num_days))

        entries = db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster.id).all()
        day_emp_status: Dict[date, Dict[int, str]] = defaultdict(dict)
        for e in entries:
            prev = day_emp_status[e.roster_date].get(e.employee_id)
            if prev != "WORKING":
                day_emp_status[e.roster_date][e.employee_id] = e.entry_status

        today_map = day_emp_status.get(ref_date, {})
        working_today = sum(1 for s in today_map.values() if s == "WORKING")
        on_leave_today = sum(1 for s in today_map.values() if s in ("LEAVE", "COMP_OFF", "UNAVAILABLE"))
        weekly_offs_today = sum(1 for s in today_map.values() if s == "WEEKLY_OFF")
        public_holiday_today = sum(1 for s in today_map.values() if s == "PUBLIC_HOLIDAY")

        coverage_percentage = roster.coverage_score
        scheduling_conflicts_count = (
            db.query(SchedulingConflict)
            .filter(
                SchedulingConflict.roster_month_id == roster.id,
                SchedulingConflict.status == "open",
                SchedulingConflict.is_hard_constraint == True,
            )
            .count()
        )

        # Build daily overview across the month
        for d_num in range(1, num_days + 1):
            d = date(roster.year, roster.month, d_num)
            d_map = day_emp_status.get(d, {})
            monthly_overview.append(
                {
                    "date": str(d),
                    "day": d_num,
                    "working": sum(1 for s in d_map.values() if s == "WORKING"),
                    "weekly_off": sum(1 for s in d_map.values() if s == "WEEKLY_OFF"),
                    "leave": sum(1 for s in d_map.values() if s in ("LEAVE", "COMP_OFF", "UNAVAILABLE")),
                    "holiday": sum(1 for s in d_map.values() if s == "PUBLIC_HOLIDAY"),
                }
            )

    upcoming_holidays = (
        db.query(PublicHoliday)
        .filter(PublicHoliday.is_active == True, PublicHoliday.holiday_date >= ref_date)
        .order_by(PublicHoliday.holiday_date)
        .limit(6)
        .all()
    )
    if not upcoming_holidays:
        upcoming_holidays = (
            db.query(PublicHoliday)
            .filter(PublicHoliday.is_active == True)
            .order_by(PublicHoliday.holiday_date)
            .limit(6)
            .all()
        )

    pending_leaves = db.query(LeaveRequest).filter(LeaveRequest.status == "pending").count()

    return {
        "total_employees": total_employees,
        "total_brands": total_brands,
        "total_pods": total_pods,
        "total_processes": total_processes,
        "reference_date": str(ref_date),
        "employees_working_today": working_today,
        "employees_on_leave": on_leave_today,
        "weekly_offs_today": weekly_offs_today,
        "public_holidays_today": public_holiday_today,
        "coverage_percentage": coverage_percentage,
        "scheduling_conflicts": scheduling_conflicts_count,
        "pending_leave_requests": pending_leaves,
        "active_roster": {
            "id": roster.id,
            "year": roster.year,
            "month": roster.month,
            "status": roster.status,
            "coverage_score": roster.coverage_score,
            "total_conflicts": roster.total_conflicts,
        }
        if roster
        else None,
        "upcoming_holidays": [
            {
                "id": h.id,
                "date": str(h.holiday_date),
                "name": h.name,
                "type": h.holiday_type,
            }
            for h in upcoming_holidays
        ],
        "monthly_overview": monthly_overview,
    }


def get_full_analytics(db: Session, year: Optional[int] = None, month: Optional[int] = None) -> Dict:
    roster = _resolve_target_roster(db, year, month)
    if not roster:
        return {
            "roster": None,
            "attendance_summary": [],
            "workload_distribution": [],
            "brand_coverage": [],
            "process_coverage": [],
            "weekly_off_distribution": [],
            "leave_report": [],
            "conflict_report": [],
        }

    _, num_days = monthrange(roster.year, roster.month)
    all_dates = [date(roster.year, roster.month, d) for d in range(1, num_days + 1)]
    employees = db.query(Employee).filter(Employee.employment_status == "active").all()
    emp_by_id = {e.id: e for e in employees}
    brands = db.query(Brand).filter(Brand.is_active == True).all()
    processes = db.query(Process).filter(Process.is_active == True).all()
    proc_by_id = {p.id: p for p in processes}

    entries = db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster.id).all()

    # Deduplicate employee status per day
    emp_day_status: Dict[int, Dict[date, str]] = defaultdict(dict)
    emp_brands_worked: Dict[int, set] = defaultdict(set)
    slot_worked: Dict[tuple, set] = defaultdict(set)

    for e in entries:
        prev = emp_day_status[e.employee_id].get(e.roster_date)
        if prev != "WORKING":
            emp_day_status[e.employee_id][e.roster_date] = e.entry_status
        if e.entry_status == "WORKING":
            if e.brand_id:
                emp_brands_worked[e.employee_id].add(e.brand_id)
            if e.brand_id and e.process_id:
                slot_worked[(e.roster_date, e.brand_id, e.process_id)].add(e.employee_id)

    attendance_summary = []
    workload_distribution = []
    weekly_off_day_counts = defaultdict(int)

    for emp in employees:
        days_map = emp_day_status.get(emp.id, {})
        working_days = sum(1 for s in days_map.values() if s == "WORKING")
        weekly_offs = sum(1 for s in days_map.values() if s == "WEEKLY_OFF")
        leaves = sum(1 for s in days_map.values() if s == "LEAVE")
        comp_offs = sum(1 for s in days_map.values() if s == "COMP_OFF")
        holidays = sum(1 for s in days_map.values() if s == "PUBLIC_HOLIDAY")
        unavail = sum(1 for s in days_map.values() if s == "UNAVAILABLE")

        for d, st in days_map.items():
            if st == "WEEKLY_OFF":
                weekly_off_day_counts[d.strftime("%A")] += 1

        attendance_summary.append(
            {
                "employee_id": emp.id,
                "employee_code": emp.employee_code,
                "name": emp.name,
                "designation": emp.designation,
                "working_days": working_days,
                "weekly_offs": weekly_offs,
                "leaves": leaves,
                "comp_offs": comp_offs,
                "holidays": holidays,
                "unavailable": unavail,
            }
        )
        workload_distribution.append(
            {
                "employee_id": emp.id,
                "name": emp.name,
                "employee_code": emp.employee_code,
                "working_days": working_days,
                "brands_covered": len(emp_brands_worked.get(emp.id, set())),
                "utilization_pct": round((working_days / num_days) * 100, 1),
            }
        )

    # Brand & Process coverage reports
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
    brand_procs: Dict[int, set] = defaultdict(set)
    for epa in db.query(EmployeeProcessAssignment).all():
        brand_procs[epa.brand_id].add(epa.process_id)
    for r in db.query(WorkingRule).all():
        if r.process_id:
            brand_procs[r.brand_id].add(r.process_id)

    brand_coverage = []
    proc_totals: Dict[int, Dict[str, int]] = defaultdict(lambda: {"required": 0, "covered": 0})

    for brand in brands:
        req_slots = 0
        cov_slots = 0
        gap_days = 0
        for d in all_dates:
            day_gap = False
            for pid in brand_procs.get(brand.id, set()):
                rule = get_effective_rule(brand, pid, rules_by_key)
                if is_process_operating_on_date(rule, d, holiday_dates):
                    req = get_required_staff_count(brand.id, pid, d, rule, cov_reqs)
                    if req > 0:
                        actual = len(slot_worked.get((d, brand.id, pid), set()))
                        req_slots += req
                        cov_slots += min(req, actual)
                        proc_totals[pid]["required"] += req
                        proc_totals[pid]["covered"] += min(req, actual)
                        if actual < req:
                            day_gap = True
            if day_gap:
                gap_days += 1

        pct = round((cov_slots / req_slots) * 100, 1) if req_slots else 100.0
        brand_coverage.append(
            {
                "brand_id": brand.id,
                "brand_name": brand.name,
                "brand_code": brand.code,
                "staffing_tier": brand.staffing_tier,
                "operating_calendar": brand.operating_calendar_type,
                "required_slots": req_slots,
                "covered_slots": cov_slots,
                "coverage_pct": pct,
                "gap_days": gap_days,
            }
        )

    process_coverage = []
    for pid, counts in proc_totals.items():
        p_obj = proc_by_id.get(pid)
        req = counts["required"]
        cov = counts["covered"]
        process_coverage.append(
            {
                "process_id": pid,
                "process_name": p_obj.name if p_obj else f"Process {pid}",
                "process_code": p_obj.code if p_obj else "",
                "required_slots": req,
                "covered_slots": cov,
                "coverage_pct": round((cov / req) * 100, 1) if req else 100.0,
            }
        )

    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    weekly_off_distribution = [
        {"day": day_name, "count": weekly_off_day_counts.get(day_name, 0)}
        for day_name in day_order
    ]

    leave_rows = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.start_date <= all_dates[-1],
            LeaveRequest.end_date >= all_dates[0],
        )
        .all()
    )
    leave_report = [
        {
            "id": lv.id,
            "employee_name": emp_by_id[lv.employee_id].name if lv.employee_id in emp_by_id else f"Emp {lv.employee_id}",
            "leave_type": lv.leave_type,
            "start_date": str(lv.start_date),
            "end_date": str(lv.end_date),
            "days": (lv.end_date - lv.start_date).days + 1,
            "status": lv.status,
            "reason": lv.reason,
        }
        for lv in leave_rows
    ]

    conflict_rows = (
        db.query(SchedulingConflict)
        .filter(SchedulingConflict.roster_month_id == roster.id)
        .all()
    )
    conflict_by_type: Dict[str, Dict] = defaultdict(lambda: {"open": 0, "resolved": 0, "total": 0})
    for c in conflict_rows:
        conflict_by_type[c.conflict_type]["total"] += 1
        if c.status == "open":
            conflict_by_type[c.conflict_type]["open"] += 1
        else:
            conflict_by_type[c.conflict_type]["resolved"] += 1

    conflict_report = [
        {"conflict_type": ctype, **vals} for ctype, vals in conflict_by_type.items()
    ]

    return {
        "roster": {
            "id": roster.id,
            "year": roster.year,
            "month": roster.month,
            "status": roster.status,
            "coverage_score": roster.coverage_score,
            "total_conflicts": roster.total_conflicts,
        },
        "attendance_summary": attendance_summary,
        "workload_distribution": sorted(workload_distribution, key=lambda x: x["working_days"], reverse=True),
        "brand_coverage": brand_coverage,
        "process_coverage": process_coverage,
        "weekly_off_distribution": weekly_off_distribution,
        "leave_report": leave_report,
        "conflict_report": conflict_report,
    }
