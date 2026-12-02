"""Document models - aligned with migration 6bb361a0f4ae."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    stage_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("stages.id"),
        nullable=True,
    )
    kit_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("kits.id"),
        nullable=True,
    )
    section_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("sections.id"),
        nullable=True,
    )
    number: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    # Дисциплина (код из справочника: 08, 11, 37, 65, 70, 94, 96)
    discipline: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    crs_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    crs_approved_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    crs_approved_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    current_revision_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    operation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("operations.id"),
        nullable=True,
    )
    planned_ready: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_ready: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    author_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    checker_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )
    approver_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )
    locked_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )
    locked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    content: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    variables_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    assignee_ids: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    planned_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    planned_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_classified_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    standard_ids: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    process_task_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    # Soft delete: исключён из работы (подсветка чёрной заливкой, можно вернуть)
    is_deleted: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default="0"
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    delete_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    project: Mapped["Project"] = relationship(back_populates="documents")
    stage: Mapped[Optional["Stage"]] = relationship(back_populates="documents")
    kit: Mapped[Optional["Kit"]] = relationship(back_populates="documents")
    section: Mapped[Optional["Section"]] = relationship(back_populates="documents")
    # Operation relationship loaded dynamically to avoid circular imports
    author: Mapped["User"] = relationship(foreign_keys=[author_id])
    checker: Mapped[Optional["User"]] = relationship(foreign_keys=[checker_id])
    approver: Mapped[Optional["User"]] = relationship(foreign_keys=[approver_id])
    locked_by: Mapped[Optional["User"]] = relationship(foreign_keys=[locked_by_id])
    deleted_by: Mapped[Optional["User"]] = relationship(foreign_keys=[deleted_by_id])
    revisions: Mapped[list["Revision"]] = relationship(back_populates="document")
    approval_workflows: Mapped[list["ApprovalWorkflow"]] = relationship(
        back_populates="document"
    )
    # tasks relationship defined in Task model to avoid circular imports

    __table_args__ = (
        Index("idx_documents_operation", "operation_id"),
        Index("ix_doc_author_created", "author_id", "created_at"),
        Index("ix_doc_project_status", "project_id", "status"),
        Index("ix_doc_project_type", "project_id", "doc_type"),
        Index("ix_doc_project_deleted", "project_id", "is_deleted"),
        Index("ix_doc_section", "section_id"),
        Index("ix_doc_status", "status"),
        Index("ix_documents_number", "number"),
        Index("ix_documents_process_task", "process_task_id"),
        # Легаси-индексы из старых миграций — объявлены для совпадения схемы и моделей
        Index("ix_documents_project_id", "project_id"),
        Index("ix_documents_status", "status"),
    )

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, name='{self.name}', status={self.status})>"


class Revision(Base):
    __tablename__ = "revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    number: Mapped[str] = mapped_column(String(10))  # A, B, C... or 0, 1, 2...
    status: Mapped[str] = mapped_column(
        String(50), default="draft"
    )  # draft, review, approved, superseded

    trigger_type: Mapped[Optional[str]] = mapped_column(
        String(50), nullable=True
    )  # customer_comment, internal_review, design_change, error_fix, regulation_update, crs_response
    trigger_source_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    superseded_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    changes_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diff_before: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    diff_after: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    affected_variables: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    affected_documents: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    document: Mapped["Document"] = relationship(back_populates="revisions")
    change_sheet: Mapped[Optional["ChangeSheet"]] = relationship(
        back_populates="revision", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_rev_document_created", "document_id", "created_at"),
        Index("idx_revisions_created_by", "created_by_id"),
        Index("idx_revisions_approved_by", "approved_by_id"),
    )


class ChangeSheet(Base):
    __tablename__ = "change_sheets"

    id: Mapped[int] = mapped_column(primary_key=True)
    revision_id: Mapped[int] = mapped_column(ForeignKey("revisions.id"))
    document_number: Mapped[str] = mapped_column(String(100))
    format: Mapped[str] = mapped_column(String(20), default="A4")
    title: Mapped[str] = mapped_column(String(255), default="Лист изменений")
    table_data: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)
    stamp_entries: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )

    revision: Mapped["Revision"] = relationship(back_populates="change_sheet")


class ApprovalWorkflow(Base):
    __tablename__ = "approval_workflows"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    revision_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("revisions.id"), nullable=True
    )
    route_type: Mapped[str] = mapped_column(String(50))  # KM, PD, AK, EM, etc.
    status: Mapped[str] = mapped_column(
        String(50), default="in_progress"
    )  # in_progress, completed, rejected, escalated
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (Index("idx_approval_workflows_document_id", "document_id"),)

    document: Mapped["Document"] = relationship(back_populates="approval_workflows")
    stages: Mapped[list["ApprovalStage"]] = relationship(
        back_populates="workflow", cascade="all, delete-orphan"
    )


class ApprovalStage(Base):
    __tablename__ = "approval_stages"

    id: Mapped[int] = mapped_column(primary_key=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("approval_workflows.id"))
    stage_id: Mapped[str] = mapped_column(
        String(50)
    )  # author_check, peer_review, project_lead, tech_editor, etc.
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(50))
    required: Mapped[bool] = mapped_column(default=True)
    assigned_to_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, in_progress, approved, rejected, skipped
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sla_hours: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(default=0)

    workflow: Mapped["ApprovalWorkflow"] = relationship(back_populates="stages")


class DocumentDependency(Base):
    __tablename__ = "document_dependencies"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    target_document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    dependency_type: Mapped[str] = mapped_column(
        String(10), default="FS"
    )  # FS, SS, FF, SF
    lag_hours: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )


class ActionTaskStatus(Base):
    """Пользовательские статусы производных задач документооборота."""

    __tablename__ = "action_task_statuses"
    __table_args__ = (
        UniqueConstraint("user_id", "task_key", name="uq_action_task_status_user_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    task_key: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )


class DocumentDelegation(Base):
    """Временное делегирование согласований: user_id → delegate_id до expires_at.

    Пока делегирование активно, делегат может согласовывать документы
    от имени делегирующего и получает напоминания по его документам.
    Авто-возврат — за счёт expires_at: после истечения делегат
    автоматически перестаёт быть согласующим.
    """

    __tablename__ = "document_delegations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delegate_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    created_by_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    delegate: Mapped["User"] = relationship(foreign_keys=[delegate_id])
