from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import ChatMessage
from app.schemas import ChatMessageOut, ChatRequest, ChatResponse
from app.services.assistant import handle_message

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    session: AsyncSession = Depends(get_session),
) -> ChatResponse:
    reply, intent = await handle_message(session, body.message)
    return ChatResponse(reply=reply, intent=intent)


@router.get("/history", response_model=list[ChatMessageOut])
async def chat_history(
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
) -> list[ChatMessage]:
    result = await session.execute(
        select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(limit)
    )
    rows = list(reversed(result.scalars().all()))
    return rows
