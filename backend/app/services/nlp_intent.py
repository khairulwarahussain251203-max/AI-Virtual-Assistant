"""
Hybrid NLP: lightweight intent detection + date/title extraction for reminders and events.
Designed to work offline; pairs with an optional LLM for open-ended questions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

from dateutil import parser as date_parser


class Intent(str, Enum):
    ADD_REMINDER = "add_reminder"
    LIST_REMINDERS = "list_reminders"
    COMPLETE_REMINDER = "complete_reminder"
    ADD_EVENT = "add_event"
    LIST_EVENTS = "list_events"
    AGENDA = "agenda"
    SAVE_PREFERENCE = "save_preference"
    HELP = "help"
    GENERAL = "general"


@dataclass
class ParsedAction:
    intent: Intent
    payload: dict[str, Any]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _start_of_day_utc(dt: datetime) -> datetime:
    d = dt.astimezone(timezone.utc).date()
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def detect_intent(text: str) -> Intent:
    t = _normalize_text(text)

    if any(
        p in t
        for p in (
            "remember that i",
            "remember i ",
            "note that i",
            "i prefer",
            "i always",
            "my timezone is",
            "call me",
        )
    ):
        return Intent.SAVE_PREFERENCE

    if re.search(r"\b(remind me|set a reminder|add reminder|reminder to)\b", t):
        return Intent.ADD_REMINDER
    if re.search(r"\b(list|show)\b.*\breminder", t) or t in ("reminders", "my reminders"):
        return Intent.LIST_REMINDERS
    if re.search(r"\b(mark|complete|done)\b.*\breminder\b", t) or re.search(r"\breminder\b.*\b(done|complete)\b", t):
        return Intent.COMPLETE_REMINDER

    if re.search(r"\b(schedule|add (an? )?event|book|calendar event)\b", t):
        return Intent.ADD_EVENT
    if re.search(r"\b(list|show)\b.*\b(event|calendar)\b", t) or t in ("events", "my calendar"):
        return Intent.LIST_EVENTS
    if re.search(r"\b(what('s| is) (on )?my (calendar|schedule)|agenda|today's plan)\b", t):
        return Intent.AGENDA

    if t in ("help", "what can you do", "commands", "capabilities"):
        return Intent.HELP

    return Intent.GENERAL


_REMINDER_PATTERNS = [
    re.compile(
        r"^(?:remind me to|remind me|set a reminder to|add reminder to|reminder to)\s+(.+?)(?:\s+(?:on|at|by|for)\s+(.+))?$",
        re.I,
    ),
    re.compile(r"^reminder:\s*(.+?)(?:\s+@\s+(.+))?$", re.I),
]


def parse_reminder(text: str, reference: datetime | None = None) -> tuple[str, datetime] | None:
    ref = reference or _now()
    raw = text.strip()
    title = None
    time_part = None

    for pat in _REMINDER_PATTERNS:
        m = pat.match(raw)
        if m:
            title = m.group(1).strip().rstrip(".,")
            time_part = m.group(2).strip() if m.lastindex and m.lastindex >= 2 else None
            break

    if title is None:
        m = re.search(
            r"(?:remind me to|remind me|set a reminder)\s+(.+?)(?:\s+(?:on|at|by)\s+(.+))?$",
            raw,
            re.I,
        )
        if m:
            title = m.group(1).strip().rstrip(".,")
            time_part = m.group(2).strip() if m.group(2) else None

    if not title:
        return None

    due = ref + timedelta(hours=1)
    if time_part:
        try:
            due = date_parser.parse(time_part, default=ref)
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
        except (ValueError, OverflowError, TypeError):
            pass
    else:
        tlow = title.lower()
        if "tomorrow" in tlow:
            day = _start_of_day_utc(ref + timedelta(days=1)) + timedelta(hours=9)
            due = day
            title = re.sub(r"\b(on\s+)?tomorrow\b", "", title, flags=re.I).strip(" ,.-")
        elif re.search(r"\bnext week\b", tlow):
            due = _start_of_day_utc(ref + timedelta(days=7)) + timedelta(hours=10)
            title = re.sub(r"\bnext week\b", "", title, flags=re.I).strip(" ,.-")
        elif "today" in tlow:
            due = ref + timedelta(hours=2)
            title = re.sub(r"\b(on\s+)?today\b", "", title, flags=re.I).strip(" ,.-")

    return title, due


_EVENT_PATTERNS = [
    re.compile(
        r"(?:schedule|add (?:an? )?event|book)\s+(.+?)\s+(?:on|at)\s+(.+?)(?:\s+(?:until|to|-)\s+(.+))?$",
        re.I,
    ),
]


def parse_event(text: str, reference: datetime | None = None) -> dict[str, Any] | None:
    ref = reference or _now()
    raw = text.strip()
    for pat in _EVENT_PATTERNS:
        m = pat.search(raw)
        if not m:
            continue
        title = m.group(1).strip().rstrip(".,")
        start_s = m.group(2).strip()
        end_s = m.group(3).strip() if m.lastindex >= 3 and m.group(3) else None
        try:
            start = date_parser.parse(start_s, default=ref)
            if start.tzinfo is None:
                start = start.replace(tzinfo=timezone.utc)
        except (ValueError, OverflowError, TypeError):
            return None
        end = None
        if end_s:
            try:
                end = date_parser.parse(end_s, default=start)
                if end.tzinfo is None:
                    end = end.replace(tzinfo=timezone.utc)
            except (ValueError, OverflowError, TypeError):
                end = start + timedelta(hours=1)
        else:
            end = start + timedelta(hours=1)
        return {"title": title, "start_at": start, "end_at": end, "location": None, "notes": None}
    return None


_PREF_PATTERNS = [
    (re.compile(r"remember that i\s+(.+)", re.I), "preference"),
    (re.compile(r"remember i\s+(.+)", re.I), "preference"),
    (re.compile(r"i prefer\s+(.+)", re.I), "preference"),
    (re.compile(r"call me\s+(.+)", re.I), "display_name"),
]


def parse_preference(text: str) -> tuple[str, str] | None:
    raw = text.strip()
    for pat, key in _PREF_PATTERNS:
        m = pat.search(raw)
        if m:
            val = m.group(1).strip().rstrip(".")
            if key == "display_name":
                return "display_name", val
            return "preference", val
    return None


def parse_complete_reminder_id(text: str) -> int | None:
    m = re.search(r"\b(?:reminder|#)?\s*(\d+)\b", text)
    if m:
        return int(m.group(1))
    return None


def parse_user_message(text: str) -> ParsedAction:
    intent = detect_intent(text)
    payload: dict[str, Any] = {}

    if intent == Intent.ADD_REMINDER:
        pr = parse_reminder(text)
        if pr:
            payload["title"], payload["due_at"] = pr
    elif intent == Intent.ADD_EVENT:
        ev = parse_event(text)
        if ev:
            payload.update(ev)
    elif intent == Intent.SAVE_PREFERENCE:
        pref = parse_preference(text)
        if pref:
            payload["pref_key"], payload["pref_value"] = pref
    elif intent == Intent.COMPLETE_REMINDER:
        rid = parse_complete_reminder_id(text)
        if rid is not None:
            payload["reminder_id"] = rid

    return ParsedAction(intent=intent, payload=payload)
