-- =============================================================================
-- Smart Roster Management System - Normalized PostgreSQL Database Schema
-- Compatible with PostgreSQL 15+ and Supabase PostgreSQL
-- =============================================================================

-- 1. Roles
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE, -- 'admin', 'operations_manager', 'pod_lead', 'employee'
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Users (Authentication & RBAC)
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Operational Pods
CREATE TABLE IF NOT EXISTS pods (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    code VARCHAR(20) NOT NULL UNIQUE,
    description TEXT,
    responsibilities TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Employees
CREATE TABLE IF NOT EXISTS employees (
    id SERIAL PRIMARY KEY,
    employee_code VARCHAR(30) NOT NULL UNIQUE,
    user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE SET NULL,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(30),
    designation VARCHAR(100) NOT NULL,
    pod_id INTEGER REFERENCES pods(id) ON DELETE SET NULL,
    is_pod_lead BOOLEAN NOT NULL DEFAULT FALSE,
    preferred_weekly_off VARCHAR(20) DEFAULT 'Sunday', -- Monday..Sunday
    secondary_weekly_off VARCHAR(20),
    weekly_off_pattern VARCHAR(50) NOT NULL DEFAULT '1_day_fixed', -- '1_day_fixed', '1_day_rotational', '2_days_weekend'
    employment_status VARCHAR(30) NOT NULL DEFAULT 'active', -- 'active', 'on_notice', 'inactive'
    max_brands_capacity INTEGER NOT NULL DEFAULT 3,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 5. Pod Leads (maps operational pods to lead employees)
CREATE TABLE IF NOT EXISTS pod_leads (
    id SERIAL PRIMARY KEY,
    pod_id INTEGER NOT NULL UNIQUE REFERENCES pods(id) ON DELETE CASCADE,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 6. Brands (D2C Client Accounts)
CREATE TABLE IF NOT EXISTS brands (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL UNIQUE,
    code VARCHAR(30) NOT NULL UNIQUE,
    category VARCHAR(100),
    pod_id INTEGER REFERENCES pods(id) ON DELETE SET NULL,
    operating_calendar_type VARCHAR(50) NOT NULL DEFAULT '365_days',
    -- '365_days' | 'daily_except_holidays' | 'sundays_and_holidays_off' | 'custom'
    staffing_tier VARCHAR(30) NOT NULL DEFAULT 'single_dedicated',
    -- 'single_dedicated' | 'multi_employee'
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 7. Processes (CS, ACC, Retention, NDR, etc.)
CREATE TABLE IF NOT EXISTS processes (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    code VARCHAR(30) NOT NULL UNIQUE,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 8. Employee <-> Brand Assignments
CREATE TABLE IF NOT EXISTS employee_brand_assignments (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
    is_primary BOOLEAN NOT NULL DEFAULT TRUE,
    handles_all_processes BOOLEAN NOT NULL DEFAULT FALSE,
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (employee_id, brand_id)
);

-- 9. Employee <-> Brand <-> Process Assignments (supports shared & separated processes)
CREATE TABLE IF NOT EXISTS employee_process_assignments (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
    process_id INTEGER NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    proficiency_level VARCHAR(20) NOT NULL DEFAULT 'primary', -- 'primary', 'secondary', 'backup'
    assigned_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (employee_id, brand_id, process_id)
);

-- 10. Working Rules (Brand & Process-level operating calendar rules)
CREATE TABLE IF NOT EXISTS working_rules (
    id SERIAL PRIMARY KEY,
    brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
    process_id INTEGER REFERENCES processes(id) ON DELETE CASCADE, -- NULL means brand-default rule
    rule_type VARCHAR(50) NOT NULL,
    -- '365_days' | 'daily_except_holidays' | 'sundays_and_holidays_off' | 'mon_to_sat' | 'custom'
    operates_sundays BOOLEAN NOT NULL DEFAULT TRUE,
    operates_public_holidays BOOLEAN NOT NULL DEFAULT TRUE,
    active_days_mask VARCHAR(20) NOT NULL DEFAULT '1111111', -- Mon..Sun bitmask
    min_daily_staff INTEGER NOT NULL DEFAULT 1,
    allow_rotational_off BOOLEAN NOT NULL DEFAULT TRUE,
    priority INTEGER NOT NULL DEFAULT 1,
    notes TEXT,
    UNIQUE (brand_id, process_id)
);

-- 11. Coverage Requirements (Day-of-week or specific-date minimum staffing overrides)
CREATE TABLE IF NOT EXISTS coverage_requirements (
    id SERIAL PRIMARY KEY,
    brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
    process_id INTEGER NOT NULL REFERENCES processes(id) ON DELETE CASCADE,
    day_of_week INTEGER CHECK (day_of_week BETWEEN 0 AND 6), -- 0=Monday .. 6=Sunday, NULL=all days
    specific_date DATE, -- optional specific high-volume date override
    min_employees INTEGER NOT NULL DEFAULT 1 CHECK (min_employees >= 0),
    is_mandatory BOOLEAN NOT NULL DEFAULT TRUE,
    notes VARCHAR(255)
);

-- 12. Employee Availability (Date-specific availability overrides or shift capacity)
CREATE TABLE IF NOT EXISTS employee_availability (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    availability_type VARCHAR(40) NOT NULL DEFAULT 'available',
    -- 'available' | 'unavailable' | 'restricted' | 'backup_only'
    reason VARCHAR(255),
    UNIQUE (employee_id, date)
);

-- 13. Weekly Offs (Configured recurring or date-specific weekly offs)
CREATE TABLE IF NOT EXISTS weekly_offs (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6), -- 0=Mon .. 6=Sun
    is_mandatory BOOLEAN NOT NULL DEFAULT FALSE, -- FALSE = preference, TRUE = strict constraint
    effective_from DATE,
    effective_to DATE,
    UNIQUE (employee_id, day_of_week)
);

-- 14. Public Holidays
CREATE TABLE IF NOT EXISTS public_holidays (
    id SERIAL PRIMARY KEY,
    holiday_date DATE NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    holiday_type VARCHAR(50) NOT NULL DEFAULT 'national', -- 'national', 'regional', 'company'
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 15. Leave Requests
CREATE TABLE IF NOT EXISTS leave_requests (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    leave_type VARCHAR(40) NOT NULL DEFAULT 'planned', -- 'planned', 'sick', 'emergency', 'comp_off'
    reason TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending', -- 'pending', 'approved', 'rejected', 'cancelled'
    reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date >= start_date)
);

-- 16. Compensatory Offs
CREATE TABLE IF NOT EXISTS compensatory_offs (
    id SERIAL PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    earned_date DATE NOT NULL, -- Holiday/Sunday worked
    comp_off_date DATE, -- Scheduled/availed comp-off day
    status VARCHAR(30) NOT NULL DEFAULT 'available', -- 'available', 'scheduled', 'used', 'expired'
    reason VARCHAR(255),
    approved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 17. Roster Months (Header record for generated monthly rosters)
CREATE TABLE IF NOT EXISTS roster_months (
    id SERIAL PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    status VARCHAR(30) NOT NULL DEFAULT 'draft', -- 'draft', 'validated', 'published', 'needs_attention'
    generated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP WITH TIME ZONE,
    coverage_score DOUBLE PRECISION DEFAULT 0.0,
    total_conflicts INTEGER DEFAULT 0,
    notes TEXT,
    UNIQUE (year, month)
);

-- 18. Roster Entries (Daily employee schedule + brand/process coverage assignments)
CREATE TABLE IF NOT EXISTS roster_entries (
    id SERIAL PRIMARY KEY,
    roster_month_id INTEGER NOT NULL REFERENCES roster_months(id) ON DELETE CASCADE,
    roster_date DATE NOT NULL,
    employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    brand_id INTEGER REFERENCES brands(id) ON DELETE CASCADE, -- NULL when status is OFF/LEAVE/HOLIDAY
    process_id INTEGER REFERENCES processes(id) ON DELETE CASCADE, -- NULL when status is OFF/LEAVE/HOLIDAY
    entry_status VARCHAR(30) NOT NULL DEFAULT 'WORKING',
    -- 'WORKING' | 'WEEKLY_OFF' | 'PUBLIC_HOLIDAY' | 'LEAVE' | 'COMP_OFF' | 'UNAVAILABLE'
    is_manual_override BOOLEAN NOT NULL DEFAULT FALSE,
    is_backup_assignment BOOLEAN NOT NULL DEFAULT FALSE,
    notes VARCHAR(255),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 19. Scheduling Conflicts
CREATE TABLE IF NOT EXISTS scheduling_conflicts (
    id SERIAL PRIMARY KEY,
    roster_month_id INTEGER NOT NULL REFERENCES roster_months(id) ON DELETE CASCADE,
    conflict_date DATE NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'high', -- 'critical', 'high', 'medium', 'low'
    conflict_type VARCHAR(60) NOT NULL,
    -- 'BRAND_COVERAGE_GAP' | 'PROCESS_COVERAGE_GAP' | 'INSUFFICIENT_STAFFING' |
    -- 'LEAVE_CONFLICT' | 'WEEKLY_OFF_CONFLICT' | 'AVAILABILITY_CONFLICT' |
    -- 'OVERLAPPING_RESPONSIBILITY' | 'PREFERENCE_VIOLATION'
    is_hard_constraint BOOLEAN NOT NULL DEFAULT TRUE,
    brand_id INTEGER REFERENCES brands(id) ON DELETE CASCADE,
    process_id INTEGER REFERENCES processes(id) ON DELETE CASCADE,
    employee_id INTEGER REFERENCES employees(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    suggested_resolution TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'open', -- 'open', 'resolved', 'ignored'
    resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    resolved_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Useful Indexes for fast monthly queries & conflict lookups
CREATE INDEX IF NOT EXISTS idx_employees_pod ON employees(pod_id);
CREATE INDEX IF NOT EXISTS idx_eba_employee ON employee_brand_assignments(employee_id);
CREATE INDEX IF NOT EXISTS idx_eba_brand ON employee_brand_assignments(brand_id);
CREATE INDEX IF NOT EXISTS idx_epa_brand_process ON employee_process_assignments(brand_id, process_id);
CREATE INDEX IF NOT EXISTS idx_leave_dates ON leave_requests(employee_id, start_date, end_date, status);
CREATE INDEX IF NOT EXISTS idx_roster_entries_month_date ON roster_entries(roster_month_id, roster_date);
CREATE INDEX IF NOT EXISTS idx_roster_entries_emp ON roster_entries(roster_month_id, employee_id, roster_date);
CREATE INDEX IF NOT EXISTS idx_roster_entries_brand ON roster_entries(roster_month_id, brand_id, roster_date);
CREATE INDEX IF NOT EXISTS idx_conflicts_month_status ON scheduling_conflicts(roster_month_id, status);
