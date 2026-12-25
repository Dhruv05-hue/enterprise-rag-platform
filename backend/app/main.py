
import logging
import time
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.logging_config import setup_logging
from app.core.rate_limiter import limiter
from app.core.redis_client import redis_client

from app.database.session import (
    engine,
    dispose_database_engines,
)

from app.api.routes.organizations import router as organizations_router
from app.api.routes.documents import router as documents_router
from app.api.routes.rag import router as rag_router
from app.api.routes.auth import router as auth_router


# --------------------------------------------------
# LOGGING CONFIGURATION
# --------------------------------------------------

setup_logging()
logger = logging.getLogger(__name__)


# --------------------------------------------------
# DATABASE HEALTH CHECK HELPER
# --------------------------------------------------

def check_database_connection():

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


# --------------------------------------------------
# APPLICATION LIFESPAN
# --------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info(
        "Starting application | environment=%s",
        settings.environment
    )

    try:

        # ------------------------------------------
        # Verify database connection
        # ------------------------------------------

        try:
            await run_in_threadpool(check_database_connection)

            logger.info("Database connection established.")

        except Exception:
            logger.exception(
                "Database connection failed during startup."
            )
            raise

        # ------------------------------------------
        # Verify Redis connection
        # ------------------------------------------

        try:
            await redis_client.ping()

            logger.info("Redis connection established.")

        except Exception:
            logger.exception(
                "Redis connection failed during startup."
            )
            raise

        logger.info("Application startup completed.")

        yield

    finally:

        logger.info("Application shutdown initiated.")

        # ------------------------------------------
        # Close Redis connections
        # ------------------------------------------

        try:
            await redis_client.aclose()

            logger.info("Redis connections closed.")

        except Exception:
            logger.exception(
                "Redis connection cleanup failed during shutdown."
            )

        # ------------------------------------------
        # Dispose SQLAlchemy connection pools
        # ------------------------------------------

        try:
            await run_in_threadpool(dispose_database_engines)

            logger.info(
                "Database connection pools disposed successfully."
            )

        except Exception:
            logger.exception(
                "Database connection cleanup failed during shutdown."
            )

        logger.info("Application shutdown completed.")


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise document intelligence and RAG system",
    debug=settings.debug,
    lifespan=lifespan,
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------
# REQUEST SIZE CONFIGURATION
# --------------------------------------------------

MAX_UPLOAD_REQUEST_SIZE = 11 * 1024 * 1024
MAX_API_REQUEST_SIZE = 1 * 1024 * 1024


# --------------------------------------------------
# SECURITY MIDDLEWARE
# --------------------------------------------------

@app.middleware("http")
async def security_middleware(request: Request, call_next):

    if request.url.path == "/api/v1/documents/upload":
        max_size = MAX_UPLOAD_REQUEST_SIZE
    else:
        max_size = MAX_API_REQUEST_SIZE

    content_length = request.headers.get("content-length")

    if content_length:
        try:
            if int(content_length) > max_size:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body is too large."}
                )

        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length header."}
            )

    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = (
        "strict-origin-when-cross-origin"
    )
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    return response


# --------------------------------------------------
# REQUEST LOGGING MIDDLEWARE
# --------------------------------------------------

@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):

    start_time = time.perf_counter()

    try:
        response = await call_next(request)

    except Exception:
        process_time = time.perf_counter() - start_time

        logger.exception(
            "Request failed | method=%s | path=%s | duration=%.4f seconds",
            request.method,
            request.url.path,
            process_time
        )

        raise

    process_time = time.perf_counter() - start_time

    logger.info(
        "Request completed | method=%s | path=%s | status_code=%s | duration=%.4f seconds",
        request.method,
        request.url.path,
        response.status_code,
        process_time
    )

    return response


# --------------------------------------------------
# RATE LIMITER
# --------------------------------------------------

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


# --------------------------------------------------
# API ROUTERS
# --------------------------------------------------

app.include_router(documents_router, prefix="/api/v1")
app.include_router(rag_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(organizations_router, prefix="/api/v1")


# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": f"{settings.app_name} is running",
        "environment": settings.environment,
        "status": "healthy"
    }


# --------------------------------------------------
# LIVENESS CHECK
# --------------------------------------------------

@app.get("/health/live")
async def liveness_check():

    return {
        "status": "alive"
    }


# --------------------------------------------------
# READINESS CHECK
# --------------------------------------------------

@app.get("/health/ready")
async def readiness_check():

    database_status = "healthy"
    redis_status = "healthy"

    # Check PostgreSQL
    try:
        await run_in_threadpool(check_database_connection)

    except Exception as error:
        database_status = "unavailable"

        logger.warning(
            "Database readiness check failed | error_type=%s",
            type(error).__name__
        )

    # Check Redis
    try:
        await redis_client.ping()

    except Exception as error:
        redis_status = "unavailable"

        logger.warning(
            "Redis readiness check failed | error_type=%s",
            type(error).__name__
        )

    # Determine overall readiness
    if (
        database_status != "healthy"
        or redis_status != "healthy"
    ):

        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "dependencies": {
                    "database": database_status,
                    "redis": redis_status
                }
            }
        )

    return {
        "status": "ready",
        "dependencies": {
            "database": database_status,
            "redis": redis_status
        }
    }


# --------------------------------------------------
# REDIS HEALTH CHECK
# --------------------------------------------------

@app.get("/health/redis")
async def redis_health():

    try:
        await redis_client.ping()

        return {
            "service": "redis",
            "status": "healthy"
        }

    except Exception:

        logger.exception("Redis health check failed.")

        return JSONResponse(
            status_code=503,
            content={
                "service": "redis",
                "status": "unavailable"
            }
        )


# --------------------------------------------------
# VERIFY MIDDLEWARE REGISTRATION
# --------------------------------------------------

logger.info(
    "Registered middleware: %s",
    [middleware.cls.__name__ for middleware in app.user_middleware]
)
