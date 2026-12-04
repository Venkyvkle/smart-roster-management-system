# Smart Roster Management System — DataStraw Operations Suite

A production-quality, full-stack workforce scheduling and roster management platform designed for multi-brand D2C customer experience (CX) and operations teams.

Built with **React 18 + Vite + Tailwind CSS + Recharts** (Frontend), **Python FastAPI + SQLAlchemy + JWT** (Backend), and **PostgreSQL** (Database).

---

## Key Features

- **Role-Based JWT Authentication**: Admin (`admin@datastraw.io`), Operations Manager (`ops@datastraw.io`), and Pod Lead (`podlead@datastraw.io`).
- **Live Operations Dashboard**: Real-time DB metrics (34 employees, 15 brands, 4 pods, 4 processes, daily working/leave/weekly-off counts, coverage %, hard conflicts, upcoming holidays, monthly workforce chart).
- **Employee, Brand, Pod & Process CRUD**: Dynamic assignments supporting single-resource dedicated brands (~80%) and multi-employee brands (~20%) with separate or shared processes (`CS`, `ACC`, `RET`, `NDR`).
- **Client-Specific Working Rules**: Configurable per-brand & per-process calendars (`365_days`, `daily_except_holidays`, `sundays_and_holidays_off`), day-of-week minimum staffing overrides, and individual weekly-off preferences.
- **Smart Monthly Roster Generation Engine**: Deterministic constraint-prioritized scheduling accounting for operating calendars, approved leaves, comp-offs, public holidays, mandatory vs. preferred weekly offs, multi-brand capacity, and fair workload balance.
- **Conflict Detection & Instant Validation**: Detects brand/process coverage gaps, insufficient staffing, leave conflicts, mandatory weekly-off conflicts, availability conflicts, overlapping responsibilities, and soft preference overrides—with suggested resolutions.
- **5 Stakeholder Roster Views & Inline Editing**: Company-wide, Pod-wise, Brand-wise (with daily coverage matrix), Process-wise, and Employee-wise views, with cell-level manual editing and immediate revalidation.
- **Change Management Workflow**: Simulates an employee becoming unavailable, evaluates whether remaining teammates absorb load or if a coverage gap occurs, ranks backup specialists by pod/skill/capacity score, and approves + revalidates in one click.
- **Analytics & Multi-Format Exports**: Recharts analytics, attendance & brand coverage reports, multi-sheet Excel (`.xlsx`), CSV export, and print-friendly layouts.

---

## Project Structure

```text
smart-roster-system/
├── database/
│   └── schema.sql                  # Normalized 19-table PostgreSQL DDL
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint & Swagger (/docs)
│   │   ├── config.py               # Environment settings
│   │   ├── database.py             # SQLAlchemy engine & session management
│   │   ├── auth/                   # JWT & RBAC dependencies
│   │   ├── models/                 # 19 normalized SQLAlchemy ORM models
│   │   ├── schemas/                # Pydantic v2 validation schemas
│   │   ├── routers/                # Modular REST API routers
│   │   ├── services/
│   │   │   ├── scheduler.py        # Smart Monthly Roster Generator
│   │   │   ├── conflict_detector.py# Constraint validation & conflict explanations
│   │   │   ├── change_manager.py   # Unavailability impact & backup scorer
│   │   │   ├── analytics.py        # Real DB analytics & dashboard aggregations
│   │   │   └── exporter.py         # Multi-sheet Excel (.xlsx) & CSV exports
│   │   └── seed.py                 # Realistic 34-employee, 15-brand seed dataset
│   ├── tests/
│   │   └── test_scheduling_scenarios.py # Automated tests for all 10 scenarios
│   ├── Dockerfile
│   ├── render.yaml
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.js           # Axios client with JWT interceptor
│   │   ├── context/AuthContext.jsx # Auth state & role helpers
│   │   ├── components/             # Layout, Modal, StatusBadge, ConfirmDialog
│   │   └── pages/                  # 9 full operational modules
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vercel.json
│   └── .env.example
├── docker-compose.yml
├── ARCHITECTURE.md
├── DEMO_SCRIPT.md
└── .env.example
```

