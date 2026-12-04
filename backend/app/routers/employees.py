from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import (
    Brand,
    Employee,
    EmployeeAvailability,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    Pod,
    PodLead,
    Process,
    User,
    WeeklyOff,
)
from app.schemas.common import AvailabilityCreate, EmployeeCreate, EmployeeUpdate

router = APIRouter(prefix="/api/employees", tags=["Employees"])


def _serialize_employee(emp: Employee, pod_leads_by_pod: dict, brands_by_id: dict, procs_by_id: dict) -> dict:
    pod_lead_entry = pod_leads_by_pod.get(emp.pod_id)
    pod_lead_name = pod_lead_entry.employee.name if pod_lead_entry and pod_lead_entry.employee else None

    brand_map = {}
    for ba in emp.brand_assignments:
        b = brands_by_id.get(ba.brand_id)
        brand_map[ba.brand_id] = {
            "brand_id": ba.brand_id,
            "brand_name": b.name if b else f"Brand {ba.brand_id}",
            "brand_code": b.code if b else "",
            "is_primary": ba.is_primary,
            "handles_all_processes": ba.handles_all_processes,
            "processes": [],
        }
    for pa in emp.process_assignments:
        p = procs_by_id.get(pa.process_id)
        if pa.brand_id not in brand_map:
            b = brands_by_id.get(pa.brand_id)
            brand_map[pa.brand_id] = {
                "brand_id": pa.brand_id,
                "brand_name": b.name if b else f"Brand {pa.brand_id}",
                "brand_code": b.code if b else "",
                "is_primary": True,
                "handles_all_processes": False,
                "processes": [],
            }
        brand_map[pa.brand_id]["processes"].append(
            {
                "process_id": pa.process_id,
                "process_name": p.name if p else f"Process {pa.process_id}",
                "process_code": p.code if p else "",
                "proficiency_level": pa.proficiency_level,
            }
        )

    return {
        "id": emp.id,
        "employee_code": emp.employee_code,
        "name": emp.name,
        "email": emp.email,
        "phone": emp.phone,
        "designation": emp.designation,
        "pod_id": emp.pod_id,
        "pod_name": emp.pod.name if emp.pod else None,
        "pod_lead_name": pod_lead_name,
        "is_pod_lead": emp.is_pod_lead,
        "preferred_weekly_off": emp.preferred_weekly_off,
        "secondary_weekly_off": emp.secondary_weekly_off,
        "weekly_off_pattern": emp.weekly_off_pattern,
        "employment_status": emp.employment_status,
        "max_brands_capacity": emp.max_brands_capacity,
        "notes": emp.notes,
        "mandatory_weekly_off_days": [w.day_of_week for w in emp.weekly_offs if w.is_mandatory],
        "assignments": list(brand_map.values()),
        "availability_overrides": [
            {
                "id": a.id,
                "date": str(a.date),
                "is_available": a.is_available,
                "availability_type": a.availability_type,
                "reason": a.reason,
            }
            for a in emp.availability_records
        ],
    }


