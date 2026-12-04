from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user
from app.database import get_db
from app.models import RosterMonth, User
from app.services.analytics import get_full_analytics
from app.services.exporter import export_roster_csv, export_roster_excel

router = APIRouter(prefix="/api", tags=["Analytics & Export"])


@router.get("/analytics")
def analytics_report(
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return get_full_analytics(db, year=year, month=month)


@router.get("/export/{year}/{month}/csv")
def download_csv(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    roster = db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found for specified month")
    csv_data = export_roster_csv(db, roster)
    filename = f"smart_roster_{year}_{month:02d}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/{year}/{month}/excel")
def download_excel(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    roster = db.query(RosterMonth).filter(RosterMonth.year == year, RosterMonth.month == month).first()
    if not roster:
        raise HTTPException(status_code=404, detail="Roster not found for specified month")
    xlsx_bytes = export_roster_excel(db, roster)
    filename = f"smart_roster_{year}_{month:02d}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