---

## Local Setup Instructions

### Option 1: Docker Compose (Recommended Full PostgreSQL Stack)
```bash
cd smart-roster-system
docker compose up --build
```
- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs

### Option 2: Manual Local Development

#### 1. Database (PostgreSQL / Supabase or Zero-Config SQLite)
- For PostgreSQL, create database `smart_roster` and run `database/schema.sql`, then set `DATABASE_URL` in `backend/.env`.
- For instant local testing without PostgreSQL installed, leave `DATABASE_URL` default (`sqlite:///./smart_roster.db`)—FastAPI auto-creates all 19 tables and seeds the 34-employee dataset on first boot!

#### 2. Backend (FastAPI)
```bash
cd smart-roster-system/backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Open Swagger API documentation at **http://localhost:8000/docs**.

#### 3. Frontend (React + Vite)
```bash
cd smart-roster-system/frontend
npm install
npm run dev
```
Open the application at **http://localhost:5173**.

#### 4. Run Automated Scheduling Tests (10 Scenarios)
```bash
cd smart-roster-system/backend
pytest tests/ -v
```

### Demo Credentials
| Role | Email | Password |
| :--- | :--- | :--- |
| Operations Manager | `ops@datastraw.io` | `Ops@123` |
| System Admin | `admin@datastraw.io` | `Admin@123` |
| Pod Lead (Alpha) | `podlead@datastraw.io` | `PodLead@123` |

---

## Deployment Instructions (Vercel + Render + Supabase)

1. **Supabase PostgreSQL**:
   - Create a Supabase project, open SQL Editor, and execute `database/schema.sql`.
   - Copy the **Session/Transaction Pooler** PostgreSQL connection string (`postgresql+psycopg2://postgres.<ref>:<password>@...pooler.supabase.com:5432/postgres`).
2. **Render / Railway (Backend)**:
   - Connect your GitHub repo and point root directory to `smart-roster-system/backend` (or deploy using `render.yaml`).
   - Set environment variables: `DATABASE_URL`, `JWT_SECRET_KEY`, `AUTO_SEED=true`, `CORS_ORIGINS=https://your-app.vercel.app`.
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. **Vercel (Frontend)**:
   - Import the repo in Vercel with root directory `smart-roster-system/frontend`.
   - Set `VITE_API_BASE_URL=https://your-render-backend.onrender.com`.
   - `vercel.json` handles SPA client-side routing automatically.

---

## Tell Us How You Think

### 1. How did you model employees, brands, processes, pods, and their relationships?
We normalized the data across 19 PostgreSQL tables. `pods` group `employees` and `brands` under a `pod_leads` mapping. Because an employee can work across multiple brands and handle either *all* processes for a single brand or *specific* processes on a shared brand, we separated `employee_brand_assignments` (brand ownership & `handles_all_processes` flag) from `employee_process_assignments` (`(employee_id, brand_id, process_id)` with `proficiency_level` = `primary` | `secondary` | `backup`). Operating calendars live on `working_rules` (keyed by `(brand_id, process_id)` with brand-level fallback) and `coverage_requirements` (day-of-week or specific-date staffing minimums), keeping client rules decoupled from employee personal schedules (`weekly_offs`, `leave_requests`, `compensatory_offs`, `employee_availability`).

### 2. How does your system generate a roster and determine whether it satisfies the required constraints?
`generate_monthly_roster` runs a deterministic constraint-prioritized pass over each date in the month:
1. Locks hard employee unavailability (`LEAVE`, `COMP_OFF`, `UNAVAILABLE`, mandatory `WEEKLY_OFF`).
2. Evaluates which `(brand, process)` slots are operating on that date using `WorkingRule` + `PublicHoliday` + `CoverageRequirement`.
3. Assigns eligible employees per slot, prioritizing primary proficiency, multi-brand continuity, and fair weekly-off rotation (granting preferred off days or rotating after 6 consecutive workdays whenever surplus staff covers `min_required_staff`).
4. Runs `validate_and_detect_conflicts` across every date and slot to verify hard constraints (zero uncovered operating brands/processes, zero double-booked leaves/mandatory offs, capacity limits) vs. soft preferences, computing an exact slot-level `coverage_score`.

