import csv
import io
from calendar import monthrange
from collections import defaultdict
from datetime import date
from typing import Dict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.models import Brand, Employee, Pod, Process, RosterEntry, RosterMonth
from app.services.analytics import get_full_analytics


def _build_roster_matrix(db: Session, roster: RosterMonth):
    _, num_days = monthrange(roster.year, roster.month)
    all_dates = [date(roster.year, roster.month, d) for d in range(1, num_days + 1)]
    employees = db.query(Employee).filter(Employee.employment_status == "active").order_by(Employee.pod_id, Employee.name).all()
    pods = {p.id: p.name for p in db.query(Pod).all()}
    brands = {b.id: b.code for b in db.query(Brand).all()}
    procs = {p.id: p.code for p in db.query(Process).all()}
    entries = db.query(RosterEntry).filter(RosterEntry.roster_month_id == roster.id).all()

    cell_map: Dict[tuple, list] = defaultdict(list)
    for e in entries:
        cell_map[(e.employee_id, e.roster_date)].append(e)

    headers = ["Emp Code", "Employee Name", "Designation", "Pod"] + [d.strftime("%d %b") for d in all_dates]
    rows = []
    for emp in employees:
        row = [
            emp.employee_code,
            emp.name,
            emp.designation,
            pods.get(emp.pod_id, "-"),
        ]
        for d in all_dates:
            day_entries = cell_map.get((emp.id, d), [])
            if not day_entries:
                row.append("-")
            elif any(x.entry_status == "WORKING" for x in day_entries):
                working_parts = [
                    f"{brands.get(x.brand_id, '')}:{procs.get(x.process_id, '')}"
                    for x in day_entries
                    if x.entry_status == "WORKING" and x.brand_id
                ]
                row.append(" | ".join(working_parts) if working_parts else "WORKING")
            else:
                status_map = {
                    "WEEKLY_OFF": "WO",
                    "PUBLIC_HOLIDAY": "PH",
                    "LEAVE": "LEAVE",
                    "COMP_OFF": "CO",
                    "UNAVAILABLE": "UNAVAIL",
                }
                row.append(status_map.get(day_entries[0].entry_status, day_entries[0].entry_status))
        rows.append(row)

    return headers, rows


def export_roster_csv(db: Session, roster: RosterMonth) -> str:
    headers, rows = _build_roster_matrix(db, roster)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def export_roster_excel(db: Session, roster: RosterMonth) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = f"Roster {roster.year}-{roster.month:02d}"

    headers, rows = _build_roster_matrix(db, roster)
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=10)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    status_fills = {
        "WO": PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid"),
        "PH": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
        "LEAVE": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "CO": PatternFill(start_color="EDE9FE", end_color="EDE9FE", fill_type="solid"),
        "UNAVAIL": PatternFill(start_color="FECACA", end_color="FECACA", fill_type="solid"),
    }

    for r_idx, row in enumerate(rows, start=2):
        ws.append(row)
        for c_idx in range(5, len(row) + 1):
            cell = ws.cell(row=r_idx, column=c_idx)
            val = str(cell.value or "")
            if val in status_fills:
                cell.fill = status_fills[val]
            elif val != "-":
                cell.fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 18
    for c_idx in range(5, len(headers) + 1):
        col_letter = ws.cell(row=1, column=c_idx).column_letter
        ws.column_dimensions[col_letter].width = 14

    # Add second sheet with Brand Coverage & Attendance Summary
    analytics = get_full_analytics(db, roster.year, roster.month)
    ws2 = wb.create_sheet("Brand Coverage")
    ws2.append(["Brand Code", "Brand Name", "Staffing Tier", "Calendar", "Required Slots", "Covered Slots", "Coverage %", "Gap Days"])
    for b in analytics["brand_coverage"]:
        ws2.append([
            b["brand_code"],
            b["brand_name"],
            b["staffing_tier"],
            b["operating_calendar"],
            b["required_slots"],
            b["covered_slots"],
            b["coverage_pct"],
            b["gap_days"],
        ])

    ws3 = wb.create_sheet("Attendance Summary")
    ws3.append(["Code", "Name", "Designation", "Working Days", "Weekly Offs", "Leaves", "Comp-Offs", "Holidays", "Unavailable"])
    for a in analytics["attendance_summary"]:
        ws3.append([
            a["employee_code"],
            a["name"],
            a["designation"],
            a["working_days"],
            a["weekly_offs"],
            a["leaves"],
            a["comp_offs"],
            a["holidays"],
            a["unavailable"],
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()
