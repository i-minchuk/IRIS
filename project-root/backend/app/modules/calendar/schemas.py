import datetime as dt
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CalendarEventBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    date: date
    # Второй период: событие действует с date по end_date включительно
    end_date: Optional[date] = None
    type: str = "personal"
    description: Optional[str] = None


class CalendarEventCreate(CalendarEventBase):
    pass


class CalendarEventUpdate(BaseModel):
    """Редактирование события: все поля необязательны.

    end_date=None в теле запроса явно сбрасывает период (событие становится
    однодневным); отсутствие поля — период не меняется.
    """

    # NB: поле называется `date`, поэтому аннотации — через `datetime.date`,
    # иначе pydantic v2 резолвит `date` из namespace класса (дефолт None).
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    date: Optional[dt.date] = None
    end_date: Optional[dt.date] = None
    type: Optional[str] = None
    description: Optional[str] = None


class CalendarEventOut(CalendarEventBase):
    id: int
    is_global: bool
    user_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    is_editable: bool = False

    model_config = ConfigDict(from_attributes=True)


class CalendarEventResponse(BaseModel):
    """Unified event returned to the calendar UI."""

    id: str
    title: str
    date: date
    end_date: Optional[date] = None
    type: str
    is_global: bool
    is_editable: bool
    source: str  # system | user
    details: dict = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)


class CalendarEvent(CalendarEventBase):
    """Legacy schema used by the router-generated events."""

    id: str
    title: str
    date: date
    type: str
    status: str = ""
    priority: Optional[str] = None
    customer: Optional[str] = None
    description: Optional[str] = None
    entity_id: int = 0

    model_config = ConfigDict(from_attributes=True)


class BirthdayEvent(BaseModel):
    id: str
    name: str
    date: str  # MM-DD
    role: str
    avatar: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
