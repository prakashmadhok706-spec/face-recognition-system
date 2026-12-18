"""CoopSync AI FastAPI Application Entrypoint (SIH 2026 - SIH26087)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import ALLOWED_ORIGINS, APP_ENV, validate_runtime_config
from app.core.logging_config import configure_logging, register_middleware_and_handlers
from app.routers.analytics_router import router as analytics_router
from app.routers.attendance_router import router as attendance_router
from app.routers.auth_router import router as auth_router
from app.routers.certificates_router import router as certificates_router
from app.routers.institution_router import router as institution_router
from app.routers.lms_router import router as lms_router
from app.routers.placement_router import router as placement_router
from app.routers.risk_router import router as risk_router
from app.routers.students_router import router as students_router
from app.services.geofence import calculate_haversine_distance  # noqa: F401
from database import init_db

logger = configure_logging()

# Ensure database tables and SQLite integrity pragmas are initialized
init_db()


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    validate_runtime_config()
    logger.info("CoopSync AI backend starting (env=%s)", APP_ENV)
    yield
    logger.info("CoopSync AI backend shutting down cleanly.")


app = FastAPI(
    title="CoopSync AI - Cooperative ERP & Employment Ecosystem",
    description="SIH 2026 Problem Statement SIH26087 Backend API",
    version="1.0.0",
    lifespan=lifespan,
)

register_middleware_and_handlers(app, logger)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
)

for _router in (
    institution_router,
    auth_router,
    students_router,
    attendance_router,
    lms_router,
    certificates_router,
    placement_router,
    analytics_router,
    risk_router,
):
    app.include_router(_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
