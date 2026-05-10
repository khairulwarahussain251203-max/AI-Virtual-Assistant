from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.datetime_utils import ensure_utc


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    due_at: datetime


class ReminderOut(BaseModel):
    id: int
    title: str
    due_at: datetime
    completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("due_at", "created_at", mode="before")
    @classmethod
    def _utc_dates(cls, v: object) -> object:
        if isinstance(v, datetime):
            return ensure_utc(v)
        return v


class CalendarEventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=512)
    start_at: datetime
    end_at: datetime | None = None
    location: str | None = Field(None, max_length=256)
    notes: str | None = None


class CalendarEventOut(BaseModel):
    id: int
    title: str
    start_at: datetime
    end_at: datetime | None
    location: str | None
    notes: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("start_at", "end_at", "created_at", mode="before")
    @classmethod
    def _utc_dates(cls, v: object) -> object:
        if isinstance(v, datetime):
            return ensure_utc(v)
        return v


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    intent: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("created_at", mode="before")
    @classmethod
    def _utc_dates(cls, v: object) -> object:
        if isinstance(v, datetime):
            return ensure_utc(v)
        return v


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    reply: str
    intent: str | None


class UserPreferenceOut(BaseModel):
    id: int
    key: str
    value: str
    confidence: float
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("updated_at", mode="before")
    @classmethod
    def _utc_dates(cls, v: object) -> object:
        if isinstance(v, datetime):
            return ensure_utc(v)
        return v
