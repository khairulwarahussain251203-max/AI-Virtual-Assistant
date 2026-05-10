from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Reminder
from app.schemas import ReminderCreate, ReminderOut

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


@router.get("", response_model=list[ReminderOut])
async def list_reminders(session: AsyncSession = Depends(get_session)) -> list[Reminder]:
    result = await session.execute(select(Reminder).order_by(Reminder.due_at))
    return list(result.scalars().all())


@router.post("", response_model=ReminderOut)
async def create_reminder(
    body: ReminderCreate,
    session: AsyncSession = Depends(get_session),
) -> Reminder:
    r = Reminder(title=body.title, due_at=body.due_at)
    session.add(r)
    await session.commit()
    await session.refresh(r)
    return r


@router.patch("/{reminder_id}/complete", response_model=ReminderOut)
async def complete_reminder(
    reminder_id: int,
    session: AsyncSession = Depends(get_session),
) -> Reminder:
    result = await session.execute(select(Reminder).where(Reminder.id == reminder_id))
    r = result.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Reminder not found")
    r.completed = True
    await session.commit()
    await session.refresh(r)
    return r


@router.delete("/{reminder_id}", status_code=204)
async def delete_reminder(reminder_id: int, session: AsyncSession = Depends(get_session)) -> None:
    result = await session.execute(select(Reminder).where(Reminder.id == reminder_id))
    r = result.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Reminder not found")
    session.delete(r)
    await session.commit()
