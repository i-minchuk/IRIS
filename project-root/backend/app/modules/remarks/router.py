"""Remark API endpoints."""

import csv
import io
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.mode import require_full_mode
from app.core.permissions import needs_document_scope, require_permission
from app.db.session import get_db
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.remarks.response_schemas import (
    RemarkActionResponse,
    RemarkWorkflowStartResponse,
)
from app.modules.remarks.schemas import (
    RemarkAction,
    RemarkCommentCreate,
    RemarkCommentResponse,
    RemarkCreate,
    RemarkFilter,
    RemarkListItem,
    RemarkListResponse,
    RemarkResponse,
    RemarkStatistics,
    RemarkTagCreate,
    RemarkTagResponse,
    RemarkUpdate,
)
from app.modules.remarks.service import RemarkService

router = APIRouter(tags=["remarks"])

_remarks_write = require_permission("remarks.write")


async def _remark_in_scope(db: AsyncSession, remark, user_id: int) -> bool:
    """Scoped-пользователь: замечание доступно, если оно своё или по документу/проекту привязки."""
    if getattr(remark, "author_id", None) == user_id:
        return True
    from sqlalchemy import func, select

    from app.modules.documents.crud import user_document_access_clause
    from app.modules.documents.models import Document

    clause = user_document_access_clause(user_id)
    q = select(func.count()).select_from(Document).where(clause)
    if getattr(remark, "document_id", None):
        q = q.where(Document.id == remark.document_id)
    elif getattr(remark, "project_id", None):
        q = q.where(Document.project_id == remark.project_id)
    else:
        return False
    return bool(await db.scalar(q))


def get_service(db: AsyncSession) -> RemarkService:
    """Get remark service."""
    return RemarkService(db)


# ==================== Remark Endpoints ====================


