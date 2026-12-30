from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.core.config import settings
from app.core.database import SessionLocal, engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application startup and clean database pool disposal on shutdown."""
    yield
    engine.dispose()


_is_prod = settings.APP_ENV.lower().strip() == "production"
_enable_docs = (not _is_prod) if settings.ENABLE_API_DOCS is None else settings.ENABLE_API_DOCS

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Backend API for CREDORA, an explainable alternative credit assessment platform for students and gig workers.",
    debug=settings.DEBUG and not _is_prod,
    docs_url="/docs" if _enable_docs else None,
    redoc_url="/redoc" if _enable_docs else None,
    openapi_url="/openapi.json" if _enable_docs else None,
    lifespan=lifespan,
)

# Enable CORS for frontend integration using explicit allowlist
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID"],
)

# Register centralized exception handlers for domain & assessment errors
register_exception_handlers(app)


@app.get("/", summary="Root Status")
def read_root() -> dict:
    """Root endpoint returning basic service status."""
    return {"message": "CREDORA API is running"}


@app.get("/health", summary="Health Check")
def health_check() -> dict:
    """Lightweight liveness check endpoint (does not run ML inference or DB queries)."""
    return {"status": "healthy"}


@app.get("/ready", summary="Readiness Check")
def readiness_check():
    """Readiness check verifying database connectivity via SELECT 1."""
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception:
        logger.error("Readiness check failed: database connectivity unavailable")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "database": "unavailable"},
        )


# Mount the central API router with configured prefix (default: /api/v1)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
