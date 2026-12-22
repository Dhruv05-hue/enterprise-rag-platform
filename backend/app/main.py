
from fastapi import FastAPI, Request
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.rate_limiter import limiter

from app.api.routes.organizations import router as organizations_router
from app.core.config import settings
from app.api.routes.documents import router as documents_router
from app.api.routes.rag import router as rag_router
from app.api.routes.auth import router as auth_router
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from app.core.redis_client import redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Startup: Verify Redis connection
    await redis_client.ping()
    print("Redis connection established.")

    yield

    # Shutdown: Close Redis connections
    await redis_client.aclose()
    print("Redis connection closed.")

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise document intelligence and RAG system",
    debug=settings.debug,
    lifespan=lifespan
)



# Request size limits
MAX_UPLOAD_REQUEST_SIZE = 11 * 1024 * 1024  # 11 MB including multipart overhead
MAX_API_REQUEST_SIZE = 1 * 1024 * 1024      # 1 MB


@app.middleware("http")
async def security_middleware(request: Request, call_next):

    # Step 1: Select the request size limit
    if request.url.path == "/api/v1/documents/upload":
        max_size = MAX_UPLOAD_REQUEST_SIZE
    else:
        max_size = MAX_API_REQUEST_SIZE

    # Step 2: Check Content-Length when provided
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

    # Step 3: Process request
    response = await call_next(request)

    # Step 4: Add security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = (
        "strict-origin-when-cross-origin"
    )
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    return response



# Register rate limiter
app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


# Register API routers
app.include_router(documents_router, prefix="/api/v1")
app.include_router(rag_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(organizations_router, prefix="/api/v1")


@app.get("/")
def home():
    return {
        "message": f"{settings.app_name} is running",
        "environment": settings.environment,
        "status": "healthy"
    }


@app.get("/health/redis")
async def redis_health():

    try:
        await redis_client.ping()

        return {
            "service": "redis",
            "status": "healthy"
        }

    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "service": "redis",
                "status": "unavailable"
            }
        )