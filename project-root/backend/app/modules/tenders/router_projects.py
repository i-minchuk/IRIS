"""Проекты из выигранных тендеров — для форм МТО (счета, приход).

Отдельным роутером без общей гарды tenders.read: поле «Проект» в счёте
выбирают МТО и кладовщик, которым доступ к тендерам целиком закрыт.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import has_permission
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.tenders.models import Tender
from app.modules.tenders.schemas import WonProject

router = APIRouter(tags=["tenders"])


def _can_pick_projects(user: User) -> bool:
    return (
        has_permission(user, "tenders.read")
        or has_permission(user, "srm.invoices.write")
        or has_permission(user, "srm.receipt.write")
    )


@router.get("/won-projects", response_model=list[WonProject])
async def won_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Список выигранных тендеров (id + название) для выбора проекта в счёте."""
    if not _can_pick_projects(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав доступа для выбора проекта",
        )
    result = await db.execute(
        select(Tender.id, Tender.name)
        .where(or_(Tender.status == "won", Tender.stage == "won"))
        .order_by(Tender.name.asc())
    )
    return [WonProject(id=row.id, name=row.name) for row in result.all()]
