from calendar import monthrange
from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.models import (
    Brand,
    CoverageRequirement,
    Employee,
    EmployeeAvailability,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    LeaveRequest,
    CompensatoryOff,
    Process,
    PublicHoliday,
    RosterEntry,
    RosterMonth,
    SchedulingConflict,
    WeeklyOff,
    WorkingRule,
)

DAY_NAME_TO_IDX = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def get_effective_rule(
    brand: Brand,
    process_id: Optional[int],
    rules_by_key: Dict[Tuple[int, Optional[int]], WorkingRule],
) -> Dict:
    """Resolve effective operating rule for (brand, process) falling back to brand rule and brand calendar."""
    rule = rules_by_key.get((brand.id, process_id)) or rules_by_key.get((brand.id, None))
    if rule:
        return {
            "rule_type": rule.rule_type,
            "operates_sundays": rule.operates_sundays,
            "operates_public_holidays": rule.operates_public_holidays,
            "active_days_mask": rule.active_days_mask or "1111111",
            "min_daily_staff": max(0, rule.min_daily_staff),
            "allow_rotational_off": rule.allow_rotational_off,
        }

    cal = brand.operating_calendar_type
    if cal == "365_days":
        return {
            "rule_type": "365_days",
            "operates_sundays": True,
            "operates_public_holidays": True,
            "active_days_mask": "1111111",
            "min_daily_staff": 1,
            "allow_rotational_off": True,
        }
    if cal == "daily_except_holidays":
        return {
            "rule_type": "daily_except_holidays",
            "operates_sundays": True,
            "operates_public_holidays": False,
            "active_days_mask": "1111111",
            "min_daily_staff": 1,
            "allow_rotational_off": True,
        }
    # sundays_and_holidays_off
    return {
        "rule_type": "sundays_and_holidays_off",
        "operates_sundays": False,
        "operates_public_holidays": False,
        "active_days_mask": "1111110",
        "min_daily_staff": 1,
        "allow_rotational_off": False,
    }


def is_process_operating_on_date(
    rule: Dict,
    target_date: date,
    holiday_dates: Set[date],
) -> bool:
    weekday = target_date.weekday()
    mask = rule["active_days_mask"]
    if len(mask) == 7 and mask[weekday] != "1":
        return False
    if weekday == 6 and not rule["operates_sundays"]:
        return False
    if target_date in holiday_dates and not rule["operates_public_holidays"]:
        return False
    return True


def get_required_staff_count(
    brand_id: int,
    process_id: int,
    target_date: date,
    rule: Dict,
    cov_reqs: List[CoverageRequirement],
) -> int:
    weekday = target_date.weekday()
    specific = [
        c for c in cov_reqs
        if c.brand_id == brand_id and c.process_id == process_id and c.specific_date == target_date
    ]
    if specific:
        return max(c.min_employees for c in specific)
    dow_reqs = [
        c for c in cov_reqs
        if c.brand_id == brand_id
        and c.process_id == process_id
        and c.specific_date is None
        and c.day_of_week == weekday
    ]
    if dow_reqs:
        return max(c.min_employees for c in dow_reqs)
    generic = [
        c for c in cov_reqs
        if c.brand_id == brand_id
        and c.process_id == process_id
        and c.specific_date is None
        and c.day_of_week is None
    ]
    if generic:
        return max(c.min_employees for c in generic)
    return rule["min_daily_staff"]


def _suggest_backup_names(
    db: Session,
    brand: Brand,
    process_id: int,
    target_date: date,
    unavailable_emp_ids: Set[int],
    working_emp_ids_today: Dict[int, Set[int]],
    all_employees: List[Employee],
    emp_proc_map: Dict[int, Set[int]],
) -> str:
    candidates = []
    for emp in all_employees:
        if emp.employment_status != "active":
            continue
        if emp.id in unavailable_emp_ids:
            continue
        assigned_brands = working_emp_ids_today.get(emp.id, set())
        if len(assigned_brands) >= emp.max_brands_capacity:
            continue
        score = 0
        if emp.pod_id == brand.pod_id:
            score += 50
        if process_id in emp_proc_map.get(emp.id, set()):
            score += 40
        if len(assigned_brands) == 0:
            score += 20
        else:
            score -= len(assigned_brands) * 10
        candidates.append((score, emp))
    candidates.sort(key=lambda x: x[0], reverse=True)
    top = [f"{e.name} ({e.employee_code})" for _, e in candidates[:3]]
    if top:
        return f"Assign backup coverage from available pod/cross-trained staff: {', '.join(top)}."
    return "Reassign cross-pod resource or approve overtime/shift swap for this date."


