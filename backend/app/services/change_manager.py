from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy.orm import Session

from app.models import (
    Brand,
    CoverageRequirement,
    Employee,
    EmployeeAvailability,
    EmployeeProcessAssignment,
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
    validate_and_detect_conflicts,
)


def simulate_employee_unavailability(
    db: Session,
    roster_month_id: int,
    employee_id: int,
    target_date: date,
    reason: str = "Unexpected unavailability",
    apply_unavailability: bool = True,
) -> Dict:
    """
    Marks (or simulates) an employee becoming unavailable on `target_date`.
    Evaluates:
      - Affected brands & processes on that day
      - Whether remaining assigned employees can absorb coverage (multi-employee brand)
        or if a critical coverage gap arises (single-resource brand)
      - Ranked list of backup employee candidates with suitability scores
    """
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise ValueError("Employee not found")

    roster_month = db.query(RosterMonth).filter(RosterMonth.id == roster_month_id).first()
    if not roster_month:
        raise ValueError("Roster month not found")

    # Save or update availability & roster entry if applying
    if apply_unavailability:
        avail = (
            db.query(EmployeeAvailability)
            .filter(EmployeeAvailability.employee_id == employee_id, EmployeeAvailability.date == target_date)
            .first()
        )
        if not avail:
            avail = EmployeeAvailability(
                employee_id=employee_id,
                date=target_date,
                is_available=False,
                availability_type="unavailable",
                reason=reason,
            )
            db.add(avail)
        else:
            avail.is_available = False
            avail.availability_type = "unavailable"
            avail.reason = reason

        # Remove employee's working rows for target_date and replace with UNAVAILABLE
        db.query(RosterEntry).filter(
            RosterEntry.roster_month_id == roster_month_id,
            RosterEntry.employee_id == employee_id,
            RosterEntry.roster_date == target_date,
        ).delete(synchronize_session=False)

        db.add(
            RosterEntry(
                roster_month_id=roster_month_id,
                roster_date=target_date,
                employee_id=employee_id,
                entry_status="UNAVAILABLE",
                is_manual_override=True,
                notes=reason,
            )
        )
        db.flush()
        validate_and_detect_conflicts(db, roster_month_id, target_dates=[target_date])

    # Inspect all brands/processes the employee covers (from assignments)
    proc_assignments = (
        db.query(EmployeeProcessAssignment)
        .filter(EmployeeProcessAssignment.employee_id == employee_id)
        .all()
    )
    affected_brand_ids = sorted({pa.brand_id for pa in proc_assignments})

    brands_by_id = {b.id: b for b in db.query(Brand).filter(Brand.id.in_(affected_brand_ids)).all()} if affected_brand_ids else {}
    procs_by_id = {p.id: p for p in db.query(Process).all()}
    holidays = {
        h.holiday_date
        for h in db.query(PublicHoliday).filter(PublicHoliday.is_active == True, PublicHoliday.holiday_date == target_date).all()
    }
    rules_by_key = {(r.brand_id, r.process_id): r for r in db.query(WorkingRule).all()}
    cov_reqs = db.query(CoverageRequirement).all()

    day_entries = (
        db.query(RosterEntry)
        .filter(
            RosterEntry.roster_month_id == roster_month_id,
            RosterEntry.roster_date == target_date,
        )
        .all()
    )
    working_by_brand_proc: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
    working_brands_by_emp: Dict[int, Set[int]] = defaultdict(set)
    emp_day_status: Dict[int, str] = {}
    for entry in day_entries:
        emp_day_status[entry.employee_id] = entry.entry_status
        if entry.entry_status == "WORKING" and entry.brand_id:
            working_brands_by_emp[entry.employee_id].add(entry.brand_id)
            if entry.process_id:
                working_by_brand_proc[(entry.brand_id, entry.process_id)].add(entry.employee_id)

    all_employees = db.query(Employee).filter(Employee.employment_status == "active").all()
    all_proc_skills: Dict[int, Set[int]] = defaultdict(set)
    for epa in db.query(EmployeeProcessAssignment).all():
        all_proc_skills[epa.employee_id].add(epa.process_id)

    affected_items = []
    for b_id in affected_brand_ids:
        brand = brands_by_id.get(b_id)
        if not brand:
            continue
        b_procs = sorted({pa.process_id for pa in proc_assignments if pa.brand_id == b_id})
        process_impacts = []
        has_gap = False
        for pid in b_procs:
            rule = get_effective_rule(brand, pid, rules_by_key)
            operating = is_process_operating_on_date(rule, target_date, holidays)
            req = get_required_staff_count(b_id, pid, target_date, rule, cov_reqs) if operating else 0
            remaining_emps = sorted(working_by_brand_proc.get((b_id, pid), set()) - {employee_id})
            gap = operating and len(remaining_emps) < req
            if gap:
                has_gap = True
            proc_obj = procs_by_id.get(pid)
            process_impacts.append(
                {
                    "process_id": pid,
                    "process_name": proc_obj.name if proc_obj else f"Process {pid}",
                    "process_code": proc_obj.code if proc_obj else "",
                    "operating_today": operating,
                    "required_staff": req,
                    "remaining_staff_count": len(remaining_emps),
                    "coverage_gap": gap,
                }
            )

        # Rank backup employees for this brand
        backups = find_backup_candidates(
            db=db,
            brand=brand,
            required_process_ids=b_procs,
            target_date=target_date,
            exclude_employee_id=employee_id,
            all_employees=all_employees,
            all_proc_skills=all_proc_skills,
            emp_day_status=emp_day_status,
            working_brands_by_emp=working_brands_by_emp,
        )

        affected_items.append(
            {
                "brand_id": brand.id,
                "brand_name": brand.name,
                "brand_code": brand.code,
                "staffing_tier": brand.staffing_tier,
                "pod_id": brand.pod_id,
                "has_coverage_gap": has_gap,
                "can_remaining_team_cover": not has_gap,
                "processes": process_impacts,
                "suggested_backups": backups[:5],
            }
        )

    open_conflicts = (
        db.query(SchedulingConflict)
        .filter(
            SchedulingConflict.roster_month_id == roster_month_id,
            SchedulingConflict.conflict_date == target_date,
            SchedulingConflict.status == "open",
        )
        .all()
    )

    return {
        "employee_id": emp.id,
        "employee_name": emp.name,
        "employee_code": emp.employee_code,
        "target_date": str(target_date),
        "reason": reason,
        "affected_brands": affected_items,
        "conflicts_detected": [
            {
                "id": c.id,
                "conflict_type": c.conflict_type,
                "severity": c.severity,
                "brand_id": c.brand_id,
                "process_id": c.process_id,
                "description": c.description,
                "suggested_resolution": c.suggested_resolution,
            }
            for c in open_conflicts
        ],
    }


