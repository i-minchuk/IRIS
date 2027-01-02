"""API чата: контакты, история переписки, отправка, непрочитанные."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.chat.models import ChatMessage
from app.modules.chat.schemas import (
    ChatContact,
    ChatMessageCreate,
    ChatMessageResponse,
    ChatUnreadItem,
)

router = APIRouter(tags=["chat"])


def _display_name(user: User) -> str:
    return user.full_name or user.username or user.email or f"Пользователь #{user.id}"


def _message_schema(
    msg: ChatMessage, sender: User, recipient: User
) -> ChatMessageResponse:
    return ChatMessageResponse(
        id=msg.id,
        sender_id=msg.sender_id,
        sender_name=_display_name(sender),
        recipient_id=msg.recipient_id,
        recipient_name=_display_name(recipient),
        text=msg.text,
        is_read=msg.is_read,
        created_at=msg.created_at,
    )


@router.get("/contacts", response_model=list[ChatContact])
async def list_contacts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Активные сотрудники компании (кроме себя) + счётчики непрочитанных."""
    result = await db.execute(
        select(User).where(User.is_active.is_(True), User.id != current_user.id)
    )
    users = list(result.scalars().all())

    unread_result = await db.execute(
        select(ChatMessage.sender_id, func.count(ChatMessage.id))
        .where(
            ChatMessage.recipient_id == current_user.id, ChatMessage.is_read.is_(False)
        )
        .group_by(ChatMessage.sender_id)
    )
    unread_map = {row[0]: row[1] for row in unread_result.all()}

    # Последнее сообщение по каждому контакту (в обе стороны)
    last_map: dict[int, ChatMessage] = {}
    msg_result = await db.execute(
        select(ChatMessage)
        .where(
            or_(
                ChatMessage.sender_id == current_user.id,
                ChatMessage.recipient_id == current_user.id,
            )
        )
        .order_by(ChatMessage.created_at.desc())
    )
    for msg in msg_result.scalars().all():
        other_id = (
            msg.recipient_id if msg.sender_id == current_user.id else msg.sender_id
        )
        if other_id not in last_map:
            last_map[other_id] = msg

    return [
        ChatContact(
            id=u.id,
            full_name=_display_name(u),
            role=u.role or "",
            unread_count=unread_map.get(u.id, 0),
            last_message=last_map[u.id].text if u.id in last_map else None,
            last_message_at=last_map[u.id].created_at if u.id in last_map else None,
        )
        for u in users
    ]


@router.get("/messages", response_model=list[ChatMessageResponse])
async def list_messages(
    with_user_id: int = Query(..., gt=0),
    limit: int = Query(200, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """История переписки с сотрудником; при открытии его непрочитанные помечаются прочитанными."""
    other = await db.get(User, with_user_id)
    if not other or not other.is_active:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    result = await db.execute(
        select(ChatMessage)
        .where(
            or_(
                (ChatMessage.sender_id == current_user.id)
                & (ChatMessage.recipient_id == with_user_id),
                (ChatMessage.sender_id == with_user_id)
                & (ChatMessage.recipient_id == current_user.id),
            )
        )
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
    )
    messages = list(result.scalars().all())

    # Помечаем входящие от собеседника как прочитанные
    await db.execute(
        update(ChatMessage)
        .where(
            ChatMessage.sender_id == with_user_id,
            ChatMessage.recipient_id == current_user.id,
            ChatMessage.is_read.is_(False),
        )
        .values(is_read=True)
    )
    await db.commit()

    users_cache = {current_user.id: current_user, other.id: other}
    return [
        _message_schema(m, users_cache[m.sender_id], users_cache[m.recipient_id])
        for m in reversed(messages)
    ]


@router.post(
    "/messages", response_model=ChatMessageResponse, status_code=status.HTTP_201_CREATED
)
async def send_message(
    payload: ChatMessageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    recipient = await db.get(User, payload.recipient_id)
    if not recipient or not recipient.is_active:
        raise HTTPException(status_code=404, detail="Получатель не найден")
    if recipient.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя отправить сообщение самому себе",
        )
    msg = ChatMessage(
        sender_id=current_user.id,
        recipient_id=recipient.id,
        text=payload.text.strip(),
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return _message_schema(msg, current_user, recipient)


@router.get("/unread", response_model=list[ChatUnreadItem])
async def unread_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Счётчики непрочитанных сообщений по отправителям (для бейджей)."""
    result = await db.execute(
        select(ChatMessage.sender_id, func.count(ChatMessage.id))
        .where(
            ChatMessage.recipient_id == current_user.id, ChatMessage.is_read.is_(False)
        )
        .group_by(ChatMessage.sender_id)
    )
    return [
        ChatUnreadItem(sender_id=row[0], unread_count=row[1]) for row in result.all()
    ]
