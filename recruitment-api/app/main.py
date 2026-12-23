import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.api import api_router
from app.core.config import settings
from app.database.base_model import Base
from app.database.session import engine
from app.middleware.rate_limit_middleware import RateLimitMiddleware

# Import models so SQLAlchemy can detect and create the tables during lifespan startup
from app.models.agent_audit_log import AgentAuditLog
from app.models.application import Application
from app.models.company import Company
from app.models.job import Job
from app.models.user import User

# Setup standard logging configuration
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("recruitment_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles application startup and shutdown events.
    Creates database tables automatically when the server starts.
    """
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# --- MIDDLEWARE STACK ---

# 1. Rate Limiting: Protects the API from brute-force and spam (30 requests per minute)
app.add_middleware(RateLimitMiddleware, requests_limit=30, window_seconds=60)


# 2. Request Correlation & Logging: Propagates X-Request-ID and logs latency_ms
@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time_ms = (time.perf_counter() - start_time) * 1000
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "RequestID: %s | Method: %s | Path: %s | Status: %s | Duration: %.2fms",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        process_time_ms,
    )
    return response


# 3. CORS: Configures Cross-Origin Resource Sharing
cors_origins = (
    [str(origin) for origin in settings.BACKEND_CORS_ORIGINS]
    if settings.BACKEND_CORS_ORIGINS
    else ["*"]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- ROUTER INCLUSION ---

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Health Check"])
def root():
    """Basic health check endpoint to verify that the API is operational."""
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "version": "1.0.0",
    }