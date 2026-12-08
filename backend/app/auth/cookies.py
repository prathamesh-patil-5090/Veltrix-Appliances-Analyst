from __future__ import annotations

from fastapi import Response

from app.config import Settings, get_settings


def set_refresh_cookie(
    response: Response,
    raw_token: str,
    *,
    settings: Settings | None = None,
) -> None:
    settings = settings or get_settings()
    max_age = settings.refresh_token_expire_days * 24 * 60 * 60
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        secure=settings.refresh_cookie_secure_effective,
        samesite=settings.refresh_cookie_samesite,
        path=settings.refresh_cookie_path,
    )


def clear_refresh_cookie(
    response: Response,
    *,
    settings: Settings | None = None,
) -> None:
    settings = settings or get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=settings.refresh_cookie_secure_effective,
        samesite=settings.refresh_cookie_samesite,
    )
