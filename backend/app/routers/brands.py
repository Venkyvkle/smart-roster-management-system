from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import (
    Brand,
    CoverageRequirement,
    Employee,
    EmployeeBrandAssignment,
    EmployeeProcessAssignment,
    Process,
    User,
    WorkingRule,
)
from app.schemas.common import BrandAssignmentUpdate, BrandCreate, BrandUpdate

router = APIRouter(prefix="/api/brands", tags=["Brands"])


def _serialize_brand(brand: Brand, emps_by_id: dict, procs_by_id: dict) -> dict:
    assigned_employees = {}
    for ba in brand.employee_assignments:
        emp = emps_by_id.get(ba.employee_id)
        if not emp:
            continue
        assigned_employees[ba.employee_id] = {
            "employee_id": ba.employee_id,
            "employee_code": emp.employee_code,
            "name": emp.name,
            "designation": emp.designation,
            "is_primary": ba.is_primary,
            "handles_all_processes": ba.handles_all_processes,
            "processes": [],
        }

    for pa in brand.process_assignments:
        proc = procs_by_id.get(pa.process_id)
        if pa.employee_id not in assigned_employees:
            emp = emps_by_id.get(pa.employee_id)
            if not emp:
                continue
            assigned_employees[pa.employee_id] = {
                "employee_id": pa.employee_id,
                "employee_code": emp.employee_code,
                "name": emp.name,
                "designation": emp.designation,
                "is_primary": True,
                "handles_all_processes": False,
                "processes": [],
            }
        assigned_employees[pa.employee_id]["processes"].append(
            {
                "process_id": pa.process_id,
                "process_name": proc.name if proc else "",
                "process_code": proc.code if proc else "",
                "proficiency_level": pa.proficiency_level,
            }
        )

    rules = []
    for r in brand.working_rules:
        proc = procs_by_id.get(r.process_id) if r.process_id else None
        rules.append(
            {
                "id": r.id,
                "process_id": r.process_id,
                "process_name": proc.name if proc else "All Processes",
                "process_code": proc.code if proc else "ALL",
                "rule_type": r.rule_type,
                "operates_sundays": r.operates_sundays,
                "operates_public_holidays": r.operates_public_holidays,
                "active_days_mask": r.active_days_mask,
                "min_daily_staff": r.min_daily_staff,
                "allow_rotational_off": r.allow_rotational_off,
            }
        )

    covs = []
    for c in brand.coverage_requirements:
        proc = procs_by_id.get(c.process_id)
        covs.append(
            {
                "id": c.id,
                "process_id": c.process_id,
                "process_code": proc.code if proc else "",
                "day_of_week": c.day_of_week,
                "specific_date": str(c.specific_date) if c.specific_date else None,
                "min_employees": c.min_employees,
                "is_mandatory": c.is_mandatory,
                "notes": c.notes,
            }
        )

    return {
        "id": brand.id,
        "name": brand.name,
        "code": brand.code,
        "category": brand.category,
        "pod_id": brand.pod_id,
        "pod_name": brand.pod.name if brand.pod else None,
        "operating_calendar_type": brand.operating_calendar_type,
        "staffing_tier": brand.staffing_tier,
        "is_active": brand.is_active,
        "notes": brand.notes,
        "assigned_employees": list(assigned_employees.values()),
        "working_rules": rules,
        "coverage_requirements": covs,
    }


