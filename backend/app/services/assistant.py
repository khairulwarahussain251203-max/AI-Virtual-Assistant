from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.datetime_utils import ensure_utc
from app.models import CalendarEvent, ChatMessage, Reminder, UserPreference
from app.services import llm_client, personalization
from app.services.nlp_intent import Intent, ParsedAction, parse_user_message


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _start_of_day_utc(dt: datetime) -> datetime:
    d = dt.astimezone(timezone.utc).date()
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def _end_of_day_utc(dt: datetime) -> datetime:
    return _start_of_day_utc(dt) + timedelta(days=1)


HELP_TEXT = """I can help you with:
• **Reminders** — e.g. "Remind me to submit the report tomorrow at 5pm" or "List my reminders"
• **Calendar** — e.g. "Schedule team sync on Friday at 10am" or "What's on my schedule today?"
• **Preferences** — e.g. "Remember that I prefer morning meetings" (I use this to personalize answers when an AI model is configured)

Set `LLM_API_KEY` in `backend/.env` for open-ended questions; otherwise I still handle structured tasks offline."""


async def _save_chat(session: AsyncSession, role: str, content: str, intent: str | None) -> None:
    session.add(ChatMessage(role=role, content=content, intent=intent))
    await session.commit()


async def _recent_history(session: AsyncSession, limit: int = 20) -> list[dict[str, str]]:
    result = await session.execute(
        select(ChatMessage).order_by(ChatMessage.created_at.desc()).limit(limit)
    )
    rows = list(reversed(result.scalars().all()))
    return [{"role": m.role, "content": m.content} for m in rows]


async def handle_message(session: AsyncSession, user_text: str) -> tuple[str, str | None]:
    parsed = parse_user_message(user_text)
    intent_name = parsed.intent.value if isinstance(parsed.intent, Intent) else str(parsed.intent)
    reply: str
    final_intent: str | None = intent_name

    try:
        if parsed.intent == Intent.ADD_REMINDER:
            reply, final_intent = await _handle_add_reminder(session, parsed, user_text)
        elif parsed.intent == Intent.LIST_REMINDERS:
            reply = await _format_reminders(session, upcoming_only=False)
        elif parsed.intent == Intent.COMPLETE_REMINDER:
            reply = await _handle_complete_reminder(session, parsed, user_text)
        elif parsed.intent == Intent.ADD_EVENT:
            reply, final_intent = await _handle_add_event(session, parsed, user_text)
        elif parsed.intent == Intent.LIST_EVENTS:
            reply = await _format_events(session, limit=20)
        elif parsed.intent == Intent.AGENDA:
            reply = await _format_agenda(session)
        elif parsed.intent == Intent.SAVE_PREFERENCE:
            reply = await _handle_preference(session, parsed, user_text)
        elif parsed.intent == Intent.HELP:
            reply = HELP_TEXT
        else:
            reply, final_intent = await _handle_general(session, user_text, intent_name)
    except Exception as exc:  # noqa: BLE001
        reply = f"I ran into an issue: {exc}. Try rephrasing or check the server logs."
        final_intent = "error"

    await _save_chat(session, "user", user_text, intent_name)
    await _save_chat(session, "assistant", reply, final_intent)
    return reply, final_intent


async def _handle_add_reminder(
    session: AsyncSession, parsed: ParsedAction, user_text: str
) -> tuple[str, str | None]:
    if "title" not in parsed.payload or "due_at" not in parsed.payload:
        return (
            "I could not parse a clear title and time. Try: **Remind me to [task] at [date/time]**.",
            Intent.ADD_REMINDER.value,
        )
    r = Reminder(title=parsed.payload["title"], due_at=parsed.payload["due_at"])
    session.add(r)
    await session.commit()
    await session.refresh(r)
    due = ensure_utc(r.due_at).strftime("%Y-%m-%d %H:%M UTC")
    return f"Reminder **#{r.id}** set: \"{r.title}\" due **{due}**.", Intent.ADD_REMINDER.value


async def _handle_complete_reminder(
    session: AsyncSession, parsed: ParsedAction, user_text: str
) -> str:
    rid = parsed.payload.get("reminder_id")
    if rid is None:
        return "Which reminder? Say e.g. **Mark reminder 3 as done**."
    result = await session.execute(select(Reminder).where(Reminder.id == rid))
    r = result.scalar_one_or_none()
    if not r:
        return f"No reminder with id **{rid}**."
    r.completed = True
    await session.commit()
    return f"Marked reminder **#{rid}** ({r.title}) as done."


