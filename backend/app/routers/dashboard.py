from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models.auth import User
from app.services.analytics import get_dashboard_summary

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def dashboard_overview(
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    target_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return get_dashboard_summary(db, year=year, month=month, target_date=target_date)
