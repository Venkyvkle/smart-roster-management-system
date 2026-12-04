from calendar import monthrange
from datetime import date

from app.models import (
    Brand,
    Employee,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    LeaveRequest,
    Process,
    PublicHoliday,
    RosterEntry,
    RosterMonth,
    SchedulingConflict,
)
from app.services.change_manager import (
    approve_replacement_coverage,
    simulate_employee_unavailability,
)
from app.services.conflict_detector import validate_and_detect_conflicts
from app.services.scheduler import generate_monthly_roster


def test_1_generate_monthly_roster_for_all_employees_and_80_pct_rule(db_session):
    today = date.today()
    employees = db_session.query(Employee).filter(Employee.employment_status == "active").all()
    brands = db_session.query(Brand).filter(Brand.is_active == True).all()

    assert len(employees) >= 30
    assert len(brands) >= 10

    single_brands = [b for b in brands if b.staffing_tier == "single_dedicated"]
    assert len(single_brands) / len(brands) >= 0.75  # ~80%

    roster = generate_monthly_roster(db_session, today.year, today.month, overwrite_manual=True)
    assert roster.id is not None

    _, num_days = monthrange(today.year, today.month)
    entries = db_session.query(RosterEntry).filter(RosterEntry.roster_month_id == roster.id).all()
    scheduled_emp_ids = {e.employee_id for e in entries}
    assert scheduled_emp_ids == {e.id for e in employees}
    # Every employee has at least 1 entry per day of the month
    for emp in employees:
        emp_dates = {e.roster_date for e in entries if e.employee_id == emp.id}
        assert len(emp_dates) == num_days