async def _handle_add_event(
    session: AsyncSession, parsed: ParsedAction, user_text: str
) -> tuple[str, str | None]:
    if "title" not in parsed.payload:
        return (
            "Try: **Schedule [title] on [date/time]** (optionally **until [end]**).",
            Intent.ADD_EVENT.value,
        )
    ev = CalendarEvent(
        title=parsed.payload["title"],
        start_at=parsed.payload["start_at"],
        end_at=parsed.payload.get("end_at"),
        location=parsed.payload.get("location"),
        notes=parsed.payload.get("notes"),
    )
    session.add(ev)
    await session.commit()
    await session.refresh(ev)
    st = ensure_utc(ev.start_at).strftime("%Y-%m-%d %H:%M UTC")
    return f"Event **#{ev.id}** created: **{ev.title}** starting **{st}**.", Intent.ADD_EVENT.value


async def _handle_preference(session: AsyncSession, parsed: ParsedAction, user_text: str) -> str:
    pk = parsed.payload.get("pref_key")
    pv = parsed.payload.get("pref_value")
    if not pk or not pv:
        return "Tell me something to remember, e.g. **Remember that I prefer concise answers**."
    key = "display_name" if pk == "display_name" else "preference"
    await personalization.add_preference(session, key, pv, source_message=user_text)
    return f"Got it — I'll keep in mind: **{pv}**"


async def _format_reminders(session: AsyncSession, upcoming_only: bool = True) -> str:
    q = select(Reminder).where(Reminder.completed == False)  # noqa: E712
    if upcoming_only:
        q = q.where(Reminder.due_at >= _utc_now() - timedelta(days=1))
    q = q.order_by(Reminder.due_at)
    result = await session.execute(q)
    rows = result.scalars().all()
    if not rows:
        return "No active reminders."
    lines = []
    for r in rows:
        due = ensure_utc(r.due_at).strftime("%Y-%m-%d %H:%M UTC")
        status = "done" if r.completed else "open"
        lines.append(f"- **#{r.id}** {r.title} — {due} ({status})")
    return "Your reminders:\n" + "\n".join(lines)


async def _format_events(session: AsyncSession, limit: int = 20) -> str:
    result = await session.execute(
        select(CalendarEvent).order_by(CalendarEvent.start_at.desc()).limit(limit)
    )
    rows = list(reversed(result.scalars().all()))
    if not rows:
        return "No calendar events yet."
    lines = []
    for e in rows:
        st = ensure_utc(e.start_at).strftime("%Y-%m-%d %H:%M UTC")
        lines.append(f"- **#{e.id}** {e.title} — {st}")
    return "Recent events:\n" + "\n".join(lines)


async def _format_agenda(session: AsyncSession) -> str:
    now = _utc_now()
    start = _start_of_day_utc(now)
    end = _end_of_day_utc(now)

    er = await session.execute(
        select(CalendarEvent)
        .where(CalendarEvent.start_at >= start, CalendarEvent.start_at < end)
        .order_by(CalendarEvent.start_at)
    )
    events = er.scalars().all()

    rr = await session.execute(
        select(Reminder)
        .where(Reminder.completed == False, Reminder.due_at >= start, Reminder.due_at < end)  # noqa: E712
        .order_by(Reminder.due_at)
    )
    reminders = rr.scalars().all()

    parts = [f"**Agenda for {start.date()} (UTC)**\n"]
    if events:
        parts.append("Events:")
        for e in events:
            st = ensure_utc(e.start_at).strftime("%H:%M")
            parts.append(f"- {st} — {e.title}")
    else:
        parts.append("No events today.")
    parts.append("")
    if reminders:
        parts.append("Reminders due today:")
        for r in reminders:
            st = ensure_utc(r.due_at).strftime("%H:%M")
            parts.append(f"- {st} — {r.title} (#{r.id})")
    else:
        parts.append("No reminders due today.")
    return "\n".join(parts)


async def _handle_general(
    session: AsyncSession, user_text: str, intent_name: str
) -> tuple[str, str | None]:
    ctx = await personalization.get_preference_context(session)
    system = (
        "You are a helpful virtual assistant embedded in a productivity app. "
        "Be concise and friendly. If the user asks to set reminders or calendar items, "
        "tell them they can use natural phrases like 'Remind me to ... at ...' or "
        "'Schedule ... on ...' in this same chat.\n\n"
        + ctx
    )
    history = await _recent_history(session, limit=16)
    # Exclude the message we are about to add (history already committed from prior turns)
    filtered = [h for h in history if h["role"] in ("user", "assistant")]
    llm_reply = await llm_client.chat_completion(system, user_text, filtered)
    if llm_reply:
        return llm_reply, Intent.GENERAL.value
    return (
        "I handle **reminders**, **calendar**, and **saved preferences** offline. "
        "For open-ended chat, add **LLM_API_KEY** (and optionally **LLM_BASE_URL** / **LLM_MODEL**) "
        "to `backend/.env`. Try **help** for examples.",
        Intent.GENERAL.value,
    )
