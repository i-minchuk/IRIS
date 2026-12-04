"""Схемы чата."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatMessageCreate(BaseModel):
    recipient_id: int = Field(..., gt=0)
    text: str = Field(..., min_length=1, max_length=4000)


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_id: int
    sender_name: str
    recipient_id: int
    recipient_name: str
    text: str
    is_read: bool
    created_at: datetime


class ChatContact(BaseModel):
    """Сотрудник, доступный для переписки."""

    id: int
    full_name: str
    role: str
    unread_count: int = 0
    last_message: Optional[str] = None
    last_message_at: Optional[datetime] = None


class ChatUnreadItem(BaseModel):
    sender_id: int
    unread_count: int
