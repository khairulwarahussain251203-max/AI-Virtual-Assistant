from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UserPreference


async def get_preference_context(session: AsyncSession, limit: int = 12) -> str:
    result = await session.execute(
        select(UserPreference).order_by(UserPreference.updated_at.desc()).limit(limit)
    )
    rows = list(reversed(result.scalars().all()))
    if not rows:
        return ""
    lines = [f"- {p.key}: {p.value}" for p in rows]
    return "Known user context (from past interactions):\n" + "\n".join(lines)


async def add_preference(
    session: AsyncSession,
    key: str,
    value: str,
    source_message: str | None = None,
) -> UserPreference:
    pref = UserPreference(key=key, value=value, source_message=source_message)
    session.add(pref)
    await session.commit()
    await session.refresh(pref)
    return pref