@router.post("", response_model=RemarkResponse, status_code=status.HTTP_201_CREATED)
async def create_remark(
    remark_data: RemarkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Create a new remark."""
    service = get_service(db)
    remark = await service.create_remark(remark_data, current_user.id)
    return await service.to_response(remark)


@router.get("", response_model=RemarkListResponse)
async def list_remarks(
    project_id: Optional[int] = Query(None),
    document_id: Optional[int] = Query(None),
    status: Optional[List[str]] = Query(None),
    priority: Optional[List[str]] = Query(None),
    category: Optional[List[str]] = Query(None),
    source: Optional[List[str]] = Query(None),
    assignee_id: Optional[int] = Query(None),
    author_id: Optional[int] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    search_text: Optional[str] = Query(None),
    tag_ids: Optional[List[int]] = Query(None),
    sort_by: str = Query("priority"),
    sort_order: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List remarks with filtering."""
    service = get_service(db)

    # Parse filters
    from datetime import datetime

    from app.modules.remarks.models import (
        RemarkCategory,
        RemarkPriority,
        RemarkSource,
        RemarkStatus,
    )

    # Helper function to safely parse ISO format dates
    def parse_date(date_str: str) -> datetime:
        """Parse ISO format date string, handling microseconds."""
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            # Fallback for formats without microseconds
            for fmt in ["%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"]:
                try:
                    return datetime.strptime(date_str, fmt)
                except ValueError:
                    continue
            raise ValueError(f"Invalid date format: {date_str}")

    filters = RemarkFilter(
        project_id=project_id,
        document_id=document_id,
        status=[RemarkStatus(s) for s in status] if status else None,
        priority=[RemarkPriority(p) for p in priority] if priority else None,
        category=[RemarkCategory(c) for c in category] if category else None,
        source=[RemarkSource(s) for s in source] if source else None,
        assignee_id=assignee_id,
        author_id=author_id,
        date_from=parse_date(date_from) if date_from else None,
        date_to=parse_date(date_to) if date_to else None,
        search_text=search_text,
        tag_ids=tag_ids,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )

    remarks, total = await service.list_remarks(
        filters,
        current_user.id,
        scope_user_id=current_user.id if needs_document_scope(current_user) else None,
    )

    # Build list items with workflow status
    list_items = []
    for r in remarks:
        item = RemarkListItem.model_validate(r)
        # If remark has linked workflow, fetch its status
        if r.workflow_instance_id:
            from app.modules.workflow.service import WorkflowService

            ws = WorkflowService(db)
            wf = await ws.get_instance(r.workflow_instance_id)
            if wf:
                item.workflow_status = wf.status.value
        list_items.append(item)

    return RemarkListResponse(
        remarks=list_items, total=total, page=page, page_size=page_size
    )


# ==================== Statistics Endpoint ====================


@router.get("/statistics", response_model=RemarkStatistics)
async def get_statistics(
    project_id: Optional[int] = Query(None),
    document_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get remarks statistics."""
    service = get_service(db)
    stats = await service.get_statistics(
        project_id,
        document_id,
        current_user.id,
        scope_user_id=current_user.id if needs_document_scope(current_user) else None,
    )
    return stats


# ==================== Export Endpoint ====================


@router.get("/export")
async def export_remarks(
    project_id: Optional[int] = Query(None),
    document_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
    _: None = Depends(require_full_mode),
):
    """Export remarks to CSV."""
    get_service(db)

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.modules.remarks.models import Remark

    query = select(Remark).options(
        selectinload(Remark.project),
        selectinload(Remark.document),
        selectinload(Remark.author),
        selectinload(Remark.assignee),
    )
    if project_id:
        query = query.where(Remark.project_id == project_id)
    if document_id:
        query = query.where(Remark.document_id == document_id)
    if needs_document_scope(current_user):
        # Объектный уровень: свои замечания + замечания документов/проектов привязки
        from app.modules.documents.crud import user_document_access_clause
        from app.modules.documents.models import Document

        doc_clause = user_document_access_clause(current_user.id)
        accessible_docs = select(Document.id).where(doc_clause)
        accessible_projects = (
            select(Document.project_id)
            .where(doc_clause)
            .where(Document.project_id.isnot(None))
        )
        from sqlalchemy import or_

        query = query.where(
            or_(
                Remark.author_id == current_user.id,
                Remark.document_id.in_(accessible_docs),
                Remark.project_id.in_(accessible_projects),
            )
        )

    result = await db.execute(query)
    remarks = result.scalars().all()

    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(
        [
            "ID",
            "Title",
            "Status",
            "Priority",
            "Category",
            "Source",
            "Project",
            "Document",
            "Location",
            "Author",
            "Assignee",
            "Due Date",
            "Resolution",
            "Created",
            "Updated",
        ]
    )

    # Rows
    # В БД поля хранятся строками; getattr(..., 'value', x) — на случай enum-значений
    for remark in remarks:
        writer.writerow(
            [
                str(remark.id),
                remark.title,
                getattr(remark.status, "value", remark.status),
                getattr(remark.priority, "value", remark.priority),
                getattr(remark.category, "value", remark.category),
                getattr(remark.source, "value", remark.source),
                remark.project.name if remark.project else "",
                remark.document.name if remark.document else "",
                remark.location_ref or "",
                remark.author.email if remark.author else "",
                remark.assignee.email if remark.assignee else "",
                remark.due_date.isoformat() if remark.due_date else "",
                remark.resolution or "",
                remark.created_at.isoformat(),
                remark.updated_at.isoformat(),
            ]
        )

    output.seek(0)

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=remarks_export.csv"},
    )


# ==================== Tag Endpoints ====================


@router.get("/tags", response_model=List[RemarkTagResponse])
async def list_tags(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """List all tags."""
    service = get_service(db)
    tags = await service.list_tags()
    return [RemarkTagResponse.model_validate(t) for t in tags]


@router.post(
    "/tags", response_model=RemarkTagResponse, status_code=status.HTTP_201_CREATED
)
async def create_tag(
    tag_data: RemarkTagCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Create a new tag."""
    service = get_service(db)
    tag = await service.create_tag(tag_data.name, tag_data.color, current_user.id)
    return RemarkTagResponse.model_validate(tag)


@router.delete("/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag(
    tag_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Delete tag."""
    service = get_service(db)
    success = await service.delete_tag(tag_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Tag not found"
        )


# ==================== Remark by ID Endpoints ====================


@router.get("/{remark_id}", response_model=RemarkResponse)
async def get_remark(
    remark_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get remark by ID."""
    service = get_service(db)
    remark = await service.get_remark(remark_id)

    if not remark or (
        needs_document_scope(current_user)
        and not await _remark_in_scope(db, remark, current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
        )

    return await service.to_response(remark)


@router.put("/{remark_id}", response_model=RemarkResponse)
async def update_remark(
    remark_id: UUID,
    update_data: RemarkUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Update remark."""
    service = get_service(db)
    if needs_document_scope(current_user):
        existing = await service.get_remark(remark_id)
        if not existing or not await _remark_in_scope(db, existing, current_user.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
            )
    remark = await service.update_remark(remark_id, update_data, current_user.id)

    if not remark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
        )

    return await service.to_response(remark)


@router.delete("/{remark_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_remark(
    remark_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Delete remark."""
    service = get_service(db)
    if needs_document_scope(current_user):
        existing = await service.get_remark(remark_id)
        if not existing or not await _remark_in_scope(db, existing, current_user.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
            )
    success = await service.delete_remark(remark_id, current_user.id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
        )


# ==================== Comment Endpoints ====================


@router.post(
    "/{remark_id}/comments",
    response_model=RemarkCommentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_comment(
    remark_id: UUID,
    comment_data: RemarkCommentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Add comment to remark."""
    service = get_service(db)
    comment = await service.add_comment(
        remark_id, comment_data.text, current_user.id, comment_data.is_internal
    )

    return RemarkCommentResponse(
        id=comment.id,
        remark_id=comment.remark_id,
        author_id=comment.author_id,
        author_name=current_user.full_name or current_user.email,
        text=comment.text,
        is_internal=comment.is_internal,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


@router.delete(
    "/{remark_id}/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_comment(
    remark_id: UUID,
    comment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Delete comment."""
    service = get_service(db)
    success = await service.delete_comment(remark_id, comment_id, current_user.id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found"
        )


# ==================== Action Endpoints ====================


@router.post("/{remark_id}/actions", response_model=RemarkActionResponse)
async def perform_action(
    remark_id: UUID,
    action_data: RemarkAction,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Perform action on remark."""
    service = get_service(db)

    try:
        remark = await service.perform_action(remark_id, action_data, current_user.id)

        if not remark:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
            )

        return RemarkActionResponse(
            success=True,
            action=action_data.action,
            remark_id=str(remark.id),
            new_status=getattr(remark.status, "value", remark.status),
            workflow_instance_id=remark.workflow_instance_id,
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/{remark_id}/start-workflow", response_model=RemarkWorkflowStartResponse)
async def start_remark_workflow(
    remark_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Manually start approval workflow for a remark."""
    service = get_service(db)

    remark = await service.get_remark(remark_id)
    if not remark:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
        )

    if remark.workflow_instance_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workflow already started for this remark",
        )

    await service._maybe_start_workflow(remark, current_user.id)
    await db.refresh(remark)

    return RemarkWorkflowStartResponse(
        success=True,
        remark_id=str(remark.id),
        workflow_instance_id=remark.workflow_instance_id,
    )


@router.post("/{remark_id}/link/{related_id}", response_model=dict)
async def link_remarks(
    remark_id: UUID,
    related_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_remarks_write),
):
    """Link two remarks."""
    service = get_service(db)
    success = await service.link_remarks(remark_id, related_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Remark not found"
        )

    return {"success": True, "linked": [str(remark_id), str(related_id)]}
