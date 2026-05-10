from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import CalendarEvent
from app.schemas import CalendarEventCreate, CalendarEventOut

router = APIRouter(prefix="/api/events", tags=["calendar"])


@router.get("", response_model=list[CalendarEventOut])
async def list_events(session: AsyncSession = Depends(get_session)) -> list[CalendarEvent]:
    result = await session.execute(select(CalendarEvent).order_by(CalendarEvent.start_at))
    return list(result.scalars().all())


@router.post("", response_model=CalendarEventOut)
async def create_event(
    body: CalendarEventCreate,
    session: AsyncSession = Depends(get_session),
) -> CalendarEvent:
    ev = CalendarEvent(
        title=body.title,
        start_at=body.start_at,
        end_at=body.end_at,
        location=body.location,
        notes=body.notes,
    )
    session.add(ev)
    await session.commit()
    await session.refresh(ev)
    return ev


@router.delete("/{event_id}", status_code=204)
async def delete_event(event_id: int, session: AsyncSession = Depends(get_session)) -> None:
    result = await session.execute(select(CalendarEvent).where(CalendarEvent.id == event_id))
    ev = result.scalar_one_or_none()
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found")
    session.delete(ev)
    await session.commit()
