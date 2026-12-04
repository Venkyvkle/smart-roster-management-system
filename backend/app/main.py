from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    analytics_export,
    auth,
    brands,
    conflicts_changes,
    dashboard,
    employees,
    leaves_holidays,
    pods_processes,
    roster,
    working_rules,
)
from app.seed import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.AUTO_SEED:
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Production Smart Roster Management System for D2C CX & Operations teams. "
        "Supports constraint-based monthly roster generation, conflict detection, "
        "change management with backup scoring, RBAC JWT auth, and Excel/CSV exports."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(employees.router)
app.include_router(brands.router)
app.include_router(pods_processes.router)
app.include_router(working_rules.router)
app.include_router(leaves_holidays.router)
app.include_router(roster.router)
app.include_router(conflicts_changes.router)
app.include_router(analytics_export.router)
