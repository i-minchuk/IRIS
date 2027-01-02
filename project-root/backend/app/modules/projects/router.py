"""Projects API router."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import invalidate_cache
from app.core.permissions import require_permission
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.projects.models import Kit, Project, Section, Stage
from app.modules.projects.schemas import (
    KitCreate,
    KitResponse,
    ProjectArchiveRequest,
    ProjectCreate,
    ProjectCreateResponse,
    ProjectDetailResponse,
    ProjectUpdate,
    SectionCreate,
    SectionResponse,
    StageCreate,
    StageResponse,
)

router = APIRouter(tags=["projects"])


@router.get("", response_model=dict)
async def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count()).select_from(Project))
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.manager))
        .order_by(Project.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    projects = result.scalars().all()
    items = [
        {
            "id": p.id,
            "name": p.name,
            "code": p.code,
            "customer_name": p.customer_name,
            "contract_number": p.contract_number,
            "stage": p.stage,
            "status": p.status,
            "manager_id": p.manager_id,
            "manager_name": p.manager.full_name if p.manager else None,
            "archived_at": p.archived_at.isoformat() if p.archived_at else None,
            "archive_reason": p.archive_reason,
            "variables": p.variables or {},
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in projects
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@router.post("", response_model=ProjectCreateResponse)
async def create_project(
    data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    # Код проекта обязателен в БД (NOT NULL): если не передан — генерируем PRJ-NNNN
    code = data.code
    if not code:
        max_id = await db.scalar(select(func.max(Project.id))) or 0
        code = f"PRJ-{max_id + 1:04d}"
    project = Project(
        name=data.name,
        code=code,
        customer_name=data.customer_name,
        contract_number=data.contract_number,
        stage=data.stage,
        status=data.status,
        standard_template_id=data.standard_template_id,
        manager_id=data.manager_id,
        variables=data.variables or {},
        created_by_id=current_user.id,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")
    # Геймификация: баллы за создание проекта
    try:
        from app.modules.gamification.service import GamificationService

        await GamificationService(db).award_event(
            user_id=current_user.id,
            event_type="project_created",
            points=10,
            xp=10,
            comment=f"Создан проект: {project.name}",
        )
    except Exception:  # noqa: BLE001, S110 — баллы не должны ломать создание проекта
        pass
    return ProjectCreateResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        status=project.status,
    )


@router.patch("/{project_id}", response_model=ProjectCreateResponse)
async def update_project(
    project_id: int,
    data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    await db.commit()
    await db.refresh(project)
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")
    return ProjectCreateResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        status=project.status,
    )


@router.delete("/{project_id}", response_model=dict)
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Удалить проект. Запрещено, если в проекте есть документы."""
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    docs_count = (
        await db.execute(
            text(
                "SELECT COUNT(*) FROM documents WHERE project_id = :pid AND is_deleted = false"
            ),
            {"pid": project_id},
        )
    ).scalar()
    if docs_count:
        raise HTTPException(
            status_code=409,
            detail=f"В проекте есть документы ({docs_count}). Удалите или переместите их сначала.",
        )
    # Исключённые из работы документы удаляем вместе с проектом необратимо:
    # raw SQL, чтобы ORM-отношения не пытались обнулить project_id (NOT NULL).
    await db.execute(
        text("DELETE FROM documents WHERE project_id = :pid AND is_deleted = true"),
        {"pid": project_id},
    )
    db.expunge(project)
    try:
        await db.execute(
            text("DELETE FROM projects WHERE id = :pid"), {"pid": project_id}
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Не удалось удалить проект: в нём остались связанные данные "
            "(задачи, маршруты, учёт времени и т.п.). Удалите их сначала.",
        )
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")
    return {"id": project_id, "deleted": True}