@router.get("")
def list_employees(
    pod_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Employee).options(
        joinedload(Employee.pod),
        joinedload(Employee.brand_assignments),
        joinedload(Employee.process_assignments),
        joinedload(Employee.weekly_offs),
        joinedload(Employee.availability_records),
    )
    if pod_id:
        q = q.filter(Employee.pod_id == pod_id)
    if status_filter:
        q = q.filter(Employee.employment_status == status_filter)
    employees = q.order_by(Employee.employee_code).all()

    if search:
        s = search.lower()
        employees = [
            e
            for e in employees
            if s in e.name.lower() or s in e.employee_code.lower() or s in e.email.lower() or s in e.designation.lower()
        ]

    pod_leads = {
        pl.pod_id: pl
        for pl in db.query(PodLead).options(joinedload(PodLead.employee)).all()
    }
    brands_by_id = {b.id: b for b in db.query(Brand).all()}
    procs_by_id = {p.id: p for p in db.query(Process).all()}

    return [_serialize_employee(e, pod_leads, brands_by_id, procs_by_id) for e in employees]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if db.query(Employee).filter(Employee.employee_code == payload.employee_code).first():
        raise HTTPException(status_code=400, detail="Employee code already exists")
    if db.query(Employee).filter(Employee.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Employee email already exists")

    emp = Employee(
        employee_code=payload.employee_code,
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        designation=payload.designation,
        pod_id=payload.pod_id,
        is_pod_lead=payload.is_pod_lead,
        preferred_weekly_off=payload.preferred_weekly_off,
        secondary_weekly_off=payload.secondary_weekly_off,
        weekly_off_pattern=payload.weekly_off_pattern,
        employment_status=payload.employment_status,
        max_brands_capacity=payload.max_brands_capacity,
        notes=payload.notes,
    )
    db.add(emp)
    db.flush()

    if payload.is_pod_lead and payload.pod_id:
        existing_pl = db.query(PodLead).filter(PodLead.pod_id == payload.pod_id).first()
        if existing_pl:
            existing_pl.employee_id = emp.id
        else:
            db.add(PodLead(pod_id=payload.pod_id, employee_id=emp.id))

    for d_idx in payload.mandatory_weekly_off_days:
        db.add(WeeklyOff(employee_id=emp.id, day_of_week=d_idx, is_mandatory=True))

    for assign in payload.assignments:
        db.add(
            EmployeeBrandAssignment(
                employee_id=emp.id,
                brand_id=assign.brand_id,
                is_primary=assign.is_primary,
                handles_all_processes=assign.handles_all_processes,
            )
        )
        for pid in assign.process_ids:
            db.add(
                EmployeeProcessAssignment(
                    employee_id=emp.id,
                    brand_id=assign.brand_id,
                    process_id=pid,
                    proficiency_level="primary" if assign.is_primary else "backup",
                )
            )

    db.commit()
    return get_employee(emp.id, db=db, _user=_user)


@router.get("/{employee_id}")
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    emp = (
        db.query(Employee)
        .options(
            joinedload(Employee.pod),
            joinedload(Employee.brand_assignments),
            joinedload(Employee.process_assignments),
            joinedload(Employee.weekly_offs),
            joinedload(Employee.availability_records),
        )
        .filter(Employee.id == employee_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    pod_leads = {pl.pod_id: pl for pl in db.query(PodLead).options(joinedload(PodLead.employee)).all()}
    brands_by_id = {b.id: b for b in db.query(Brand).all()}
    procs_by_id = {p.id: p for p in db.query(Process).all()}
    return _serialize_employee(emp, pod_leads, brands_by_id, procs_by_id)


@router.put("/{employee_id}")
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    update_fields = payload.model_dump(exclude_unset=True, exclude={"assignments", "mandatory_weekly_off_days"})
    for field, val in update_fields.items():
        setattr(emp, field, val)

    if payload.mandatory_weekly_off_days is not None:
        db.query(WeeklyOff).filter(WeeklyOff.employee_id == emp.id).delete(synchronize_session=False)
        for d_idx in payload.mandatory_weekly_off_days:
            db.add(WeeklyOff(employee_id=emp.id, day_of_week=d_idx, is_mandatory=True))

    if payload.assignments is not None:
        db.query(EmployeeProcessAssignment).filter(EmployeeProcessAssignment.employee_id == emp.id).delete(synchronize_session=False)
        db.query(EmployeeBrandAssignment).filter(EmployeeBrandAssignment.employee_id == emp.id).delete(synchronize_session=False)
        for assign in payload.assignments:
            db.add(
                EmployeeBrandAssignment(
                    employee_id=emp.id,
                    brand_id=assign.brand_id,
                    is_primary=assign.is_primary,
                    handles_all_processes=assign.handles_all_processes,
                )
            )
            for pid in assign.process_ids:
                db.add(
                    EmployeeProcessAssignment(
                        employee_id=emp.id,
                        brand_id=assign.brand_id,
                        process_id=pid,
                        proficiency_level="primary" if assign.is_primary else "backup",
                    )
                )

    db.commit()
    return get_employee(emp.id, db=db, _user=_user)


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    db.delete(emp)
    db.commit()
    return {"message": f"Employee {emp.employee_code} deleted"}


@router.post("/{employee_id}/availability")
def set_employee_availability(
    employee_id: int,
    payload: AvailabilityCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    existing = (
        db.query(EmployeeAvailability)
        .filter(EmployeeAvailability.employee_id == employee_id, EmployeeAvailability.date == payload.date)
        .first()
    )
    if existing:
        existing.is_available = payload.is_available
        existing.availability_type = payload.availability_type
        existing.reason = payload.reason
    else:
        db.add(
            EmployeeAvailability(
                employee_id=employee_id,
                date=payload.date,
                is_available=payload.is_available,
                availability_type=payload.availability_type,
                reason=payload.reason,
            )
        )
    db.commit()
    return {"status": "saved", "employee_id": employee_id, "date": str(payload.date)}
