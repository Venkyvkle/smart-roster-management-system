# Architecture & Approach Note — Smart Roster Management System

## 1. Problem Framing & Operational Model
D2C customer-experience operations do not fit a uniform "9-to-5 Mon–Fri" workforce model:
- **80% Single-Resource Brands**: A single dedicated specialist handles all processes (`CS`, `ACC`, `RET`, `NDR`) for a brand. Any unplanned absence or weekly off leaves the entire brand uncovered unless backed up.
- **20% Multi-Employee Brands**: 2–3 employees either split processes (`CS` vs `ACC` vs `NDR`) or share the same process with day-of-week minimum staffing floors (e.g., `Kinetix Nutrition` `CS` requires 2 staff on Mondays & Tuesdays).
- **Per-Process Operating Calendars**: Within the same brand, `CS` can run `365_days` while `ACC` runs `daily_except_holidays` and `Retention` runs `sundays_and_holidays_off`.

Therefore, our architecture separates **Brand/Process Operating Calendars** (`working_rules`, `coverage_requirements`, `public_holidays`) from **Individual Employee Schedules** (`employee_availability`, `weekly_offs`, `leave_requests`, `compensatory_offs`).

---

## 2. System Architecture

```
+-----------------------------------+        HTTPS / JWT Bearer        +-----------------------------------+
| React 18 + Vite + Tailwind +      |  ----------------------------->  | FastAPI REST API (Swagger /docs)  |
| Recharts SPA (Vercel)             |  <-----------------------------  | SQLAlchemy 2.0 ORM (Render)       |
+-----------------------------------+                                  +-----------------+-----------------+
                                                                                         |
                                                       +---------------------------------+---------------------------------+
                                                       |                                 |                                 |
                                           +-----------v-----------+         +-----------v-----------+         +-----------v-----------+
                                           | Deterministic         |         | Conflict Detector &   |         | Change Manager &      |
                                           | Roster Generator      |         | Constraint Validator  |         | Backup Ranker         |
                                           | (scheduler.py)        |         | (conflict_detector.py)|         | (change_manager.py)   |
                                           +-----------------------+         +-----------------------+         +-----------------------+
                                                                                         |
                                                                             +-----------v-----------+
                                                                             | PostgreSQL 16 (19     |
                                                                             | Normalized Tables)    |
                                                                             | (Supabase / Docker)   |
                                                                             +-----------------------+
```

---

## 3. Scheduling Engine Design (`backend/app/services/scheduler.py`)

We use a **deterministic, constraint-prioritized greedy + fairness-scoring solver** rather than a black-box heuristic so every scheduling decision is 100% reproducible, explainable, and fast (< 150ms for 34 employees × 31 days).

### Constraint Hierarchy
1. **Hard Employee Unavailability (Never Violated)**:
   - Approved `LeaveRequest` (`LEAVE`)
   - Scheduled/Used `CompensatoryOff` (`COMP_OFF`)
   - Explicit `EmployeeAvailability` unavailability (`UNAVAILABLE`)
   - Mandatory `WeeklyOff` (`is_mandatory = True` -> `WEEKLY_OFF`)
2. **Brand & Process Operating Calendar**:
   - Evaluates effective `WorkingRule` `(brand_id, process_id)` -> `(brand_id, None)` -> `brand.operating_calendar_type`.
   - Evaluates `CoverageRequirement` overrides (specific date > day-of-week > default).
   - Employees whose assigned processes are all non-operating on a `PublicHoliday` receive `PUBLIC_HOLIDAY`.
3. **Mandatory Coverage vs. Soft Weekly-Off Preference**:
   - On multi-employee/shared processes or brands with secondary backups, employees requesting a preferred off day (or reaching 6 consecutive workdays) are rotated to `WEEKLY_OFF` while teammates maintain `min_required_staff`.
   - On single-resource 365-day brands with no backup, **mandatory client coverage takes priority over soft weekly-off preferences**, and a low-severity `PREFERENCE_VIOLATION` alert is surfaced to the manager recommending a backup resource.
4. **Never Silently Generate Invalid Schedules**:
   - Immediately after generation (and after every manual edit or leave approval), `validate_and_detect_conflicts` inspects all 8 conflict categories (`BRAND_COVERAGE_GAP`, `PROCESS_COVERAGE_GAP`, `INSUFFICIENT_STAFFING`, `LEAVE_CONFLICT`, `WEEKLY_OFF_CONFLICT`, `AVAILABILITY_CONFLICT`, `OVERLAPPING_RESPONSIBILITY`, `PREFERENCE_VIOLATION`) and calculates an exact slot-level `coverage_score`.

---

## 4. Change Management & Backup Scoring (`backend/app/services/change_manager.py`)

When an employee becomes unavailable on a working day:
1. Evaluates every `(brand, process)` owned by that employee on `target_date`.
2. Distinguishes **multi-employee resilience** (remaining teammates still meet `min_required_staff`) from **single-resource coverage gaps**.
3. Scores every active, available employee out of 100:
   - `+40` Same operational pod (brand/context familiarity)
   - `+35` Full match on required process skills (or proportional partial match)
   - `+20` Currently on `WEEKLY_OFF` or zero assigned brands today (spare capacity)
   - `+10` Light workload (`1` brand today), penalized for heavier loads
   - `+5` Pod Lead cross-coverage capability
4. Approving a backup updates `RosterEntry` with `is_backup_assignment=True`, revalidates the date, clears the coverage gap conflict, and updates the monthly coverage percentage.