def find_backup_candidates(
    db: Session,
    brand: Brand,
    required_process_ids: List[int],
    target_date: date,
    exclude_employee_id: int,
    all_employees: List[Employee],
    all_proc_skills: Dict[int, Set[int]],
    emp_day_status: Dict[int, str],
    working_brands_by_emp: Dict[int, Set[int]],
) -> List[Dict]:
    req_set = set(required_process_ids)
    candidates = []
    for cand in all_employees:
        if cand.id == exclude_employee_id or cand.employment_status != "active":
            continue
        status_today = emp_day_status.get(cand.id, "WEEKLY_OFF")
        if status_today in ("LEAVE", "COMP_OFF", "UNAVAILABLE"):
            continue
        current_brands = working_brands_by_emp.get(cand.id, set())
        if len(current_brands) >= cand.max_brands_capacity and brand.id not in current_brands:
            continue

        skills = all_proc_skills.get(cand.id, set())
        matched_skills = len(req_set & skills)
        skill_ratio = matched_skills / len(req_set) if req_set else 1.0

        score = 0
        reasons = []
        if cand.pod_id == brand.pod_id:
            score += 40
            reasons.append("Same operational pod")
        if skill_ratio == 1.0:
            score += 35
            reasons.append("Matches all required processes")
        elif matched_skills > 0:
            score += int(25 * skill_ratio)
            reasons.append(f"Matches {matched_skills}/{len(req_set)} processes")
        if status_today == "WEEKLY_OFF" or len(current_brands) == 0:
            score += 20
            reasons.append("Currently free / spare capacity today")
        elif len(current_brands) == 1:
            score += 10
            reasons.append("Light workload (1 brand today)")
        else:
            score -= len(current_brands) * 5

        if cand.is_pod_lead:
            score += 5
            reasons.append("Pod lead cross-coverage capable")

        candidates.append(
            {
                "employee_id": cand.id,
                "employee_code": cand.employee_code,
                "name": cand.name,
                "designation": cand.designation,
                "pod_id": cand.pod_id,
                "current_status_today": status_today,
                "current_brands_count": len(current_brands),
                "max_brands_capacity": cand.max_brands_capacity,
                "suitability_score": max(0, min(100, score)),
                "match_reasons": reasons,
            }
        )

    candidates.sort(key=lambda x: x["suitability_score"], reverse=True)
    return candidates


