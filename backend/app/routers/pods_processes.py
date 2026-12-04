from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth.deps import get_current_user, require_roles
from app.database import get_db
from app.models import Employee, Pod, PodLead, Process, User
from app.schemas.common import PodCreate, PodUpdate, ProcessCreate, ProcessUpdate

router = APIRouter(prefix="/api", tags=["Pods & Processes"])


def _serialize_pod(pod: Pod) -> dict:
    lead_emp = pod.pod_lead.employee if pod.pod_lead else None
    return {
        "id": pod.id,
        "name": pod.name,
        "code": pod.code,
        "description": pod.description,
        "responsibilities": pod.responsibilities,
        "is_active": pod.is_active,
        "pod_lead": {
            "employee_id": lead_emp.id,
            "name": lead_emp.name,
            "employee_code": lead_emp.employee_code,
            "email": lead_emp.email,
        }
        if lead_emp
        else None,
        "employees": [
            {
                "id": e.id,
                "employee_code": e.employee_code,
                "name": e.name,
                "designation": e.designation,
                "employment_status": e.employment_status,
            }
            for e in pod.employees
        ],
        "brands": [
            {
                "id": b.id,
                "name": b.name,
                "code": b.code,
                "staffing_tier": b.staffing_tier,
                "operating_calendar_type": b.operating_calendar_type,
            }
            for b in pod.brands
        ],
    }


@router.get("/pods")
def list_pods(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    pods = (
        db.query(Pod)
        .options(
            joinedload(Pod.employees),
            joinedload(Pod.brands),
            joinedload(Pod.pod_lead).joinedload(PodLead.employee),
        )
        .order_by(Pod.id)
        .all()
    )
    return [_serialize_pod(p) for p in pods]


@router.post("/pods", status_code=status.HTTP_201_CREATED)
def create_pod(
    payload: PodCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if db.query(Pod).filter((Pod.name == payload.name) | (Pod.code == payload.code)).first():
        raise HTTPException(status_code=400, detail="Pod name or code already exists")
    pod = Pod(
        name=payload.name,
        code=payload.code.upper(),
        description=payload.description,
        responsibilities=payload.responsibilities,
        is_active=payload.is_active,
    )
    db.add(pod)
    db.flush()
    if payload.lead_employee_id:
        emp = db.query(Employee).filter(Employee.id == payload.lead_employee_id).first()
        if emp:
            emp.pod_id = pod.id
            emp.is_pod_lead = True
            db.add(PodLead(pod_id=pod.id, employee_id=emp.id))
    db.commit()
    db.refresh(pod)
    return _serialize_pod(pod)


@router.put("/pods/{pod_id}")
def update_pod(
    pod_id: int,
    payload: PodUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    pod = db.query(Pod).filter(Pod.id == pod_id).first()
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    for k, v in payload.model_dump(exclude_unset=True, exclude={"lead_employee_id"}).items():
        setattr(pod, k, v)
    if payload.lead_employee_id is not None:
        existing_pl = db.query(PodLead).filter(PodLead.pod_id == pod_id).first()
        if existing_pl:
            existing_pl.employee_id = payload.lead_employee_id
        else:
            db.add(PodLead(pod_id=pod_id, employee_id=payload.lead_employee_id))
        emp = db.query(Employee).filter(Employee.id == payload.lead_employee_id).first()
        if emp:
            emp.pod_id = pod_id
            emp.is_pod_lead = True
    db.commit()
    return _serialize_pod(pod)


@router.delete("/pods/{pod_id}")
def delete_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    pod = db.query(Pod).filter(Pod.id == pod_id).first()
    if not pod:
        raise HTTPException(status_code=404, detail="Pod not found")
    db.delete(pod)
    db.commit()
    return {"message": f"Pod '{pod.name}' deleted"}


@router.get("/processes")
def list_processes(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    procs = db.query(Process).order_by(Process.id).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "code": p.code,
            "description": p.description,
            "is_active": p.is_active,
        }
        for p in procs
    ]


@router.post("/processes", status_code=status.HTTP_201_CREATED)
def create_process(
    payload: ProcessCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    if db.query(Process).filter((Process.name == payload.name) | (Process.code == payload.code)).first():
        raise HTTPException(status_code=400, detail="Process name or code already exists")
    proc = Process(
        name=payload.name,
        code=payload.code.upper(),
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(proc)
    db.commit()
    db.refresh(proc)
    return proc


@router.put("/processes/{process_id}")
def update_process(
    process_id: int,
    payload: ProcessUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    proc = db.query(Process).filter(Process.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(proc, k, v)
    db.commit()
    db.refresh(proc)
    return proc


@router.delete("/processes/{process_id}")
def delete_process(
    process_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(["admin", "operations_manager"])),
):
    proc = db.query(Process).filter(Process.id == process_id).first()
    if not proc:
        raise HTTPException(status_code=404, detail="Process not found")
    db.delete(proc)
    db.commit()
    return {"message": f"Process '{proc.name}' deleted"}
