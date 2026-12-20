"""FastAPI application entrypoint for the HR Recruitment Copilot backend."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings, validate_production_security
from app.database import SessionLocal, init_db
from app.routers import (
    analytics,
    auth,
    employees,
    interviews,
    jobs,
    leaves,
    letters,
    onboarding,
    policies,
    scheduling,
    screening,
    settings as settings_router,
)
from app.schemas import HealthOut
from app.services.retention import retention_daily_loop

APP_VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables, seed default users, and run daily retention loop."""
    validate_production_security()
    init_db()
    from app.routers.auth import seed_default_users

    with SessionLocal() as db:
        seed_default_users(db)

    retention_task = asyncio.create_task(retention_daily_loop())
    try:
        yield
    finally:
        retention_task.cancel()


app = FastAPI(
    title=settings.APP_NAME,
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(auth.router, prefix=settings.API_PREFIX)
app.include_router(jobs.router, prefix=settings.API_PREFIX)
app.include_router(screening.router, prefix=settings.API_PREFIX)
app.include_router(interviews.router, prefix=settings.API_PREFIX)
app.include_router(scheduling.router, prefix=settings.API_PREFIX)
app.include_router(letters.router, prefix=settings.API_PREFIX)
app.include_router(policies.router, prefix=settings.API_PREFIX)
app.include_router(onboarding.router, prefix=settings.API_PREFIX)
app.include_router(analytics.router, prefix=settings.API_PREFIX)
app.include_router(employees.router, prefix=settings.API_PREFIX)
app.include_router(leaves.router, prefix=settings.API_PREFIX)
app.include_router(settings_router.router, prefix=settings.API_PREFIX)


@app.get("/api/health", response_model=HealthOut, tags=["health"])
@app.get("/health", response_model=HealthOut, tags=["health"])
def health() -> HealthOut:
    """Liveness probe used by the frontend and docker-compose."""
    return HealthOut(status="ok", app=settings.APP_NAME, version=APP_VERSION)


FRONTEND_DIST_DIR = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()

if (FRONTEND_DIST_DIR / "index.html").is_file():
    if (FRONTEND_DIST_DIR / "assets").is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")),
            name="frontend-assets",
        )

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        if full_path:
            candidate = (FRONTEND_DIST_DIR / full_path).resolve()
            if candidate.is_relative_to(FRONTEND_DIST_DIR) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
