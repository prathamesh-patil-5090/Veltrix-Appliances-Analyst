"""Bootstrap the first superuser from BOOTSTRAP_ADMIN_* env vars.

Usage (from backend/ with venv active):
    python -m app.seed
"""

from __future__ import annotations

import asyncio
import sys

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.config import get_settings
from app.db.session import AsyncSessionLocal, engine
from app.models.enums import UserRole
from app.models.user import User


async def seed_admin() -> int:
    settings = get_settings()
    email = (settings.bootstrap_admin_email or "").strip().lower()
    password = settings.bootstrap_admin_password or ""

    if not email or not password:
        print(
            "BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD must be set.",
            file=sys.stderr,
        )
        return 1

    if len(password) < 8:
        print("BOOTSTRAP_ADMIN_PASSWORD must be at least 8 characters.", file=sys.stderr)
        return 1

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == email))
        existing = result.scalar_one_or_none()
        if existing is not None:
            if not existing.is_superuser:
                existing.is_superuser = True
                existing.is_active = True
                await db.commit()
                print(f"Updated existing user to superuser: {email}")
            else:
                print(f"Bootstrap admin already exists: {email}")
            return 0

        user = User(
            email=email,
            full_name=settings.bootstrap_admin_full_name,
            password_hash=hash_password(password),
            default_role=UserRole.LEADERSHIP,
            is_active=True,
            is_superuser=True,
        )
        db.add(user)
        await db.commit()
        print(f"Created bootstrap admin: {email}")
        return 0


async def _main() -> int:
    try:
        return await seed_admin()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