@router.get("")
def list_brands(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    brands = (
        db.query(Brand)
        .options(
            joinedload(Brand.pod),
            joinedload(Brand.employee_assignments),
            joinedload(Brand.process_assignments),
            joinedload(Brand.working_rules),
            joinedload(Brand.coverage_requirements),
        )
        .order_by(Brand.id)
        .all()
    )
    emps_by_id = {e.id: e for e in db.query(Employee).all()}
    procs_by_id = {p.id: p for p in db.query(Process).all()}
    return [_serialize_brand(b, emps_by_id, procs_by_id) for b in brands]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_brand(
    payload: BrandCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if db.query(Brand).filter((Brand.name == payload.name) | (Brand.code == payload.code)).first():
        raise HTTPException(status_code=400, detail="Brand name or code already exists")

    brand = Brand(
        name=payload.name,
        code=payload.code.upper(),
        category=payload.category,
        pod_id=payload.pod_id,
        operating_calendar_type=payload.operating_calendar_type,
        staffing_tier=payload.staffing_tier,
        is_active=payload.is_active,
        notes=payload.notes,
    )
    db.add(brand)
    db.flush()

    for pr in payload.process_rules:
        db.add(
            WorkingRule(
                brand_id=brand.id,
                process_id=pr.process_id,
                rule_type=pr.rule_type,
                operates_sundays=pr.operates_sundays,
                operates_public_holidays=pr.operates_public_holidays,
                active_days_mask=pr.active_days_mask,
                min_daily_staff=pr.min_daily_staff,
                allow_rotational_off=pr.allow_rotational_off,
            )
        )
        for emp_id in pr.employee_ids:
            if not db.query(EmployeeBrandAssignment).filter_by(employee_id=emp_id, brand_id=brand.id).first():
                db.add(
                    EmployeeBrandAssignment(
                        employee_id=emp_id,
                        brand_id=brand.id,
                        is_primary=True,
                        handles_all_processes=(payload.staffing_tier == "single_dedicated"),
                    )
                )
            if not db.query(EmployeeProcessAssignment).filter_by(employee_id=emp_id, brand_id=brand.id, process_id=pr.process_id).first():
                db.add(
                    EmployeeProcessAssignment(
                        employee_id=emp_id,
                        brand_id=brand.id,
                        process_id=pr.process_id,
                        proficiency_level="primary",
                    )
                )

    db.commit()
    return get_brand(brand.id, db=db, _user=_user)


@router.get("/{brand_id}")
def get_brand(brand_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    brand = (
        db.query(Brand)
        .options(
            joinedload(Brand.pod),
            joinedload(Brand.employee_assignments),
            joinedload(Brand.process_assignments),
            joinedload(Brand.working_rules),
            joinedload(Brand.coverage_requirements),
        )
        .filter(Brand.id == brand_id)
        .first()
    )
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    emps_by_id = {e.id: e for e in db.query(Employee).all()}
    procs_by_id = {p.id: p for p in db.query(Process).all()}
    return _serialize_brand(brand, emps_by_id, procs_by_id)


@router.put("/{brand_id}")
def update_brand(
    brand_id: int,
    payload: BrandUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(brand, k, v)
    db.commit()
    return get_brand(brand.id, db=db, _user=_user)


@router.put("/{brand_id}/assignments")
def update_brand_assignments(
    brand_id: int,
    assignments: List[BrandAssignmentUpdate],
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager", "pod_lead"])),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")

    db.query(EmployeeProcessAssignment).filter(EmployeeProcessAssignment.brand_id == brand_id).delete(synchronize_session=False)
    db.query(EmployeeBrandAssignment).filter(EmployeeBrandAssignment.brand_id == brand_id).delete(synchronize_session=False)

    for a in assignments:
        db.add(
            EmployeeBrandAssignment(
                employee_id=a.employee_id,
                brand_id=brand_id,
                is_primary=a.is_primary,
                handles_all_processes=a.handles_all_processes,
            )
        )
        for pid in a.process_ids:
            db.add(
                EmployeeProcessAssignment(
                    employee_id=a.employee_id,
                    brand_id=brand_id,
                    process_id=pid,
                    proficiency_level="primary" if a.is_primary else "backup",
                )
            )
    db.commit()
    return get_brand(brand_id, db=db, _user=_user)


@router.delete("/{brand_id}")
def delete_brand(
    brand_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    brand = db.query(Brand).filter(Brand.id == brand_id).first()
    if not brand:
        raise HTTPException(status_code=404, detail="Brand not found")
    db.delete(brand)
    db.commit()
    return {"message": f"Brand '{brand.name}' deleted"}