### 3. How did you handle the difference between single-resource brands and brands with multiple employees?
- **Single-resource brands (~80%, 12 of 15 brands)**: One dedicated specialist has `handles_all_processes=True` across all processes of that brand. When that brand operates 365 days without a secondary backup, mandatory client coverage takes precedence over soft weekly-off preferences (emitting a low-severity `PREFERENCE_VIOLATION` alert suggesting a backup). If a backup is assigned (`proficiency_level='backup'`), the scheduler automatically rotates the primary employee's weekly off onto the backup.
- **Multi-employee brands (~20%, 3 of 15 brands)**: Either distinct specialists own separate processes (`Veloce Activewear`) or teammates share a process (`Aura Botanics`, `Kinetix Nutrition`). The scheduler naturally staggers their weekly offs while enforcing per-day `min_employees` floors (such as 2 CS staff on Mon/Tue).

### 4. What happens when an employee manages all processes for a brand but is unavailable on a required working day?
Through the **Change Management Simulator** (or upon leave approval / manual unavailability), the system:
1. Replaces that employee's working entries on `target_date` with `UNAVAILABLE` and immediately runs conflict validation.
2. Flags a critical `BRAND_COVERAGE_GAP` listing every affected process (`CS`, `ACC`, `NDR`, etc.).
3. Scores and ranks all active, available employees using pod affinity (`+40`), process skill match (`+35`), current spare capacity (`+20`), and workload balance.
4. Allows the operations manager to approve a replacement in one click, creating `is_backup_assignment=True` entries, clearing the gap, and revalidating the month.

### 5. How does your system handle conflicting requirements or insufficient staffing?
It **never silently generates an invalid schedule**. Hard employee constraints (`LEAVE`, `COMP_OFF`, `UNAVAILABLE`, mandatory `WEEKLY_OFF`) are never overwritten during generation. If honoring them leaves a brand or process below `min_employees`, the entry stays unfulfilled and `scheduling_conflicts` records an explicit, human-readable alert (`BRAND_COVERAGE_GAP`, `PROCESS_COVERAGE_GAP`, or `INSUFFICIENT_STAFFING`) with concrete backup candidate names. Furthermore, `POST /api/roster/{year}/{month}/publish` blocks publishing (`HTTP 409`) while open hard conflicts remain.

### 6. Which parts of the process did you automate, and which did you leave under human control? Why?
- **Automated**: Full monthly baseline generation, calendar & holiday rule evaluation, fair weekly-off rotation on shared teams, real-time conflict detection, coverage scoring, and ranked backup recommendations.
- **Human-Controlled**: Leave approvals/rejections, manual cell-level shift overrides, selecting which ranked backup covers an absence, and final roster publication. Operational exceptions (e.g., asking an employee to swap pods or overriding a soft off preference) carry real human and client context that an operations manager should explicitly approve.

### 7. If the company doubled its team and brand count, what would you change about your solution?
1. Upgrade the greedy daily pass to an **OR-Tools CP-SAT** constraint solver running asynchronously via **Celery/Redis** background workers so global monthly fairness and cross-pod backup pooling optimize across 100+ employees in seconds.
2. Partition/index `roster_entries` by `(roster_month_id, roster_date)` and paginate the frontend roster matrix by pod/team.
3. Introduce **Pod-level Floater Pools** and shift-pattern templates (Morning/Afternoon/Night shifts) for 24×7 brand coverage.

### 8. If you had one additional week to work on this, what would you improve first?
1. Add **Shift Time Windows & Handover Overlap** (e.g., 9 AM–6 PM vs. 1 PM–10 PM) so incompatibility detection checks exact hour overlaps across multi-brand assignments.
2. Add **WebSocket / Email / Slack Notifications** alerting Pod Leads immediately when a leave approval creates a coverage gap.
3. Add **Scenario Comparison ("Plan A vs Plan B")** before committing a regenerated roster to production.
