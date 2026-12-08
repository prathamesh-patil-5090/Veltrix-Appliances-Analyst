"""HTTP security headers (secure) + request rate limiting (slowapi)."""

from __future__ import annotations

from secure import (
    CacheControl,
    ContentSecurityPolicy,
    CrossOriginOpenerPolicy,
    CrossOriginResourcePolicy,
    PermissionsPolicy,
    ReferrerPolicy,
    Secure,
    Server,
    StrictTransportSecurity,
    XContentTypeOptions,
    XDnsPrefetchControl,
    XFrameOptions,
    XPermittedCrossDomainPolicies,
)
from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.config import Settings, get_settings


def build_limiter(settings: Settings | None = None) -> Limiter:
    """In-memory by default; set RATE_LIMIT_STORAGE_URI=redis://... for production."""
    settings = settings or get_settings()
    return Limiter(
        key_func=get_remote_address,
        default_limits=[settings.rate_limit_default],
        storage_uri=settings.rate_limit_storage_uri,
        headers_enabled=True,
        strategy="fixed-window",
        key_prefix="veltrix",
    )


# Shared limiter instance used by main + routers (SlowAPI requires one object).
limiter = build_limiter()


def build_secure_headers(settings: Settings | None = None) -> Secure:
    """
    Safe defaults for a JSON API consumed by a separate SPA origin.

    Includes HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy,
    COOP, CORP (cross-origin so CORS SPA can read responses), Permissions-Policy,
    and a tight Content-Security-Policy.
    """
    settings = settings or get_settings()

    csp = (
        ContentSecurityPolicy()
        .default_src("'none'")
        .base_uri("'none'")
        .form_action("'none'")
        .frame_ancestors("'none'")
        .object_src("'none'")
    )

    permissions = (
        PermissionsPolicy()
        .geolocation(())
        .microphone(())
        .camera(())
        .payment(())
        .usb(())
    )

    hsts = None
    if settings.security_enable_hsts:
        hsts = (
            StrictTransportSecurity()
            .max_age(settings.security_hsts_max_age)
            .include_subdomains()
            .preload()
        )

    secure_headers = Secure(
        csp=csp,
        hsts=hsts,
        xfo=XFrameOptions().deny(),
        xcto=XContentTypeOptions().nosniff(),
        referrer=ReferrerPolicy().no_referrer(),
        coop=CrossOriginOpenerPolicy().same_origin(),
        corp=CrossOriginResourcePolicy().cross_origin(),
        permissions=permissions,
        server=Server().set(""),
        xdfc=XDnsPrefetchControl().off(),
        xpcdp=XPermittedCrossDomainPolicies().none(),
        cache=CacheControl().no_store().no_cache().must_revalidate(),
    )

    return (
        secure_headers.allowlist_headers()
        .deduplicate_headers()
        .validate_and_normalize_headers()
    )


# Swagger / ReDoc need scripts + styles; API CSP is intentionally default-src 'none'.
_DOCS_PATH_PREFIXES = ("/docs", "/redoc", "/openapi.json")


def _is_docs_path(path: str) -> bool:
    return any(path == p or path.startswith(f"{p}/") for p in _DOCS_PATH_PREFIXES)


def build_docs_secure_headers(settings: Settings | None = None) -> Secure:
    """Relaxed CSP so FastAPI Swagger UI / ReDoc can load CDN assets locally."""
    settings = settings or get_settings()

    csp = (
        ContentSecurityPolicy()
        .default_src("'self'")
        .base_uri("'self'")
        .script_src("'self'", "https://cdn.jsdelivr.net", "'unsafe-inline'")
        .style_src("'self'", "https://cdn.jsdelivr.net", "'unsafe-inline'")
        .img_src("'self'", "data:", "https://fastapi.tiangolo.com")
        .connect_src("'self'")
        .frame_ancestors("'none'")
        .object_src("'none'")
    )

    hsts = None
    if settings.security_enable_hsts:
        hsts = (
            StrictTransportSecurity()
            .max_age(settings.security_hsts_max_age)
            .include_subdomains()
            .preload()
        )

    secure_headers = Secure(
        csp=csp,
        hsts=hsts,
        xfo=XFrameOptions().deny(),
        xcto=XContentTypeOptions().nosniff(),
        referrer=ReferrerPolicy().no_referrer(),
        coop=CrossOriginOpenerPolicy().same_origin(),
        corp=CrossOriginResourcePolicy().cross_origin(),
        server=Server().set(""),
        xdfc=XDnsPrefetchControl().off(),
        xpcdp=XPermittedCrossDomainPolicies().none(),
    )

    return (
        secure_headers.allowlist_headers()
        .deduplicate_headers()
        .validate_and_normalize_headers()
    )


class SecureHeadersMiddleware(BaseHTTPMiddleware):
    """Apply `secure` response headers on every response."""

    def __init__(
        self,
        app: ASGIApp,
        secure_headers: Secure | None = None,
        docs_secure_headers: Secure | None = None,
    ) -> None:
        super().__init__(app)
        self._secure = secure_headers or build_secure_headers()
        self._docs_secure = docs_secure_headers or build_docs_secure_headers()

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        headers = self._docs_secure if _is_docs_path(request.url.path) else self._secure
        await headers.set_headers_async(response)
        return response
