
from fastapi import FastAPI, Request
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.core.rate_limiter import limiter

from app.api.routes.organizations import router as organizations_router
from app.core.config import settings
from app.api.routes.documents import router as documents_router
from app.api.routes.rag import router as rag_router
from app.api.routes.auth import router as auth_router





app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Enterprise document intelligence and RAG system",
    debug=settings.debug
)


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
