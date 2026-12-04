from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import Brand, CoverageRequirement, Process, User, WorkingRule
from app.schemas.common import CoverageRequirementCreate, WorkingRuleCreate

router = APIRouter(prefix="/api", tags=["Working Rules & Coverage"])


@router.get("/working-rules")
def list_working_rules(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    rules = (
        db.query(WorkingRule)
        .options(joinedload(WorkingRule.brand), joinedload(WorkingRule.process))
        .order_by(WorkingRule.brand_id, WorkingRule.id)
        .all()
    )
    return [
        {
            "id": r.id,
            "brand_id": r.brand_id,
            "brand_name": r.brand.name if r.brand else "",
            "brand_code": r.brand.code if r.brand else "",
            "process_id": r.process_id,
            "process_name": r.process.name if r.process else "Brand Default (All)",
            "process_code": r.process.code if r.process else "ALL",
            "rule_type": r.rule_type,
            "operates_sundays": r.operates_sundays,
            "operates_public_holidays": r.operates_public_holidays,
            "active_days_mask": r.active_days_mask,
            "min_daily_staff": r.min_daily_staff,
            "allow_rotational_off": r.allow_rotational_off,
            "notes": r.notes,
        }
        for r in rules
    ]


@router.post("/working-rules", status_code=status.HTTP_201_CREATED)
def upsert_working_rule(
    payload: WorkingRuleCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    existing = (
        db.query(WorkingRule)
        .filter(WorkingRule.brand_id == payload.brand_id, WorkingRule.process_id == payload.process_id)
        .first()
    )
    if existing:
        for k, v in payload.model_dump().items():
            setattr(existing, k, v)
        rule = existing
    else:
        rule = WorkingRule(**payload.model_dump())
        db.add(rule)
    db.commit()
    db.refresh(rule)
    return {"id": rule.id, "status": "saved"}


@router.delete("/working-rules/{rule_id}")
def delete_working_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    rule = db.query(WorkingRule).filter(WorkingRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Working rule not found")
    db.delete(rule)
    db.commit()
    return {"message": "Working rule deleted"}


@router.get("/coverage-requirements")
def list_coverage_requirements(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    reqs = (
        db.query(CoverageRequirement)
        .options(joinedload(CoverageRequirement.brand), joinedload(CoverageRequirement.process))
        .order_by(CoverageRequirement.brand_id)
        .all()
    )
    return [
        {
            "id": c.id,
            "brand_id": c.brand_id,
            "brand_name": c.brand.name if c.brand else "",
            "process_id": c.process_id,
            "process_name": c.process.name if c.process else "",
            "day_of_week": c.day_of_week,
            "specific_date": str(c.specific_date) if c.specific_date else None,
            "min_employees": c.min_employees,
            "is_mandatory": c.is_mandatory,
            "notes": c.notes,
        }
        for c in reqs
    ]


@router.post("/coverage-requirements", status_code=status.HTTP_201_CREATED)
def create_coverage_requirement(
    payload: CoverageRequirementCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if not db.query(Brand).filter(Brand.id == payload.brand_id).first():
        raise HTTPException(status_code=404, detail="Brand not found")
    if not db.query(Process).filter(Process.id == payload.process_id).first():
        raise HTTPException(status_code=404, detail="Process not found")
    cov = CoverageRequirement(**payload.model_dump())
    db.add(cov)
    db.commit()
    db.refresh(cov)
    return {"id": cov.id, "status": "created"}


@router.delete("/coverage-requirements/{req_id}")
def delete_coverage_requirement(
    req_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    cov = db.query(CoverageRequirement).filter(CoverageRequirement.id == req_id).first()
    if not cov:
        raise HTTPException(status_code=404, detail="Coverage requirement not found")
    db.delete(cov)
    db.commit()
    return {"message": "Coverage requirement deleted"}
