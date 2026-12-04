from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.models import (
    Brand,
    CompensatoryOff,
    CoverageRequirement,
    Employee,
    EmployeeAvailability,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    LeaveRequest,
    PublicHoliday,
    RosterEntry,
    RosterMonth,
    WeeklyOff,
    WorkingRule,
)
from app.services.conflict_detector import (
    DAY_NAME_TO_IDX,
    get_effective_rule,
    get_required_staff_count,
    is_process_operating_on_date,
    validate_and_detect_conflicts,
)


def _employee_preferred_off_days(emp: Employee) -> Set[int]:
    days: Set[int] = set()
    if emp.preferred_weekly_off:
        idx = DAY_NAME_TO_IDX.get(emp.preferred_weekly_off.strip().lower())
        if idx is not None:
            days.add(idx)
    if emp.weekly_off_pattern == "2_days_weekend" and emp.secondary_weekly_off:
        idx2 = DAY_NAME_TO_IDX.get(emp.secondary_weekly_off.strip().lower())
        if idx2 is not None:
            days.add(idx2)
    return days


def generate_monthly_roster(
    db: Session,
    year: int,
    month: int,
    user_id: Optional[int] = None,
    respect_preferences: bool = True,
    overwrite_manual: bool = False,
) -> RosterMonth:
    """
    Deterministic constraint-based monthly roster generator.
    Respects hard constraints (leaves, comp-offs, availability, mandatory weekly offs,
    brand/process operating calendars, minimum staffing) and optimizes soft preferences
    (preferred weekly offs, fair consecutive-workday rotation, workload balance).
    """
    _, num_days = monthrange(year, month)
    all_dates = [date(year, month, d) for d in range(1, num_days + 1)]

    roster_month = (
        db.query(RosterMonth)
        .filter(RosterMonth.year == year, RosterMonth.month == month)
        .first()
    )
    if not roster_month:
        roster_month = RosterMonth(
            year=year,
            month=month,
            status="draft",
            generated_by=user_id,
            generated_at=datetime.now(timezone.utc),
        )
        db.add(roster_month)
        db.flush()
    else:
        roster_month.generated_by = user_id
        roster_month.generated_at = datetime.now(timezone.utc)
        if roster_month.status == "published":
            roster_month.status = "draft"

    # Preserve manual overrides if requested
    manual_locked_keys: Set[Tuple[date, int]] = set()
    if overwrite_manual:
        db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster_month.id).delete(
            synchronize_session=False
        )
    else:
        existing_manual = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.roster_month_id == roster_month.id,
                RosterEntry.is_manual_override == True,
            )
            .all()
        )
        manual_locked_keys = {(e.roster_date, e.employee_id) for e in existing_manual}
        db.query(RosterEntry).filter(
            RosterEntry.roster_month_id == roster_month.id,
            RosterEntry.is_manual_override == False,
        ).delete(synchronize_session=False)

    db.flush()

    employees = (
        db.query(Employee)
        .filter(Employee.employment_status == "active")
        .order_by(Employee.id)
        .all()
    )
    brands = db.query(Brand).filter(Brand.is_active == True).order_by(Brand.id).all()
    brand_by_id = {b.id: b for b in brands}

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

    # Build maps: (brand_id, process_id) -> list of (employee_id, proficiency)
    slot_candidates: Dict[Tuple[int, int], List[Tuple[int, str]]] = defaultdict(list)
    emp_slots: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
    for epa in proc_assignments:
        if epa.brand_id in brand_by_id:
            slot_candidates[(epa.brand_id, epa.process_id)].append(
                (epa.employee_id, epa.proficiency_level)
            )
            emp_slots[epa.employee_id].append((epa.brand_id, epa.process_id))

    # Load leaves, comp-offs, availability overrides, mandatory weekly offs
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

    # Track monthly fairness counters
    worked_days_count: Dict[int, int] = defaultdict(int)
    consecutive_work_days: Dict[int, int] = defaultdict(int)
    weekly_offs_taken: Dict[int, int] = defaultdict(int)

    proficiency_rank = {"primary": 0, "secondary": 1, "backup": 2}
    emp_by_id = {e.id: e for e in employees}

    for d in all_dates:
        is_holiday = d in holiday_dates
        weekday = d.weekday()

        # Step 1: Hard unavailability for each employee
        hard_status: Dict[int, str] = {}
        for emp in employees:
            if (d, emp.id) in manual_locked_keys:
                continue
            on_leave = any(
                lv.employee_id == emp.id and lv.start_date <= d <= lv.end_date for lv in leaves
            )
            if on_leave:
                hard_status[emp.id] = "LEAVE"
                continue
            on_comp = any(
                co.employee_id == emp.id and co.comp_off_date == d for co in comp_offs
            )
            if on_comp:
                hard_status[emp.id] = "COMP_OFF"
                continue
            is_unavail = any(
                av.employee_id == emp.id and av.date == d for av in avail_rows
            )
            if is_unavail:
                hard_status[emp.id] = "UNAVAILABLE"
                continue
            if weekday in mandatory_off_map.get(emp.id, set()):
                hard_status[emp.id] = "WEEKLY_OFF"
                continue

        # Step 2: Determine operating slots on date d and required staff
        operating_slots: Dict[Tuple[int, int], int] = {}
        for (b_id, p_id) in slot_candidates.keys():
            brand = brand_by_id[b_id]
            rule = get_effective_rule(brand, p_id, rules_by_key)
            if is_process_operating_on_date(rule, d, holiday_dates):
                req = get_required_staff_count(b_id, p_id, d, rule, cov_reqs)
                if req > 0:
                    operating_slots[(b_id, p_id)] = req

        # Step 3: Employees with zero operating slots assigned today naturally get HOLIDAY or WEEKLY_OFF
        non_working_natural: Dict[int, str] = {}
        for emp in employees:
            if (d, emp.id) in manual_locked_keys or emp.id in hard_status:
                continue
            assigned_op_slots = [s for s in emp_slots.get(emp.id, []) if s in operating_slots]
            if not assigned_op_slots:
                non_working_natural[emp.id] = "PUBLIC_HOLIDAY" if is_holiday else "WEEKLY_OFF"

        # Step 4: Choose which employees work vs take soft weekly off on date d
        # First, decide candidate pool per operating slot
        chosen_for_slot: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
        employees_needed_today: Set[int] = set()
        # Sort slots so stricter/single-employee slots lock in first, shared slots optimize around them
        sorted_slots = sorted(
            operating_slots.items(),
            key=lambda item: len(slot_candidates[item[0]]),
        )

        # Track whether an employee has been tentatively granted a soft weekly off today
        soft_off_employees: Set[int] = set()

        for (b_id, p_id), min_req in sorted_slots:
            candidates = slot_candidates[(b_id, p_id)]
            eligible: List[Tuple[int, str]] = []
            for emp_id, prof in candidates:
                if (d, emp_id) in manual_locked_keys:
                    continue
                if emp_id in hard_status or emp_id in non_working_natural:
                    continue
                eligible.append((emp_id, prof))

            if not eligible:
                continue

            # If we have surplus eligible staff beyond min_req, try granting soft weekly offs
            # to those whose preferred off is today or who reached 6 consecutive workdays
            def _candidate_priority(item: Tuple[int, str]):
                emp_id, prof = item
                emp = emp_by_id[emp_id]
                pref_days = _employee_preferred_off_days(emp) if respect_preferences else set()
                wants_off_today = 1 if (weekday in pref_days or consecutive_work_days[emp_id] >= 6) else 0
                already_working_today = 0 if emp_id in employees_needed_today else 1
                # Lower tuple wins -> prefer employees NOT wanting off today, already working their other brand/process, primary proficiency, fewer days worked
                return (
                    wants_off_today,
                    already_working_today,
                    proficiency_rank.get(prof, 3),
                    worked_days_count[emp_id],
                    emp_id,
                )

            eligible_sorted = sorted(eligible, key=_candidate_priority)

            # How many to assign? At least min_req, and also all primary employees who do NOT want/need an off today
            selected: List[int] = []
            for emp_id, prof in eligible_sorted:
                emp = emp_by_id[emp_id]
                pref_days = _employee_preferred_off_days(emp) if respect_preferences else set()
                wants_off = (weekday in pref_days) or (consecutive_work_days[emp_id] >= 6)

                if len(selected) < min_req:
                    # Mandatory coverage: takes priority over preferred off if needed
                    selected.append(emp_id)
                elif not wants_off and prof == "primary" and emp_id not in soft_off_employees:
                    # Regular working day for another primary teammate (not requesting off)
                    selected.append(emp_id)
                else:
                    # Surplus employee gets their preferred/rotational weekly off
                    if emp_id not in employees_needed_today:
                        soft_off_employees.add(emp_id)

            for emp_id in selected:
                chosen_for_slot[(b_id, p_id)].add(emp_id)
                employees_needed_today.add(emp_id)
                soft_off_employees.discard(emp_id)

        # Ensure any employee who is working on at least one of their brand's processes also covers
        # their other operating processes on the same brand if they are primary on them and not off
        for emp in employees:
            if emp.id in employees_needed_today:
                for (b_id, p_id) in emp_slots.get(emp.id, []):
                    if (b_id, p_id) in operating_slots:
                        # Check if employee is primary for this process
                        is_prim = any(
                            eid == emp.id and prof == "primary"
                            for eid, prof in slot_candidates[(b_id, p_id)]
                        )
                        if is_prim:
                            chosen_for_slot[(b_id, p_id)].add(emp.id)

        # Step 5: Persist RosterEntry rows for date d
        emp_worked_slots: Dict[int, List[Tuple[int, int]]] = defaultdict(list)
        for slot, emp_ids in chosen_for_slot.items():
            for emp_id in emp_ids:
                emp_worked_slots[emp_id].append(slot)

        for emp in employees:
            if (d, emp.id) in manual_locked_keys:
                continue

            if emp.id in hard_status:
                status_val = hard_status[emp.id]
                db.add(
                    RosterEntry(
                        roster_month_id=roster_month.id,
                        roster_date=d,
                        employee_id=emp.id,
                        entry_status=status_val,
                    )
                )
                consecutive_work_days[emp.id] = 0
                if status_val == "WEEKLY_OFF":
                    weekly_offs_taken[emp.id] += 1
            elif emp.id in non_working_natural:
                status_val = non_working_natural[emp.id]
                db.add(
                    RosterEntry(
                        roster_month_id=roster_month.id,
                        roster_date=d,
                        employee_id=emp.id,
                        entry_status=status_val,
                    )
                )
                consecutive_work_days[emp.id] = 0
                if status_val == "WEEKLY_OFF":
                    weekly_offs_taken[emp.id] += 1
            elif emp.id in emp_worked_slots:
                worked_days_count[emp.id] += 1
                consecutive_work_days[emp.id] += 1
                for b_id, p_id in sorted(emp_worked_slots[emp.id]):
                    is_backup = any(
                        eid == emp.id and prof in ("secondary", "backup")
                        for eid, prof in slot_candidates[(b_id, p_id)]
                    )
                    db.add(
                        RosterEntry(
                            roster_month_id=roster_month.id,
                            roster_date=d,
                            employee_id=emp.id,
                            brand_id=b_id,
                            process_id=p_id,
                            entry_status="WORKING",
                            is_backup_assignment=is_backup,
                        )
                    )
            else:
                # Employee is neither hard-unavailable nor needed for any slot today -> WEEKLY_OFF
                db.add(
                    RosterEntry(
                        roster_month_id=roster_month.id,
                        roster_date=d,
                        employee_id=emp.id,
                        entry_status="WEEKLY_OFF",
                    )
                )
                consecutive_work_days[emp.id] = 0
                weekly_offs_taken[emp.id] += 1

    db.flush()
    validate_and_detect_conflicts(db, roster_month.id)
    db.refresh(roster_month)
    return roster_month
