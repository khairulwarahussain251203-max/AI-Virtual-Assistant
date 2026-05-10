from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import UserPreference
from app.schemas import UserPreferenceOut

router = APIRouter(prefix="/api/preferences", tags=["preferences"])


@router.get("", response_model=list[UserPreferenceOut])
async def list_preferences(session: AsyncSession = Depends(get_session)) -> list[UserPreference]:
    result = await session.execute(select(UserPreference).order_by(UserPreference.updated_at.desc()))
    return list(result.scalars().all())


@router.delete("/{pref_id}", status_code=204)
async def delete_preference(pref_id: int, session: AsyncSession = Depends(get_session)) -> None:
    result = await session.execute(select(UserPreference).where(UserPreference.id == pref_id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Preference not found")
    session.delete(row)
    await session.commit()