@router.post("/{project_id}/archive", response_model=dict)
async def archive_project(
    project_id: int,
    data: ProjectArchiveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("projects.archive")),
):
    """Переместить проект в архив: исключён из работы, скрыт из списков, данные сохранены."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    project.status = "archived"
    project.archived_at = datetime.now(timezone.utc)
    project.archive_reason = data.reason
    # Автоматическая запись в модуле «Архив» (история событий проекта)
    from uuid import uuid4 as _uuid4

    from app.models.archive import ArchiveEntry as _ArchiveEntry

    db.add(
        _ArchiveEntry(
            project_id=project.id,
            entry_type="project_event",
            source_table="projects",
            source_id=_uuid4(),
            title=f"Проект «{project.name}» перемещён в архив",
            description=data.reason,
            author_id=current_user.id,
            occurred_at=datetime.now(timezone.utc),
            tags=["archive"],
        )
    )
    await db.commit()
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")
    return {"id": project_id, "status": "archived"}


@router.post("/{project_id}/unarchive", response_model=dict)
async def unarchive_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("projects.unarchive")),
):
    """Вернуть архивный проект в работу."""
    result = await db.execute(select(Project).where(Project.id == project_id))
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    project.status = "active"
    project.archived_at = None
    project.archive_reason = None
    from uuid import uuid4 as _uuid4

    from app.models.archive import ArchiveEntry as _ArchiveEntry

    db.add(
        _ArchiveEntry(
            project_id=project.id,
            entry_type="project_event",
            source_table="projects",
            source_id=_uuid4(),
            title=f"Проект «{project.name}» возвращён из архива",
            description="Возврат проекта в работу",
            author_id=current_user.id,
            occurred_at=datetime.now(timezone.utc),
            tags=["archive"],
        )
    )
    await db.commit()
    await invalidate_cache("cache:*portfolio*")
    await invalidate_cache("cache:*dashboard*")
    return {"id": project_id, "status": "active"}


@router.get("/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    result = await db.execute(
        select(Project)
        .options(
            selectinload(Project.manager),
            selectinload(Project.stages)
            .selectinload(Stage.kits)
            .selectinload(Kit.sections),
        )
        .where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        code=project.code,
        customer_name=project.customer_name,
        contract_number=project.contract_number,
        stage=project.stage,
        status=project.status,
        manager_id=project.manager_id,
        manager_name=project.manager.full_name if project.manager else None,
        variables=project.variables,
        created_at=project.created_at.isoformat() if project.created_at else None,
        archived_at=project.archived_at.isoformat() if project.archived_at else None,
        archive_reason=project.archive_reason,
        stages=[
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "kits": [
                    {
                        "id": k.id,
                        "name": k.name,
                        "code": k.code,
                        "sections": [
                            {"id": sec.id, "name": sec.name, "code": sec.code}
                            for sec in k.sections
                        ],
                    }
                    for k in s.kits
                ],
            }
            for s in project.stages
        ],
    )


@router.post("/{project_id}/stages", response_model=StageResponse)
async def create_stage(
    project_id: int,
    data: StageCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    stage = Stage(
        project_id=project_id,
        name=data.name,
        code=data.code,
        sort_order=data.sort_order,
    )
    db.add(stage)
    await db.commit()
    await db.refresh(stage)
    return StageResponse(id=stage.id, name=stage.name, code=stage.code)


@router.post("/stages/{stage_id}/kits", response_model=KitResponse)
async def create_kit(
    stage_id: int,
    data: KitCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    kit = Kit(
        stage_id=stage_id,
        name=data.name,
        code=data.code,
        sort_order=data.sort_order,
    )
    db.add(kit)
    await db.commit()
    await db.refresh(kit)
    return KitResponse(id=kit.id, name=kit.name, code=kit.code)


@router.post("/kits/{kit_id}/sections", response_model=SectionResponse)
async def create_section(
    kit_id: int,
    data: SectionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    section = Section(
        kit_id=kit_id,
        name=data.name,
        code=data.code,
        sort_order=data.sort_order,
    )
    db.add(section)
    await db.commit()
    await db.refresh(section)
    return SectionResponse(id=section.id, name=section.name, code=section.code)


@router.get("/{project_id}/tree", response_model=dict)
async def get_project_tree(
    project_id: int,
    include_deleted: bool = Query(False, description="Include excluded documents"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Return full project tree: stages → kits → sections → documents."""
    result = await db.execute(
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.stages)
            .selectinload(Stage.kits)
            .selectinload(Kit.sections)
            .selectinload(Section.documents)
        )
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {
        "id": project.id,
        "name": project.name,
        "code": project.code,
        "stages": [
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "kits": [
                    {
                        "id": k.id,
                        "name": k.name,
                        "code": k.code,
                        "sections": [
                            {
                                "id": sec.id,
                                "name": sec.name,
                                "code": sec.code,
                                "documents": [
                                    {
                                        "id": d.id,
                                        "number": d.number,
                                        "name": d.name,
                                        "doc_type": d.doc_type,
                                        "status": d.status,
                                        "crs_code": d.crs_code,
                                        "is_deleted": d.is_deleted,
                                    }
                                    for d in sec.documents
                                    if include_deleted or not d.is_deleted
                                ],
                            }
                            for sec in k.sections
                        ],
                    }
                    for k in s.kits
                ],
            }
            for s in project.stages
        ],
    }
