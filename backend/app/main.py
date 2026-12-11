from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.config import get_settings
from app.db.session import engine
from app.routers.activity import router as activity_router
from app.routers.auth import router as auth_router
from app.routers.chat import router as chat_router
from app.routers.dashboard import router as dashboard_router
from app.routers.docs import router as docs_router
from app.routers.users import router as users_router
from app.security import (
    SecureHeadersMiddleware,
    build_docs_secure_headers,
    build_secure_headers,
    limiter,
)

settings = get_settings()
secure_headers = build_secure_headers(settings)
docs_secure_headers = build_docs_secure_headers(settings)

docs_enabled = settings.enable_api_docs and not settings.is_production


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await engine.dispose()



app = FastAPI(
    title=settings.app_name,
    docs_url="/docs" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Middleware order: last added runs first on the request path.
# 1) Trusted hosts  2) CORS  3) Rate limit  4) Security headers on response
app.add_middleware(
    SecureHeadersMiddleware,
    secure_headers=secure_headers,
    docs_secure_headers=docs_secure_headers,
)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Role", "X-Session-ID"],
    expose_headers=[
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
        "Retry-After",
    ],
    max_age=600,
)
if settings.trusted_host_list:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=[*settings.trusted_host_list, "testserver"],
    )

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(activity_router)
app.include_router(dashboard_router)
app.include_router(docs_router)
app.include_router(chat_router)


@app.middleware("http")
async def limit_request_body_size(request: Request, call_next):
    """Reject oversized bodies early (DoS / upload abuse mitigation)."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > settings.max_request_body_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body too large"},
                )
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length header"},
            )
    return await call_next(request)


@app.get("/health")
@limiter.limit(settings.rate_limit_health)
def health(request: Request, response: Response) -> dict[str, str]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
    }


@app.get("/api/v1/ready")
@limiter.limit(settings.rate_limit_default)
def ready(request: Request, response: Response) -> dict[str, str]:
    return {"status": "ready"}