def test_2_verify_365_day_brand_coverage(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    glow = db_session.query(Brand).filter_by(code="GLOW").first()
    cs = db_session.query(Process).filter_by(code="CS").first()

    _, num_days = monthrange(today.year, today.month)
    # GLOW CS is 365_days: must have >=1 WORKING entry on every single day including Sundays & Holidays
    for day_num in range(1, num_days + 1):
        d = date(today.year, today.month, day_num)
        working = (
            db_session.query(RosterEntry)
            .filter_by(
                roster_month_id=roster.id,
                roster_date=d,
                brand_id=glow.id,
                process_id=cs.id,
                entry_status="WORKING",
            )
            .all()
        )
        assert len(working) >= 1, f"GLOW CS missing coverage on {d}"


def test_3_verify_sunday_and_holiday_restrictions(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    verd = db_session.query(Brand).filter_by(code="VERD").first()  # sundays_and_holidays_off
    blom = db_session.query(Brand).filter_by(code="BLOM").first()  # daily_except_holidays

    holidays = {
        h.holiday_date
        for h in db_session.query(PublicHoliday)
        .filter(
            PublicHoliday.holiday_date >= date(today.year, today.month, 1),
            PublicHoliday.holiday_date <= date(today.year, today.month, monthrange(today.year, today.month)[1]),
        )
        .all()
    }
    assert len(holidays) >= 1

    verd_entries = (
        db_session.query(RosterEntry)
        .filter_by(roster_month_id=roster.id, brand_id=verd.id, entry_status="WORKING")
        .all()
    )
    for e in verd_entries:
        assert e.roster_date.weekday() != 6, "VERD should not operate on Sunday"
        assert e.roster_date not in holidays, "VERD should not operate on Public Holiday"

    blom_entries = (
        db_session.query(RosterEntry)
        .filter_by(roster_month_id=roster.id, brand_id=blom.id, entry_status="WORKING")
        .all()
    )
    for e in blom_entries:
        assert e.roster_date not in holidays, "BLOM should not operate on Public Holiday"


def test_4_verify_employee_weekly_offs(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    # EMP-006 has mandatory Sunday off
    emp6 = db_session.query(Employee).filter_by(employee_code="EMP-006").first()
    entries = db_session.query(RosterEntry).filter_by(roster_month_id=roster.id, employee_id=emp6.id).all()
    sunday_entries = [e for e in entries if e.roster_date.weekday() == 6]
    assert len(sunday_entries) >= 4
    for se in sunday_entries:
        assert se.entry_status in ("WEEKLY_OFF", "PUBLIC_HOLIDAY", "LEAVE")


def test_5_verify_approved_leaves(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    # EMP-024 has approved leave on 10th and 11th of current month
    emp24 = db_session.query(Employee).filter_by(employee_code="EMP-024").first()
    for day_num in (10, 11):
        d = date(today.year, today.month, day_num)
        rows = (
            db_session.query(RosterEntry)
            .filter_by(roster_month_id=roster.id, employee_id=emp24.id, roster_date=d)
            .all()
        )
        assert len(rows) == 1
        assert rows[0].entry_status == "LEAVE"


def test_6_verify_minimum_process_staffing_detection(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    kine = db_session.query(Brand).filter_by(code="KINE").first()
    cs = db_session.query(Process).filter_by(code="CS").first()

    # Find a Monday or Tuesday in current month where KINE CS requires 2 staff
    _, num_days = monthrange(today.year, today.month)
    mon_or_tue = next(
        date(today.year, today.month, d)
        for d in range(1, num_days + 1)
        if date(today.year, today.month, d).weekday() in (0, 1) and d not in (10, 11)
    )
    # Remove one of the two CS workers (EMP-024) on that day -> should flag INSUFFICIENT_STAFFING
    emp24 = db_session.query(Employee).filter_by(employee_code="EMP-024").first()
    db_session.query(RosterEntry).filter_by(
        roster_month_id=roster.id, employee_id=emp24.id, roster_date=mon_or_tue
    ).delete(synchronize_session=False)
    db_session.add(
        RosterEntry(
            roster_month_id=roster.id,
            roster_date=mon_or_tue,
            employee_id=emp24.id,
            entry_status="LEAVE",
            is_manual_override=True,
        )
    )
    db_session.flush()

    conflicts = validate_and_detect_conflicts(db_session, roster.id, target_dates=[mon_or_tue])
    insuff = [
        c
        for c in conflicts
        if c.brand_id == kine.id and c.process_id == cs.id and c.conflict_type == "INSUFFICIENT_STAFFING"
    ]
    assert len(insuff) >= 1


def test_7_detect_overlapping_employee_assignments(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    # EMP-005 handles GLOW (all processes, max_brands_capacity=2). Assign working on 3 distinct brands on day 5
    emp5 = db_session.query(Employee).filter_by(employee_code="EMP-005").first()
    brands = db_session.query(Brand).limit(3).all()
    cs = db_session.query(Process).filter_by(code="CS").first()
    target_d = date(today.year, today.month, 5)

    db_session.query(RosterEntry).filter_by(
        roster_month_id=roster.id, employee_id=emp5.id, roster_date=target_d
    ).delete(synchronize_session=False)

    for b in brands:
        db_session.add(
            RosterEntry(
                roster_month_id=roster.id,
                roster_date=target_d,
                employee_id=emp5.id,
                brand_id=b.id,
                process_id=cs.id,
                entry_status="WORKING",
                is_manual_override=True,
            )
        )
    db_session.flush()

    conflicts = validate_and_detect_conflicts(db_session, roster.id, target_dates=[target_d])
    overlaps = [c for c in conflicts if c.employee_id == emp5.id and c.conflict_type == "OVERLAPPING_RESPONSIBILITY"]
    assert len(overlaps) >= 1


def test_8_and_9_handle_unavailable_single_resource_and_suggest_backup(db_session):
    today = date.today()
    roster = db_session.query(RosterMonth).filter_by(year=today.year, month=today.month).first()
    # EMP-030 manages ALL processes for LumenSmart Living (LUMN, 365_days, no pre-assigned backup)
    emp30 = db_session.query(Employee).filter_by(employee_code="EMP-030").first()
    lumn = db_session.query(Brand).filter_by(code="LUMN").first()
    target_d = date(today.year, today.month, 12)

    impact = simulate_employee_unavailability(
        db=db_session,
        roster_month_id=roster.id,
        employee_id=emp30.id,
        target_date=target_d,
        reason="Emergency sick leave",
        apply_unavailability=True,
    )

    assert len(impact["affected_brands"]) >= 1
    lumn_impact = next(b for b in impact["affected_brands"] if b["brand_id"] == lumn.id)
    assert lumn_impact["has_coverage_gap"] is True
    assert lumn_impact["can_remaining_team_cover"] is False
    assert len(lumn_impact["suggested_backups"]) >= 1

    # Scenario 9: Approve top suggested backup employee and verify gap closes
    top_backup_id = lumn_impact["suggested_backups"][0]["employee_id"]
    result = approve_replacement_coverage(
        db=db_session,
        roster_month_id=roster.id,
        roster_date=target_d,
        brand_id=lumn.id,
        process_id=None,
        unavailable_employee_id=emp30.id,
        replacement_employee_id=top_backup_id,
        mark_original_unavailable=True,
        reason="Manager approved backup coverage",
    )
    assert result["status"] == "approved_and_revalidated"
    hard_lumn_conflicts = [
        c for c in result["date_conflicts"] if c["is_hard_constraint"] and "LumenSmart" in c["description"]
    ]
    assert len(hard_lumn_conflicts) == 0


def test_10_validate_manually_edited_schedules_via_api(db_session):
    from app.models import User
    from app.routers.auth import login
    from app.routers.roster import edit_roster_entry
    from app.schemas.auth import LoginRequest
    from app.schemas.roster import RosterEntryEditRequest

    # Authenticate via login endpoint handler
    token_res = login(LoginRequest(email="ops@datastraw.io", password="Ops@123"), db=db_session)
    assert token_res.access_token
    assert token_res.user.role == "operations_manager"

    ops_user = db_session.query(User).filter_by(email="ops@datastraw.io").first()
    today = date.today()
    emp24 = db_session.query(Employee).filter_by(employee_code="EMP-024").first()
    kine = db_session.query(Brand).filter_by(code="KINE").first()
    cs = db_session.query(Process).filter_by(code="CS").first()

    # Manually edit EMP-024 on day 10 (when they have APPROVED LEAVE) to WORKING -> triggers LEAVE_CONFLICT
    edit_data = edit_roster_entry(
        year=today.year,
        month=today.month,
        payload=RosterEntryEditRequest(
            roster_date=date(today.year, today.month, 10),
            employee_id=emp24.id,
            entry_status="WORKING",
            brand_id=kine.id,
            process_id=cs.id,
            revalidate=True,
        ),
        db=db_session,
        _user=ops_user,
    )
    assert any(c["conflict_type"] == "LEAVE_CONFLICT" for c in edit_data["date_conflicts"])

    # Revert manual edit back to LEAVE -> LEAVE_CONFLICT disappears
    fix_data = edit_roster_entry(
        year=today.year,
        month=today.month,
        payload=RosterEntryEditRequest(
            roster_date=date(today.year, today.month, 10),
            employee_id=emp24.id,
            entry_status="LEAVE",
            revalidate=True,
        ),
        db=db_session,
        _user=ops_user,
    )
    assert not any(c["conflict_type"] == "LEAVE_CONFLICT" for c in fix_data["date_conflicts"])


def test_roster_generation_supports_future_years_and_rejects_invalid_dates(client):
    login_response = client.post(
        "/api/auth/login",
        json={"email": "ops@datastraw.io", "password": "Ops@123"},
    )
    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    future_response = client.post(
        "/api/roster/generate",
        json={"year": 2036, "month": 1},
        headers=headers,
    )
    assert future_response.status_code == 200
    assert future_response.json()["year"] == 2036

    invalid_month_response = client.post(
        "/api/roster/generate",
        json={"year": 2036, "month": 13},
        headers=headers,
    )
    assert invalid_month_response.status_code == 400

    invalid_year_response = client.post(
        "/api/roster/generate",
        json={"year": 10000, "month": 1},
        headers=headers,
    )
    assert invalid_year_response.status_code == 400


def test_change_management_api_approves_backup_and_blocks_invalid_publish(client):
    login_response = client.post(
        "/api/auth/login",
        json={"email": "ops@datastraw.io", "password": "Ops@123"},
    )
    assert login_response.status_code == 200
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    today = date.today()
    roster_months = client.get("/api/roster/months", headers=headers)
    assert roster_months.status_code == 200
    roster = next(
        item
        for item in roster_months.json()
        if item["year"] == today.year and item["month"] == today.month
    )

    employees = client.get("/api/employees", headers=headers).json()
    unavailable_employee = next(
        item for item in employees if item["employee_code"] == "EMP-030"
    )
    lumn = next(
        item
        for item in client.get("/api/brands", headers=headers).json()
        if item["code"] == "LUMN"
    )
    target_date = date(today.year, today.month, 12)

    simulation_response = client.post(
        "/api/changes/simulate-unavailability",
        headers=headers,
        json={
            "roster_month_id": roster["id"],
            "employee_id": unavailable_employee["id"],
            "target_date": str(target_date),
            "reason": "API functional test",
        },
    )
    assert simulation_response.status_code == 200
    lumn_impact = next(
        item
        for item in simulation_response.json()["affected_brands"]
        if item["brand_id"] == lumn["id"]
    )
    assert lumn_impact["has_coverage_gap"] is True
    assert lumn_impact["suggested_backups"]

    approval_response = client.post(
        "/api/changes/approve-replacement",
        headers=headers,
        json={
            "roster_month_id": roster["id"],
            "roster_date": str(target_date),
            "brand_id": lumn["id"],
            "process_id": None,
            "unavailable_employee_id": unavailable_employee["id"],
            "replacement_employee_id": lumn_impact["suggested_backups"][0]["employee_id"],
            "mark_original_unavailable": True,
            "reason": "API functional test",
        },
    )
    assert approval_response.status_code == 200
    approval = approval_response.json()
    assert approval["status"] == "approved_and_revalidated"
    assert not any(
        conflict["is_hard_constraint"] and "LumenSmart" in conflict["description"]
        for conflict in approval["date_conflicts"]
    )

    publish_response = client.post(
        f"/api/roster/{today.year}/{today.month}/publish",
        headers=headers,
    )
    assert publish_response.status_code == 409
