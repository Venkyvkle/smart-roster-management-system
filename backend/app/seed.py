from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.auth.jwt import hash_password
from app.models import (
    Brand,
    CompensatoryOff,
    CoverageRequirement,
    Employee,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    LeaveRequest,
    Pod,
    PodLead,
    Process,
    PublicHoliday,
    Role,
    RosterMonth,
    User,
    WeeklyOff,
    WorkingRule,
)
from app.services.scheduler import generate_monthly_roster


def seed_database(db: Session) -> None:
    """Idempotently populates roles, users, pods, processes, 15 brands (80% single-resource),
    34 employees, working rules, holidays, leaves, comp-offs, and initial monthly roster."""
    if db.query(Role).count() > 0:
        return

    # 1. Roles
    roles_data = [
        ("admin", "Full system administration access"),
        ("operations_manager", "Operations planning, roster generation, approvals & change management"),
        ("pod_lead", "Pod-level team oversight, leave review & schedule visibility"),
        ("employee", "Individual schedule and leave view"),
    ]
    roles = {}
    for name, desc in roles_data:
        r = Role(name=name, description=desc)
        db.add(r)
        db.flush()
        roles[name] = r

    # 2. Core Login Users
    admin_user = User(
        email="admin@datastraw.io",
        full_name="Aarav Mehta (Admin)",
        hashed_password=hash_password("Admin@123"),
        role_id=roles["admin"].id,
    )
    ops_user = User(
        email="ops@datastraw.io",
        full_name="Priya Nair (Operations Manager)",
        hashed_password=hash_password("Ops@123"),
        role_id=roles["operations_manager"].id,
    )
    lead_user = User(
        email="podlead@datastraw.io",
        full_name="Rohan Kapoor (Pod Alpha Lead)",
        hashed_password=hash_password("PodLead@123"),
        role_id=roles["pod_lead"].id,
    )
    db.add_all([admin_user, ops_user, lead_user])
    db.flush()

    # 3. Processes (CS, ACC, Retention, NDR)
    proc_specs = [
        ("Customer Support", "CS", "Omnichannel tickets, WhatsApp, email & voice support"),
        ("Abandoned Cart Conversions", "ACC", "Outbound cart recovery & checkout assistance"),
        ("Retention", "RET", "Repeat purchase campaigns, win-back & subscription retention"),
        ("Non-Delivery Report", "NDR", "Courier exception resolution, RTO prevention & address verification"),
    ]
    procs = {}
    for name, code, desc in proc_specs:
        p = Process(name=name, code=code, description=desc)
        db.add(p)
        db.flush()
        procs[code] = p

    # 4. Operational Pods (4 pods)
    pod_specs = [
        ("Pod Alpha - Beauty & Wellness", "ALPHA", "Skincare, personal care & wellness D2C accounts", "365-day CX, cart recovery & NDR tracking"),
        ("Pod Beta - Apparel & Lifestyle", "BETA", "Fashion, activewear & lifestyle D2C brands", "High-volume returns, size exchanges & retention"),
        ("Pod Gamma - Nutrition & Health", "GAMMA", "Supplements, nutraceuticals & functional food", "Subscription retention, consultation CS & NDR"),
        ("Pod Delta - Home & Electronics", "DELTA", "Smart home, kitchenware & consumer tech", "Warranty support, installation CS & high-ticket ACC"),
    ]
    pods = {}
    for name, code, desc, resp in pod_specs:
        pod = Pod(name=name, code=code, description=desc, responsibilities=resp)
        db.add(pod)
        db.flush()
        pods[code] = pod

    # 5. Employees (34 employees: 4 Pod Leads + 30 CX Specialists/Associates)
    emp_specs = [
        # Pod Leads (4)
        ("EMP-001", "Rohan Kapoor", "rohan.kapoor@datastraw.io", "+91-98101-10001", "Pod Lead - CX", "ALPHA", True, "Sunday", "1_day_fixed", 3, lead_user.id),
        ("EMP-002", "Sneha Iyer", "sneha.iyer@datastraw.io", "+91-98101-10002", "Pod Lead - CX", "BETA", True, "Monday", "1_day_fixed", 3, None),
        ("EMP-003", "Vikramaditya Rao", "vikram.rao@datastraw.io", "+91-98101-10003", "Pod Lead - CX", "GAMMA", True, "Tuesday", "1_day_fixed", 3, None),
        ("EMP-004", "Meera Deshmukh", "meera.d@datastraw.io", "+91-98101-10004", "Pod Lead - CX", "DELTA", True, "Wednesday", "1_day_fixed", 3, None),
        # Pod Alpha Specialists (8)
        ("EMP-005", "Ananya Sharma", "ananya.s@datastraw.io", "+91-98101-10005", "Dedicated Brand Specialist", "ALPHA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-006", "Kabir Malhotra", "kabir.m@datastraw.io", "+91-98101-10006", "Dedicated Brand Specialist", "ALPHA", False, "Monday", "1_day_rotational", 2, None),
        ("EMP-007", "Divya Menon", "divya.m@datastraw.io", "+91-98101-10007", "Dedicated Brand Specialist", "ALPHA", False, "Tuesday", "1_day_fixed", 2, None),
        ("EMP-008", "Arjun Verma", "arjun.v@datastraw.io", "+91-98101-10008", "Senior CX Executive", "ALPHA", False, "Wednesday", "1_day_fixed", 3, None),
        ("EMP-009", "Nisha Kulkarni", "nisha.k@datastraw.io", "+91-98101-10009", "CS & Retention Specialist", "ALPHA", False, "Thursday", "1_day_fixed", 2, None),
        ("EMP-010", "Siddharth Joshi", "siddharth.j@datastraw.io", "+91-98101-10010", "Cart Recovery Specialist", "ALPHA", False, "Friday", "1_day_fixed", 2, None),
        ("EMP-011", "Tanya Bhatia", "tanya.b@datastraw.io", "+91-98101-10011", "NDR & Logistics Specialist", "ALPHA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-012", "Karan Gill", "karan.g@datastraw.io", "+91-98101-10012", "Cross-Brand Floater", "ALPHA", False, "Saturday", "1_day_rotational", 3, None),
        # Pod Beta Specialists (8)
        ("EMP-013", "Ritika Sen", "ritika.s@datastraw.io", "+91-98101-10013", "Dedicated Brand Specialist", "BETA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-014", "Aditya Chatterjee", "aditya.c@datastraw.io", "+91-98101-10014", "Dedicated Brand Specialist", "BETA", False, "Monday", "1_day_fixed", 2, None),
        ("EMP-015", "Pooja Hegde", "pooja.h@datastraw.io", "+91-98101-10015", "Dedicated Brand Specialist", "BETA", False, "Tuesday", "1_day_fixed", 2, None),
        ("EMP-016", "Manish Tiwari", "manish.t@datastraw.io", "+91-98101-10016", "CS Lead Associate", "BETA", False, "Wednesday", "1_day_fixed", 2, None),
        ("EMP-017", "Shruti Bansal", "shruti.b@datastraw.io", "+91-98101-10017", "ACC Conversion Specialist", "BETA", False, "Thursday", "1_day_fixed", 2, None),
        ("EMP-018", "Nikhil Gupta", "nikhil.g@datastraw.io", "+91-98101-10018", "NDR Operations Executive", "BETA", False, "Friday", "1_day_fixed", 2, None),
        ("EMP-019", "Ishita Roy", "ishita.r@datastraw.io", "+91-98101-10019", "Cross-Brand Floater", "BETA", False, "Saturday", "1_day_rotational", 3, None),
        ("EMP-020", "Varun Khanna", "varun.k@datastraw.io", "+91-98101-10020", "Retention Specialist", "BETA", False, "Sunday", "1_day_fixed", 2, None),
        # Pod Gamma Specialists (7)
        ("EMP-021", "Sanya Mirza-Patel", "sanya.p@datastraw.io", "+91-98101-10021", "Dedicated Brand Specialist", "GAMMA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-022", "Raghavendra Rao", "raghav.r@datastraw.io", "+91-98101-10022", "Dedicated Brand Specialist", "GAMMA", False, "Monday", "1_day_fixed", 2, None),
        ("EMP-023", "Aishwarya Krishnan", "aishwarya.k@datastraw.io", "+91-98101-10023", "Dedicated Brand Specialist", "GAMMA", False, "Tuesday", "1_day_fixed", 2, None),
        ("EMP-024", "Deepak Chawla", "deepak.c@datastraw.io", "+91-98101-10024", "Senior CS Associate", "GAMMA", False, "Wednesday", "1_day_fixed", 2, None),
        ("EMP-025", "Neha Saxena", "neha.s@datastraw.io", "+91-98101-10025", "Senior CS Associate", "GAMMA", False, "Thursday", "1_day_fixed", 2, None),
        ("EMP-026", "Pranav Kulkarni", "pranav.k@datastraw.io", "+91-98101-10026", "ACC & NDR Executive", "GAMMA", False, "Friday", "1_day_fixed", 2, None),
        ("EMP-027", "Swati Mishra", "swati.m@datastraw.io", "+91-98101-10027", "Cross-Brand Floater", "GAMMA", False, "Saturday", "1_day_rotational", 3, None),
        # Pod Delta Specialists (7)
        ("EMP-028", "Harshvardhan Singh", "harsh.s@datastraw.io", "+91-98101-10028", "Dedicated Brand Specialist", "DELTA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-029", "Kavya Nambiar", "kavya.n@datastraw.io", "+91-98101-10029", "Dedicated Brand Specialist", "DELTA", False, "Monday", "1_day_fixed", 2, None),
        ("EMP-030", "Yashwant Reddy", "yashwant.r@datastraw.io", "+91-98101-10030", "Dedicated Brand Specialist", "DELTA", False, "Tuesday", "1_day_fixed", 2, None),
        ("EMP-031", "Zoya Khan", "zoya.k@datastraw.io", "+91-98101-10031", "Technical CS Specialist", "DELTA", False, "Sunday", "1_day_fixed", 2, None),
        ("EMP-032", "Rishabh Pant-Joshi", "rishabh.j@datastraw.io", "+91-98101-10032", "ACC & Retention Exec", "DELTA", False, "Thursday", "1_day_fixed", 2, None),
        ("EMP-033", "Simran Kaur", "simran.k@datastraw.io", "+91-98101-10033", "Cross-Brand Floater", "DELTA", False, "Friday", "1_day_rotational", 3, None),
        ("EMP-034", "Devansh Agrawal", "devansh.a@datastraw.io", "+91-98101-10034", "NDR & Escalations Specialist", "DELTA", False, "Saturday", "1_day_fixed", 3, None),
    ]

    emps = {}
    for code, name, email, phone, desig, pod_code, is_lead, pref_off, pat, cap, uid in emp_specs:
        emp = Employee(
            employee_code=code,
            user_id=uid,
            name=name,
            email=email,
            phone=phone,
            designation=desig,
            pod_id=pods[pod_code].id,
            is_pod_lead=is_lead,
            preferred_weekly_off=pref_off,
            weekly_off_pattern=pat,
            employment_status="active",
            max_brands_capacity=cap,
        )
        db.add(emp)
        db.flush()
        emps[code] = emp

    # Link Pod Leads
    for pod_code, emp_code in [("ALPHA", "EMP-001"), ("BETA", "EMP-002"), ("GAMMA", "EMP-003"), ("DELTA", "EMP-004")]:
        db.add(PodLead(pod_id=pods[pod_code].id, employee_id=emps[emp_code].id))

    # 6. Brands (15 Brands: 12 Single-Resource = 80%, 3 Multi-Employee = 20%)
    brand_specs = [
        # 12 Single-Resource Brands (80%)
        ("GlowTheory Skincare", "GLOW", "Skincare", "ALPHA", "365_days", "single_dedicated"),
        ("Verdant Ayurveda", "VERD", "Ayurvedic Wellness", "ALPHA", "sundays_and_holidays_off", "single_dedicated"),
        ("Bloom & Mist", "BLOM", "Fragrance", "ALPHA", "daily_except_holidays", "single_dedicated"),
        ("ThreadCraft Studio", "THRD", "Apparel", "BETA", "sundays_and_holidays_off", "single_dedicated"),
        ("SoleStride Footwear", "SOLE", "Footwear", "BETA", "365_days", "single_dedicated"),
        ("UrbanLoom Home", "LOOM", "Home Textiles", "BETA", "daily_except_holidays", "single_dedicated"),
        ("PureRoot Organics", "PURE", "Organic Foods", "GAMMA", "sundays_and_holidays_off", "single_dedicated"),
        ("ZenSip Matcha", "ZENS", "Beverages", "GAMMA", "365_days", "single_dedicated"),
        ("NutriPulse Daily", "NUTR", "Vitamins", "GAMMA", "daily_except_holidays", "single_dedicated"),
        ("VoltEdge Audio", "VOLT", "Consumer Audio", "DELTA", "sundays_and_holidays_off", "single_dedicated"),
        ("ChefCraft Kitchen", "CHEF", "Cookware", "DELTA", "daily_except_holidays", "single_dedicated"),
        ("LumenSmart Living", "LUMN", "Smart Home", "DELTA", "365_days", "single_dedicated"),
        # 3 Multi-Employee Brands (20%)
        ("Aura Botanics", "AURA", "Clean Beauty", "ALPHA", "365_days", "multi_employee"),
        ("Veloce Activewear", "VELO", "Sportswear", "BETA", "365_days", "multi_employee"),
        ("Kinetix Nutrition", "KINE", "Sports Nutrition", "GAMMA", "365_days", "multi_employee"),
    ]
    brands = {}
    for name, code, cat, pod_code, cal, tier in brand_specs:
        b = Brand(
            name=name,
            code=code,
            category=cat,
            pod_id=pods[pod_code].id,
            operating_calendar_type=cal,
            staffing_tier=tier,
        )
        db.add(b)
        db.flush()
        brands[code] = b

    # 7. Brand Working Rules + Process Assignments
    def add_rule(b_code, p_code, rule_type, sun, hol, mask="1111111", min_staff=1, rot=True):
        db.add(
            WorkingRule(
                brand_id=brands[b_code].id,
                process_id=procs[p_code].id if p_code else None,
                rule_type=rule_type,
                operates_sundays=sun,
                operates_public_holidays=hol,
                active_days_mask=mask,
                min_daily_staff=min_staff,
                allow_rotational_off=rot,
            )
        )

    def assign_emp(emp_code, b_code, proc_codes, is_primary=True, handles_all=False, prof="primary"):
        db.add(
            EmployeeBrandAssignment(
                employee_id=emps[emp_code].id,
                brand_id=brands[b_code].id,
                is_primary=is_primary,
                handles_all_processes=handles_all,
            )
        )
        for pc in proc_codes:
            db.add(
                EmployeeProcessAssignment(
                    employee_id=emps[emp_code].id,
                    brand_id=brands[b_code].id,
                    process_id=procs[pc].id,
                    proficiency_level=prof,
                )
            )

    # Single-Resource Brands (12) - each has 1 primary dedicated employee handling all processes
    single_configs = [
        # (brand_code, primary_emp, backup_emp_or_None, procs_list, cal_type)
        ("GLOW", "EMP-005", "EMP-012", ["CS", "ACC", "NDR"], "365_days"),
        ("VERD", "EMP-006", None, ["CS", "RET"], "sundays_and_holidays_off"),
        ("BLOM", "EMP-007", "EMP-008", ["CS", "ACC"], "daily_except_holidays"),
        ("THRD", "EMP-013", None, ["CS", "ACC", "NDR"], "sundays_and_holidays_off"),
        ("SOLE", "EMP-014", "EMP-019", ["CS", "NDR"], "365_days"),
        ("LOOM", "EMP-015", "EMP-019", ["CS", "RET"], "daily_except_holidays"),
        ("PURE", "EMP-021", None, ["CS", "ACC"], "sundays_and_holidays_off"),
        ("ZENS", "EMP-022", "EMP-027", ["CS", "ACC", "RET"], "365_days"),
        ("NUTR", "EMP-023", "EMP-027", ["CS", "NDR"], "daily_except_holidays"),
        ("VOLT", "EMP-028", None, ["CS", "NDR"], "sundays_and_holidays_off"),
        ("CHEF", "EMP-029", "EMP-033", ["CS", "ACC"], "daily_except_holidays"),
        ("LUMN", "EMP-030", None, ["CS", "ACC", "NDR"], "365_days"),
    ]

    for b_code, p_emp, b_emp, p_list, cal in single_configs:
        sun = cal in ("365_days", "daily_except_holidays")
        hol = cal == "365_days"
        mask = "1111111" if sun else "1111110"
        for pc in p_list:
            # Make GLOW's ACC follow daily_except_holidays while CS & NDR run 365_days (per-process rules!)
            if b_code == "GLOW" and pc == "ACC":
                add_rule(b_code, pc, "daily_except_holidays", True, False, "1111111", 1, True)
            else:
                add_rule(b_code, pc, cal, sun, hol, mask, 1, sun)
        assign_emp(p_emp, b_code, p_list, is_primary=True, handles_all=True, prof="primary")
        if b_emp:
            assign_emp(b_emp, b_code, p_list, is_primary=False, handles_all=False, prof="backup")

    # Multi-Employee Brand 1: Aura Botanics (3 employees: shared CS min_staff=2 on weekdays, separate RET/ACC)
    add_rule("AURA", "CS", "365_days", True, True, "1111111", 1, True)
    add_rule("AURA", "ACC", "daily_except_holidays", True, False, "1111111", 1, True)
    add_rule("AURA", "RET", "sundays_and_holidays_off", False, False, "1111110", 1, False)
    assign_emp("EMP-008", "AURA", ["CS"], True, False, "primary")
    assign_emp("EMP-009", "AURA", ["CS", "RET"], True, False, "primary")
    assign_emp("EMP-010", "AURA", ["ACC"], True, False, "primary")
    # Also assign EMP-011 as NDR backup for Pod Alpha
    add_rule("AURA", "NDR", "daily_except_holidays", True, False, "1111111", 1, True)
    assign_emp("EMP-011", "AURA", ["NDR"], True, False, "primary")

    # Multi-Employee Brand 2: Veloce Activewear (3 employees handling separate processes: CS, ACC, NDR)
    add_rule("VELO", "CS", "365_days", True, True, "1111111", 1, True)
    add_rule("VELO", "ACC", "daily_except_holidays", True, False, "1111111", 1, True)
    add_rule("VELO", "NDR", "sundays_and_holidays_off", False, False, "1111110", 1, False)
    assign_emp("EMP-016", "VELO", ["CS"], True, False, "primary")
    assign_emp("EMP-017", "VELO", ["ACC"], True, False, "primary")
    assign_emp("EMP-018", "VELO", ["NDR"], True, False, "primary")
    assign_emp("EMP-020", "VELO", ["CS"], False, False, "backup")

    # Multi-Employee Brand 3: Kinetix Nutrition (overlapping CS shared by 2 employees min=2 Mon-Fri, 1 Sat-Sun)
    add_rule("KINE", "CS", "365_days", True, True, "1111111", 1, True)
    add_rule("KINE", "ACC", "365_days", True, True, "1111111", 1, True)
    add_rule("KINE", "NDR", "daily_except_holidays", True, False, "1111111", 1, True)
    assign_emp("EMP-024", "KINE", ["CS"], True, False, "primary")
    assign_emp("EMP-025", "KINE", ["CS"], True, False, "primary")
    assign_emp("EMP-026", "KINE", ["ACC", "NDR"], True, False, "primary")
    assign_emp("EMP-027", "KINE", ["ACC", "NDR"], False, False, "backup")

    # Coverage requirement override: KINE CS needs 2 staff on Mondays & Tuesdays (high volume)
    for dow in (0, 1):
        db.add(
            CoverageRequirement(
                brand_id=brands["KINE"].id,
                process_id=procs["CS"].id,
                day_of_week=dow,
                min_employees=2,
                is_mandatory=True,
                notes="High-volume Mon/Tue CS requirement",
            )
        )

    # Mandatory weekly off examples
    db.add(WeeklyOff(employee_id=emps["EMP-006"].id, day_of_week=6, is_mandatory=True))  # Sunday mandatory off
    db.add(WeeklyOff(employee_id=emps["EMP-013"].id, day_of_week=6, is_mandatory=True))

    # 8. Public Holidays (seeded for current month + adjacent month)
    today = date.today()
    cur_year, cur_month = today.year, today.month
    holiday_candidates = [
        (date(cur_year, cur_month, 15), "Mid-Month Public Holiday", "national"),
        (date(cur_year, cur_month, 26), "Operations Founders Day", "company"),
    ]
    if cur_month == 12:
        holiday_candidates.append((date(cur_year, 12, 25), "Christmas Day", "national"))
        holiday_candidates.append((date(cur_year + 1, 1, 1), "New Year's Day", "national"))
    else:
        next_m = cur_month + 1
        holiday_candidates.append((date(cur_year, next_m, 14), "Regional Festival Holiday", "regional"))

    for h_date, h_name, h_type in holiday_candidates:
        if not db.query(PublicHoliday).filter(PublicHoliday.holiday_date == h_date).first():
            db.add(PublicHoliday(holiday_date=h_date, name=h_name, holiday_type=h_type))

    # 9. Sample Planned Leaves & Comp-Offs in current month
    leave_items = [
        ("EMP-024", date(cur_year, cur_month, 10), date(cur_year, cur_month, 11), "planned", "Family function", "approved"),
        ("EMP-009", date(cur_year, cur_month, 18), date(cur_year, cur_month, 19), "planned", "Personal travel", "approved"),
        ("EMP-017", date(cur_year, cur_month, 22), date(cur_year, cur_month, 23), "sick", "Medical checkup", "pending"),
        ("EMP-030", date(cur_year, cur_month, 24), date(cur_year, cur_month, 24), "planned", "Pending approval - triggers conflict check if approved", "pending"),
    ]
    for e_code, s_dt, e_dt, l_type, reason, status in leave_items:
        db.add(
            LeaveRequest(
                employee_id=emps[e_code].id,
                start_date=s_dt,
                end_date=e_dt,
                leave_type=l_type,
                reason=reason,
                status=status,
                reviewed_by=ops_user.id if status == "approved" else None,
            )
        )

    db.add(
        CompensatoryOff(
            employee_id=emps["EMP-008"].id,
            earned_date=date(cur_year, cur_month, 1),
            comp_off_date=date(cur_year, cur_month, 20),
            status="scheduled",
            reason="Worked holiday shift",
            approved_by=ops_user.id,
        )
    )

    db.commit()

    # 10. Generate live initial roster for the current month so dashboard & views have real DB data
    generate_monthly_roster(
        db=db,
        year=cur_year,
        month=cur_month,
        user_id=ops_user.id,
        respect_preferences=True,
        overwrite_manual=True,
    )
