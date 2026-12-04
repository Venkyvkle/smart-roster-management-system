# 3–5 Minute Demo Video Walkthrough Script

**Target Duration:** ~4 minutes  
**Pre-Demo State:** Logged out on `/login`, backend & frontend running with seeded 34-employee, 15-brand dataset.

---

### 1. Introduction & Authentication (0:00 – 0:40)
- **Show:** Login screen (`/login`) highlighting Role-Based Access Control (Admin, Operations Manager, Pod Lead).
- **Action:** Click **Operations Manager** one-click demo login (`ops@datastraw.io`).
- **Narration:** *"This is the DataStraw Smart Roster Management System—a full-stack React + FastAPI + PostgreSQL workforce scheduling engine built for multi-brand D2C operations. All KPIs on this dashboard are computed live from PostgreSQL: 34 employees across 4 operational pods, 15 D2C brands (12 single-resource brands = 80%, and 3 multi-employee brands = 20%), and 4 processes: CS, ACC, Retention, and NDR."*

### 2. Brand Schedules & Working Rules Diversity (0:40 – 1:30)
- **Show:** Navigate to **Brands & Coverage** (`/brands`) and **Working Rules** (`/working-rules`).
- **Highlight:**
  - `GlowTheory Skincare` (Single-dedicated): `CS` & `NDR` run **365 days**, while `ACC` runs **Daily except public holidays**—proving per-process rules inside a single brand.
  - `Verdant Ayurveda`: **Sundays & Public Holidays Off**.
  - `Kinetix Nutrition` (Multi-employee): Shared `CS` team with a mandatory **minimum 2 staff** rule on Mondays & Tuesdays.

### 3. Monthly Roster Generation & Stakeholder Views (1:30 – 2:30)
- **Show:** Navigate to **Roster Workspace** (`/roster`).
- **Action:**
  1. Click **Generate Roster** and point out the live coverage score and conflict summary banner.
  2. Switch across the **5 stakeholder tabs**: `Company-Wide`, `Pod-Wise` (select Pod Alpha), `Brand-Wise` (show the Brand Daily Coverage Matrix `covered/required`), `Process-Wise` (filter by CS), and `Employee-Wise`.
  3. Click any employee cell -> change status to `WORKING` on an approved leave date (e.g., `EMP-024` on the 10th) -> click **Save & Validate Immediately** -> show instant `LEAVE_CONFLICT` detection, then revert it cleanly.

### 4. Conflict Detection & Change Management Demo (2:30 – 3:40)
- **Show:** Navigate to **Conflicts & Changes** (`/conflicts`).
- **Action:**
  1. Click **"Demo: Single-Resource Brand Employee Unavailable"** (selects `EMP-030` who solely manages `CS`, `ACC`, and `NDR` for `LumenSmart Living` on a 365-day calendar).
  2. Show the detected **`BRAND_COVERAGE_GAP`** alert listing all 3 uncovered processes and the ranked **Backup Specialists** scored by pod match, process skills, and spare capacity.
  3. Click **"Approve & Revalidate"** on the top-ranked backup specialist.
  4. Show the conflict automatically resolved and the monthly coverage score restored!

### 5. Leaves, Analytics & Export (3:40 – 4:15)
- **Show:** Briefly open **Leaves & Holidays** (`/leaves-holidays`) and **Analytics & Reports** (`/analytics`).
- **Action:** Click **Export Excel** to download the multi-sheet `.xlsx` workbook (Roster Matrix, Brand Coverage, Attendance Summary) and mention Swagger API docs at `/docs`.