def approve_replacement_coverage(
    db: Session,
    roster_month_id: int,
    roster_date: date,
    brand_id: int,
    process_id: Optional[int],
    unavailable_employee_id: int,
    replacement_employee_id: int,
    mark_original_unavailable: bool = True,
    reason: str = "Approved backup replacement",
    reviewer_user_id: Optional[int] = None,
) -> Dict:
    """
    Executes manager-approved backup assignment:
      1. Marks original employee UNAVAILABLE on roster_date (if requested)
      2. Assigns replacement employee to cover all affected processes (or specific process) on brand_id
      3. Revalidates roster conflicts and returns updated conflict summary + coverage score
    """
    replacement = db.query(Employee).filter(Employee.id == replacement_employee_id).first()
    if not replacement:
        raise ValueError("Replacement employee not found")

    if mark_original_unavailable:
        avail = (
            db.query(EmployeeAvailability)
            .filter(
                EmployeeAvailability.employee_id == unavailable_employee_id,
                EmployeeAvailability.date == roster_date,
            )
            .first()
        )
        if not avail:
            db.add(
                EmployeeAvailability(
                    employee_id=unavailable_employee_id,
                    date=roster_date,
                    is_available=False,
                    availability_type="unavailable",
                    reason=reason,
                )
            )
        else:
            avail.is_available = False
            avail.availability_type = "unavailable"
            avail.reason = reason

        db.query(RosterEntry).filter(
            RosterEntry.roster_month_id == roster_month_id,
            RosterEntry.employee_id == unavailable_employee_id,
            RosterEntry.roster_date == roster_date,
        ).delete(synchronize_session=False)

        db.add(
            RosterEntry(
                roster_month_id=roster_month_id,
                roster_date=roster_date,
                employee_id=unavailable_employee_id,
                entry_status="UNAVAILABLE",
                is_manual_override=True,
                notes=reason,
            )
        )

    # Determine which processes on brand_id need replacement
    if process_id:
        target_proc_ids = [process_id]
    else:
        orig_procs = (
            db.query(EmployeeProcessAssignment)
            .filter(
                EmployeeProcessAssignment.employee_id == unavailable_employee_id,
                EmployeeProcessAssignment.brand_id == brand_id,
            )
            .all()
        )
        target_proc_ids = [p.process_id for p in orig_procs]
        if not target_proc_ids:
            # Fallback to any working rule processes on brand
            brand_rules = db.query(WorkingRule).filter(WorkingRule.brand_id == brand_id, WorkingRule.process_id.isnot(None)).all()
            target_proc_ids = [r.process_id for r in brand_rules if r.process_id]

    # Remove non-working placeholder row for replacement employee on roster_date (e.g. WEEKLY_OFF)
    db.query(RosterEntry).filter(
        RosterEntry.roster_month_id == roster_month_id,
        RosterEntry.employee_id == replacement_employee_id,
        RosterEntry.roster_date == roster_date,
        RosterEntry.entry_status != "WORKING",
    ).delete(synchronize_session=False)

    # Add WORKING entries for replacement
    for pid in target_proc_ids:
        existing = (
            db.query(RosterEntry)
            .filter(
                RosterEntry.roster_month_id == roster_month_id,
                RosterEntry.employee_id == replacement_employee_id,
                RosterEntry.roster_date == roster_date,
                RosterEntry.brand_id == brand_id,
                RosterEntry.process_id == pid,
            )
            .first()
        )
        if not existing:
            db.add(
                RosterEntry(
                    roster_month_id=roster_month_id,
                    roster_date=roster_date,
                    employee_id=replacement_employee_id,
                    brand_id=brand_id,
                    process_id=pid,
                    entry_status="WORKING",
                    is_manual_override=True,
                    is_backup_assignment=True,
                    notes=f"Backup for emp #{unavailable_employee_id}: {reason}",
                )
            )

    db.flush()
    new_conflicts = validate_and_detect_conflicts(db, roster_month_id, target_dates=[roster_date])
    roster_month = db.query(RosterMonth).filter(RosterMonth.id == roster_month_id).first()

    return {
        "status": "approved_and_revalidated",
        "roster_date": str(roster_date),
        "brand_id": brand_id,
        "processes_covered": target_proc_ids,
        "replacement_employee": {
            "id": replacement.id,
            "name": replacement.name,
            "employee_code": replacement.employee_code,
        },
        "updated_coverage_score": roster_month.coverage_score if roster_month else 0.0,
        "remaining_total_conflicts": roster_month.total_conflicts if roster_month else 0,
        "date_conflicts": [
            {
                "id": c.id,
                "conflict_type": c.conflict_type,
                "severity": c.severity,
                "description": c.description,
                "is_hard_constraint": c.is_hard_constraint,
            }
            for c in new_conflicts
        ],
    }