def validate_and_detect_conflicts(
    db: Session,
    roster_month_id: int,
    target_dates: Optional[List[date]] = None,
) -> List[SchedulingConflict]:
    """
    Recomputes all scheduling conflicts for a RosterMonth (or specific dates within it)
    against hard operational constraints and soft employee preferences.
    """
    roster_month = db.query(RosterMonth).filter(RosterMonth.id == roster_month_id).first()
    if not roster_month:
        return []

    year, month = roster_month.year, roster_month.month
    _, num_days = monthrange(year, month)
    all_dates = [date(year, month, d) for d in range(1, num_days + 1)]
    eval_dates = target_dates if target_dates else all_dates

    # Clear existing open/resolved conflicts for evaluated dates so validation reflects current truth
    del_q = db.query(SchedulingConflict).filter(SchedulingConflict.roster_month_id == roster_month_id)
    if target_dates:
        del_q = del_q.filter(SchedulingConflict.conflict_date.in_(eval_dates))
    del_q.delete(synchronize_session=False)

    employees = db.query(Employee).filter(Employee.employment_status == "active").all()
    emp_by_id = {e.id: e for e in employees}
    brands = db.query(Brand).filter(Brand.is_active == True).all()
    processes = db.query(Process).filter(Process.is_active == True).all()
    proc_by_id = {p.id: p for p in processes}

    holidays = (
        db.query(PublicHoliday)
        .filter(
            PublicHoliday.is_active == True,
            PublicHoliday.holiday_date >= all_dates[0],
            PublicHoliday.holiday_date <= all_dates[-1],
        )
        .all()
    )
    holiday_dates = {h.holiday_date for h in holidays}

    rules = db.query(WorkingRule).all()
    rules_by_key = {(r.brand_id, r.process_id): r for r in rules}
    cov_reqs = db.query(CoverageRequirement).all()

    brand_assignments = db.query(EmployeeBrandAssignment).all()
    proc_assignments = db.query(EmployeeProcessAssignment).all()

    # Map brand -> active processes based on assignments, rules, coverage requirements
    brand_processes: Dict[int, Set[int]] = defaultdict(set)
    brand_all_proc_emps: Dict[int, Set[int]] = defaultdict(set)
    emp_proc_skills: Dict[int, Set[int]] = defaultdict(set)
    for eba in brand_assignments:
        if eba.handles_all_processes:
            brand_all_proc_emps[eba.brand_id].add(eba.employee_id)
    for epa in proc_assignments:
        brand_processes[epa.brand_id].add(epa.process_id)
        emp_proc_skills[epa.employee_id].add(epa.process_id)
    for r in rules:
        if r.process_id:
            brand_processes[r.brand_id].add(r.process_id)
    for c in cov_reqs:
        brand_processes[c.brand_id].add(c.process_id)

    # Approved leaves, comp-offs, availability overrides, mandatory weekly offs
    leaves = (
        db.query(LeaveRequest)
        .filter(
            LeaveRequest.status == "approved",
            LeaveRequest.start_date <= all_dates[-1],
            LeaveRequest.end_date >= all_dates[0],
        )
        .all()
    )
    comp_offs = (
        db.query(CompensatoryOff)
        .filter(
            CompensatoryOff.status.in_(["scheduled", "used"]),
            CompensatoryOff.comp_off_date >= all_dates[0],
            CompensatoryOff.comp_off_date <= all_dates[-1],
        )
        .all()
    )
    avail_rows = (
        db.query(EmployeeAvailability)
        .filter(
            EmployeeAvailability.date >= all_dates[0],
            EmployeeAvailability.date <= all_dates[-1],
            EmployeeAvailability.is_available == False,
        )
        .all()
    )
    mandatory_offs = db.query(WeeklyOff).filter(WeeklyOff.is_mandatory == True).all()
    mandatory_off_map: Dict[int, Set[int]] = defaultdict(set)
    for wo in mandatory_offs:
        mandatory_off_map[wo.employee_id].add(wo.day_of_week)

    entries = (
        db.query(RosterEntry)
        .filter(
            RosterEntry.roster_month_id == roster_month_id,
            RosterEntry.roster_date.in_(eval_dates),
        )
        .all()
    )

    # Index entries by date
    entries_by_date: Dict[date, List[RosterEntry]] = defaultdict(list)
    for entry in entries:
        entries_by_date[entry.roster_date].append(entry)

    new_conflicts: List[SchedulingConflict] = []

    for d in eval_dates:
        day_entries = entries_by_date.get(d, [])
        # Determine who is on leave / comp-off / unavailable on d
        on_leave_emps = {lv.employee_id for lv in leaves if lv.start_date <= d <= lv.end_date}
        on_comp_off_emps = {co.employee_id for co in comp_offs if co.comp_off_date == d}
        unavailable_emps = {av.employee_id for av in avail_rows if av.date == d}

        working_emp_brands: Dict[int, Set[int]] = defaultdict(set)
        working_brand_proc_emps: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
        working_brand_emps: Dict[int, Set[int]] = defaultdict(set)
        emp_statuses_today: Dict[int, Set[str]] = defaultdict(set)

        for entry in day_entries:
            emp_statuses_today[entry.employee_id].add(entry.entry_status)
            if entry.entry_status == "WORKING":
                if entry.brand_id:
                    working_emp_brands[entry.employee_id].add(entry.brand_id)
                    working_brand_emps[entry.brand_id].add(entry.employee_id)
                if entry.brand_id and entry.process_id:
                    working_brand_proc_emps[(entry.brand_id, entry.process_id)].add(entry.employee_id)

        hard_unavail_today = (
            on_leave_emps
            | on_comp_off_emps
            | unavailable_emps
            | {eid for eid, statuses in emp_statuses_today.items() if "WORKING" not in statuses}
        )

        # 1. Check employee-level conflicts (Leave, Availability, Mandatory Weekly Off, Overlapping Responsibility, Preference)
        for emp_id, statuses in emp_statuses_today.items():
            emp = emp_by_id.get(emp_id)
            if not emp:
                continue
            if "WORKING" in statuses:
                if emp_id in on_leave_emps:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="critical",
                            conflict_type="LEAVE_CONFLICT",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=f"{emp.name} ({emp.employee_code}) is scheduled WORKING on {d} despite an approved leave.",
                            suggested_resolution="Change employee status to LEAVE and assign a backup employee for affected brand(s).",
                        )
                    )
                if emp_id in on_comp_off_emps:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="high",
                            conflict_type="LEAVE_CONFLICT",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=f"{emp.name} ({emp.employee_code}) is scheduled WORKING on {d} despite an approved compensatory off.",
                            suggested_resolution="Change status to COMP_OFF or reschedule compensatory off date.",
                        )
                    )
                if emp_id in unavailable_emps:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="critical",
                            conflict_type="AVAILABILITY_CONFLICT",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=f"{emp.name} ({emp.employee_code}) is marked unavailable on {d} but scheduled WORKING.",
                            suggested_resolution="Mark employee UNAVAILABLE and reassign brand coverage to a backup resource.",
                        )
                    )
                if d.weekday() in mandatory_off_map.get(emp_id, set()):
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="high",
                            conflict_type="WEEKLY_OFF_CONFLICT",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=f"{emp.name} ({emp.employee_code}) is scheduled WORKING on mandatory weekly-off day ({d.strftime('%A')}).",
                            suggested_resolution="Restore mandatory weekly off and cover the brand with a backup employee.",
                        )
                    )
                # Overlapping responsibility checks
                brands_worked = working_emp_brands.get(emp_id, set())
                if len(brands_worked) > emp.max_brands_capacity:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="high",
                            conflict_type="OVERLAPPING_RESPONSIBILITY",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=(
                                f"{emp.name} ({emp.employee_code}) is assigned to {len(brands_worked)} brands on {d}, "
                                f"exceeding max capacity ({emp.max_brands_capacity})."
                            ),
                            suggested_resolution="Offload one brand assignment to an under-utilized pod member.",
                        )
                    )
                dedicated_brands_worked = [b_id for b_id in brands_worked if emp_id in brand_all_proc_emps.get(b_id, set())]
                if len(dedicated_brands_worked) > 1:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="medium",
                            conflict_type="OVERLAPPING_RESPONSIBILITY",
                            is_hard_constraint=True,
                            employee_id=emp_id,
                            description=(
                                f"{emp.name} ({emp.employee_code}) is handling full-process dedicated duties for "
                                f"{len(dedicated_brands_worked)} brands simultaneously on {d}."
                            ),
                            suggested_resolution="Split secondary brand coverage with a backup or pod peer.",
                        )
                    )
                # Soft constraint: preferred weekly off overridden
                pref_idx = DAY_NAME_TO_IDX.get((emp.preferred_weekly_off or "").strip().lower())
                if pref_idx is not None and d.weekday() == pref_idx:
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="low",
                            conflict_type="PREFERENCE_VIOLATION",
                            is_hard_constraint=False,
                            employee_id=emp_id,
                            description=(
                                f"{emp.name} ({emp.employee_code}) is working on their preferred weekly-off day "
                                f"({emp.preferred_weekly_off}) on {d} to maintain required brand coverage."
                            ),
                            suggested_resolution="Assign a cross-trained backup employee if you want to grant their preferred weekly off.",
                        )
                    )

        # 2. Check Brand & Process Coverage Gaps
        for brand in brands:
            proc_ids = sorted(brand_processes.get(brand.id, set()))
            if not proc_ids:
                continue

            required_procs_today: List[Tuple[int, int]] = []
            for pid in proc_ids:
                rule = get_effective_rule(brand, pid, rules_by_key)
                if is_process_operating_on_date(rule, d, holiday_dates):
                    min_req = get_required_staff_count(brand.id, pid, d, rule, cov_reqs)
                    if min_req > 0:
                        required_procs_today.append((pid, min_req))

            if not required_procs_today:
                continue

            # Entire brand has zero working employees when at least one process requires coverage
            if len(working_brand_emps.get(brand.id, set())) == 0:
                first_pid = required_procs_today[0][0]
                suggestion = _suggest_backup_names(
                    db, brand, first_pid, d, hard_unavail_today, working_emp_brands, employees, emp_proc_skills
                )
                proc_names = ", ".join(proc_by_id[p].code for p, _ in required_procs_today if p in proc_by_id)
                new_conflicts.append(
                    SchedulingConflict(
                        roster_month_id=roster_month_id,
                        conflict_date=d,
                        severity="critical",
                        conflict_type="BRAND_COVERAGE_GAP",
                        is_hard_constraint=True,
                        brand_id=brand.id,
                        description=(
                            f"Brand '{brand.name}' has 0 employees scheduled on {d} despite requiring coverage "
                            f"for process(es): {proc_names}."
                        ),
                        suggested_resolution=suggestion,
                    )
                )
                continue

            # Check per-process coverage & minimum staffing
            for pid, min_req in required_procs_today:
                assigned_cnt = len(working_brand_proc_emps.get((brand.id, pid), set()))
                proc_obj = proc_by_id.get(pid)
                proc_label = proc_obj.name if proc_obj else f"Process {pid}"
                if assigned_cnt == 0:
                    suggestion = _suggest_backup_names(
                        db, brand, pid, d, hard_unavail_today, working_emp_brands, employees, emp_proc_skills
                    )
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="high",
                            conflict_type="PROCESS_COVERAGE_GAP",
                            is_hard_constraint=True,
                            brand_id=brand.id,
                            process_id=pid,
                            description=f"Brand '{brand.name}' -> {proc_label} has no coverage on {d} (requires {min_req}).",
                            suggested_resolution=suggestion,
                        )
                    )
                elif assigned_cnt < min_req:
                    suggestion = _suggest_backup_names(
                        db, brand, pid, d, hard_unavail_today, working_emp_brands, employees, emp_proc_skills
                    )
                    new_conflicts.append(
                        SchedulingConflict(
                            roster_month_id=roster_month_id,
                            conflict_date=d,
                            severity="medium",
                            conflict_type="INSUFFICIENT_STAFFING",
                            is_hard_constraint=True,
                            brand_id=brand.id,
                            process_id=pid,
                            description=(
                                f"Brand '{brand.name}' -> {proc_label} has {assigned_cnt}/{min_req} required staff on {d}."
                            ),
                            suggested_resolution=suggestion,
                        )
                    )

    for conflict in new_conflicts:
        db.add(conflict)
    db.flush()

    # Recompute coverage score & total hard conflicts on roster_month
    all_month_entries = (
        db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster_month_id).all()
    )
    all_month_conflicts = (
        db.query(SchedulingConflict)
        .filter(SchedulingConflict.roster_month_id == roster_month_id, SchedulingConflict.status == "open")
        .all()
    )
    hard_conflicts = [c for c in all_month_conflicts if c.is_hard_constraint]

    # Compute accurate brand-process-day coverage percentage
    total_required_slots = 0
    covered_slots = 0
    entries_lookup: Dict[Tuple[date, int, int], Set[int]] = defaultdict(set)
    for e in all_month_entries:
        if e.entry_status == "WORKING" and e.brand_id and e.process_id:
            entries_lookup[(e.roster_date, e.brand_id, e.process_id)].add(e.employee_id)

    for d in all_dates:
        for brand in brands:
            for pid in brand_processes.get(brand.id, set()):
                rule = get_effective_rule(brand, pid, rules_by_key)
                if is_process_operating_on_date(rule, d, holiday_dates):
                    req = get_required_staff_count(brand.id, pid, d, rule, cov_reqs)
                    if req > 0:
                        total_required_slots += req
                        actual = len(entries_lookup.get((d, brand.id, pid), set()))
                        covered_slots += min(req, actual)

    coverage_score = round((covered_slots / total_required_slots) * 100.0, 2) if total_required_slots else 100.0
    roster_month.coverage_score = coverage_score
    roster_month.total_conflicts = len(hard_conflicts)
    if len(hard_conflicts) == 0 and roster_month.status == "needs_attention":
        roster_month.status = "validated"
    elif len(hard_conflicts) > 0 and roster_month.status != "published":
        roster_month.status = "needs_attention"

    db.commit()
    return new_conflicts
