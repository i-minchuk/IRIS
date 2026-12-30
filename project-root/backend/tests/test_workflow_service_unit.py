"""Direct unit tests for WorkflowService with a mocked AsyncSession.

These tests are intentionally fast and do not use TestClient, because
pytest-cov in this project does not collect coverage from the background
threads used by starlette.testclient.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.auth.models import User
from app.modules.workflow.models import (
    ApprovalType,
    AssignmentType,
    WorkflowAuditLog,
    WorkflowComment,
    WorkflowInstance,
    WorkflowRoutingRule,
    WorkflowSignature,
    WorkflowStatus,
    WorkflowStep,
    WorkflowStepStatus,
    WorkflowTemplate,
)
from app.modules.workflow.schemas import (
    ApprovalAction,
    DelegationAction,
    RejectionAction,
    RoutingRuleCreate,
    RoutingRuleUpdate,
    SignAction,
    WorkflowInstanceCreate,
    WorkflowStepSchema,
    WorkflowTemplateCreate,
    WorkflowTemplateUpdate,
)
from app.modules.workflow.service import WorkflowService


def _result(
    scalar_one_or_none=None,
    scalars=None,
    mappings=None,
    scalar=0,
    all_data=None,
    first=None,
):
    r = MagicMock()
    r.scalar_one_or_none.return_value = scalar_one_or_none
    r.scalar_one.return_value = (
        scalar_one_or_none if scalar_one_or_none is not None else scalar
    )
    r.scalar.return_value = scalar
    r.scalars.return_value.all.return_value = scalars or []
    r.mappings.return_value.all.return_value = mappings or []
    r.all.return_value = all_data or []
    r.first.return_value = first
    return r


def _valid_step_schema(step_id: str = "s1", name: str = "Step 1", role: str = "engineer"):
    return {
        "id": step_id,
        "name": name,
        "role": role,
        "assignment_type": "any_of",
        "approval_type": "approve",
        "deadline_hours": 24,
        "auto_transition": {"on_approve": "complete"},
    }


def _user(user_id: int, role: str = "engineer", full_name: str = "User"):
    return User(
        id=user_id,
        email=f"{user_id}@test.com",
        username=f"user{user_id}",
        hashed_password="test",
        full_name=full_name,
        role=role,
        is_active=True,
        is_superuser=False,
        email_notifications_enabled=False,
    )


def _template(
    tpl_id: int = 1,
    code: str = "tpl",
    steps_schema=None,
    is_active: bool = True,
    is_default: bool = False,
):
    t = MagicMock(spec=WorkflowTemplate)
    t.id = tpl_id
    t.code = code
    t.name = f"Template {code}"
    t.description = "desc"
    t.steps_schema = steps_schema or [_valid_step_schema("s1"), _valid_step_schema("s2", role="admin")]
    t.is_active = is_active
    t.is_default = is_default
    t.created_by = 1
    t.created_at = datetime.now(timezone.utc)
    t.updated_at = datetime.now(timezone.utc)
    return t


def _instance(inst_id: int = 1, status=WorkflowStatus.RUNNING, steps=None):
    i = MagicMock(spec=WorkflowInstance)
    i.id = inst_id
    i.template_id = 1
    i.document_id = 1
    i.document_revision = None
    i.document_name = "Doc"
    i.project_id = 1
    i.launch_comment = None
    i.started_by = 1
    i.status = status
    i.started_at = datetime.now(timezone.utc)
    i.completed_at = None
    i.current_step_id = 10
    i.document_changed = False
    i.created_at = datetime.now(timezone.utc)
    i.updated_at = datetime.now(timezone.utc)
    i.steps = steps or []
    return i


def _step(
    step_id: int,
    instance_id: int = 1,
    status=WorkflowStepStatus.IN_PROGRESS,
    order_index: int = 0,
    assignees=None,
    deadline_hours: int = 24,
    auto_transition=None,
):
    s = MagicMock(spec=WorkflowStep)
    s.id = step_id
    s.instance_id = instance_id
    s.step_key = f"step_{step_id}"
    s.step_name = f"Step {step_id}"
    s.role = "engineer"
    s.assignment_type = AssignmentType.ANY_OF
    s.approval_type = ApprovalType.APPROVE
    s.deadline_hours = deadline_hours
    s.order_index = order_index
    s.auto_transition = auto_transition or {"on_approve": "next"}
    s.status = status
    s.assigned_at = datetime.now(timezone.utc) - timedelta(hours=1)
    s.completed_at = None
    s.completed_by = None
    s.assignees = [] if assignees is None else assignees
    s.is_delegated = False
    s.signed_by = None
    s.signed_at = None
    s.escalated_at = None
    s.reminded_at = None
    s.instance = _instance(instance_id)
    return s


def _rule(rule_id: int = 1, template_id: int = 1, priority: int = 0):
    r = MagicMock(spec=WorkflowRoutingRule)
    r.id = rule_id
    r.name = "rule"
    r.project_id = None
    r.doc_type = None
    r.discipline = None
    r.template_id = template_id
    r.priority = priority
    r.is_active = True
    r.template = _template(template_id)
    r.project = None
    r.created_at = datetime.now(timezone.utc)
    return r


def _patch_gamification(monkeypatch):
    """Replace GamificationService so workflow actions don't hit the DB."""
    mock_cls = MagicMock()
    mock_svc = MagicMock()
    mock_svc.award_event = AsyncMock()
    mock_svc.notif_repo.create = AsyncMock()
    mock_svc.badge_repo.get_user_badges = AsyncMock(return_value=[])
    mock_svc.badge_repo.award_badge = AsyncMock()
    mock_cls.return_value = mock_svc
    monkeypatch.setattr("app.modules.gamification.service.GamificationService", mock_cls)
    return mock_cls, mock_svc


@pytest.fixture
def svc():
    db = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.delete = AsyncMock()
    db.execute = AsyncMock()
    db.get = AsyncMock(return_value=None)
    return WorkflowService(db), db


@pytest.mark.asyncio
async def test_create_template_success(svc):
    s, db = svc
    data = WorkflowTemplateCreate(
        name="T",
        code="t_one",
        description="d",
        steps_schema=[WorkflowStepSchema(**_valid_step_schema())],
        is_default=False,
    )
    tpl = await s.create_template(data, created_by=1)
    assert tpl is not None
    db.add.assert_called_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_create_template_db_error(svc):
    s, db = svc
    db.commit.side_effect = Exception("db fail")
    data = WorkflowTemplateCreate(
        name="T",
        code="t_one",
        description="d",
        steps_schema=[WorkflowStepSchema(**_valid_step_schema())],
        is_default=False,
    )
    with pytest.raises(Exception):
        await s.create_template(data, created_by=1)


@pytest.mark.asyncio
async def test_get_template_by_code(svc):
    s, db = svc
    tpl = _template()
    db.execute.return_value = _result(scalar_one_or_none=tpl)
    assert await s.get_template_by_code("t1") is tpl


@pytest.mark.asyncio
async def test_get_templates_active_only(svc):
    s, db = svc
    tpl = _template()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[tpl]),
    ]
    templates, total = await s.get_templates(active_only=True)
    assert total == 1
    assert templates == [tpl]


@pytest.mark.asyncio
async def test_update_template_success(svc):
    s, db = svc
    tpl = _template()
    db.execute.return_value = _result(scalar_one_or_none=tpl)
    updated = await s.update_template(1, WorkflowTemplateUpdate(name="New"))
    assert updated is tpl
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_template_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    assert await s.update_template(1, WorkflowTemplateUpdate(name="New")) is None


@pytest.mark.asyncio
async def test_delete_template_success(svc):
    s, db = svc
    tpl = _template()
    db.execute.return_value = _result(scalar_one_or_none=tpl)
    assert await s.delete_template(1) is True


@pytest.mark.asyncio
async def test_delete_template_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    assert await s.delete_template(1) is False


@pytest.mark.asyncio
async def test_create_instance_template_not_found(svc):
    s, db = svc
    db.execute.return_value = _result(scalar_one_or_none=None)
    data = WorkflowInstanceCreate(template_id=1, document_id=1)
    with pytest.raises(Exception):
        await s.create_instance(data, started_by=1)


@pytest.mark.asyncio
async def test_create_instance_active_conflict(svc):
    s, db = svc
    tpl = _template()
    db.execute.side_effect = [
        _result(scalar_one_or_none=tpl),
        _result(scalar_one_or_none=MagicMock()),  # active instance exists
    ]
    data = WorkflowInstanceCreate(template_id=1, document_id=1)
    with pytest.raises(Exception):
        await s.create_instance(data, started_by=1)


@pytest.mark.asyncio
async def test_create_instance_with_role_assignees(svc, monkeypatch):
    s, db = svc
    tpl = _template(steps_schema=[_valid_step_schema()])
    user = _user(2)
    db.execute.side_effect = [
        _result(scalar_one_or_none=tpl),
        _result(first=None),  # no active instance
        _result(scalars=[user]),  # role users
        _result(scalars=[]),  # final steps query for notification
    ]
    db.get.return_value = user
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_workflow_started", AsyncMock()
    )
    # Геймификация не должна трогать мок-сессию в этом тесте
    gam_cls = MagicMock()
    gam_cls.return_value.award_event = AsyncMock()
    monkeypatch.setattr(
        "app.modules.gamification.service.GamificationService", gam_cls
    )
    data = WorkflowInstanceCreate(template_id=1, document_id=1)
    inst = await s.create_instance(data, started_by=1)
    assert inst is not None


@pytest.mark.asyncio
async def test_get_instance(svc):
    s, db = svc
    inst = _instance()
    step = _step(10)
    db.execute.side_effect = [
        _result(scalar_one_or_none=inst),
        _result(scalars=[step]),
    ]
    got = await s.get_instance(1)
    assert got is inst
    assert got.steps_list == [step]


@pytest.mark.asyncio
async def test_get_instances_with_filters(svc):
    s, db = svc
    inst = _instance()
    db.execute.side_effect = [
        _result(scalar=1),
        _result(scalars=[inst]),
    ]
    instances, total = await s.get_instances(
        status="running", document_id=1, project_id=1, assigned_to=2
    )
    assert total == 1
    assert instances == [inst]


@pytest.mark.asyncio
async def test_cancel_instance_success(svc):
    s, db = svc
    inst = _instance(status=WorkflowStatus.RUNNING)
    db.get.return_value = inst
    assert await s.cancel_instance(1, user_id=1, is_admin=True) is True
    assert inst.status == WorkflowStatus.CANCELLED


@pytest.mark.asyncio
async def test_cancel_instance_wrong_status(svc):
    s, db = svc
    inst = _instance(status=WorkflowStatus.COMPLETED)
    db.get.return_value = inst
    with pytest.raises(Exception):
        await s.cancel_instance(1, user_id=1)


@pytest.mark.asyncio
async def test_cancel_instance_not_initiator(svc):
    s, db = svc
    inst = _instance(status=WorkflowStatus.RUNNING)
    inst.started_by = 99
    db.get.return_value = inst
    with pytest.raises(Exception):
        await s.cancel_instance(1, user_id=1, is_admin=False)


@pytest.mark.asyncio
async def test_approve_step_to_next(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    inst = _instance()
    next_step = _step(11, order_index=1)
    db.get.side_effect = [step, inst]
    db.execute.return_value = _result(scalar_one_or_none=next_step)
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_approved", AsyncMock()
    )
    _patch_gamification(monkeypatch)
    returned_step, returned_next = await s.approve_step(
        10, 1, ApprovalAction(comment="ok")
    )
    assert returned_step is step
    assert returned_next is next_step


@pytest.mark.asyncio
async def test_approve_step_completes_workflow(svc, monkeypatch):
    s, db = svc
    step = _step(10, auto_transition={"on_approve": "complete"})
    inst = _instance()
    db.get.side_effect = [step, inst]
    db.execute.return_value = _result(scalar_one_or_none=None)
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_approved", AsyncMock()
    )
    _patch_gamification(monkeypatch)
    returned_step, returned_next = await s.approve_step(
        10, 1, ApprovalAction(comment="ok")
    )
    assert returned_next is None
    assert inst.status == WorkflowStatus.COMPLETED


@pytest.mark.asyncio
async def test_approve_step_not_in_progress(svc):
    s, db = svc
    step = _step(10, status=WorkflowStepStatus.APPROVED)
    db.get.return_value = step
    with pytest.raises(Exception):
        await s.approve_step(10, 1, ApprovalAction(comment="ok"))


@pytest.mark.asyncio
async def test_reject_step_return_to_author(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    first_step = _step(9, order_index=0)
    inst = _instance()
    db.get.side_effect = [step, inst]
    db.execute.return_value = _result(scalar_one_or_none=first_step)
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_rejected", AsyncMock()
    )
    returned = await s.reject_step(
        10, 1, RejectionAction(reason="no", return_to_author=True)
    )
    assert returned is first_step


@pytest.mark.asyncio
async def test_reject_step_stay_current(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    inst = _instance()
    db.get.side_effect = [step, inst]
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_rejected", AsyncMock()
    )
    returned = await s.reject_step(
        10, 1, RejectionAction(reason="no", return_to_author=False)
    )
    assert returned is step
    assert step.status == WorkflowStepStatus.IN_PROGRESS


@pytest.mark.asyncio
async def test_delegate_step_success(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    delegatee = _user(2)
    inst = _instance()
    db.get.side_effect = [step, delegatee, inst]
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_delegated", AsyncMock()
    )
    result = await s.delegate_step(
        10, 1, DelegationAction(delegate_to=2, reason="vacation")
    )
    assert result is step
    assert delegatee in step.assignees


@pytest.mark.asyncio
async def test_delegate_step_user_not_found(svc):
    s, db = svc
    step = _step(10)
    db.get.side_effect = [step, None]
    with pytest.raises(Exception):
        await s.delegate_step(10, 1, DelegationAction(delegate_to=2, reason="vacation"))


@pytest.mark.asyncio
async def test_sign_and_approve_step(svc, monkeypatch):
    s, db = svc
    step = _step(10, auto_transition={"on_approve": "complete"})
    user = _user(1)
    inst = _instance()
    db.get.side_effect = [step, user, inst]
    db.execute.return_value = _result(scalar_one_or_none=None)
    monkeypatch.setattr(
        "app.modules.workflow.service.notify_step_approved", AsyncMock()
    )
    _patch_gamification(monkeypatch)
    returned_step, returned_next, signature_hash = await s.sign_and_approve_step(
        10, 1, SignAction(comment="signed", ip_address="127.0.0.1")
    )
    assert returned_step is step
    assert returned_next is None
    assert signature_hash


@pytest.mark.asyncio
async def test_get_step_signatures(svc):
    s, db = svc
    sig = MagicMock(spec=WorkflowSignature)
    sig.id = 1
    sig.step_id = 10
    sig.user_id = 1
    sig.user = _user(1)
    sig.signature_hash = "abc"
    sig.ip_address = "127.0.0.1"
    sig.user_agent = "test"
    sig.signed_at = datetime.now(timezone.utc)
    db.execute.return_value = _result(scalars=[sig])
    sigs = await s.get_step_signatures(10)
    assert sigs == [sig]


@pytest.mark.asyncio
async def test_create_comment_and_get_comments(svc):
    s, db = svc
    cmt = MagicMock(spec=WorkflowComment)
    cmt.id = 1
    cmt.step_id = 10
    cmt.user_id = 1
    cmt.text = "text"
    cmt.page_number = 1
    cmt.coordinates = {"x": 0}
    cmt.created_at = datetime.now(timezone.utc)
    db.add.return_value = None
    db.refresh.return_value = None
    created = await s.create_comment(
        step_id=10, user_id=1, text="text", page_number=1, coordinates={"x": 0}
    )
    assert created is not None
    db.execute.return_value = _result(scalars=[cmt])
    comments = await s.get_comments(10)
    assert comments == [cmt]


@pytest.mark.asyncio
async def test_get_audit_log(svc):
    s, db = svc
    log = MagicMock(spec=WorkflowAuditLog)
    log.id = 1
    db.execute.return_value = _result(scalars=[log])
    logs = await s.get_audit_log(1)
    assert logs == [log]


@pytest.mark.asyncio
async def test_routing_rules_crud_and_match(svc):
    s, db = svc
    tpl = _template(1)
    rule = _rule(1, template_id=1, priority=5)
    rule.project_id = 1
    # create: get_template (execute), _get_routing_rule_eager (execute)
    db.execute.side_effect = [
        _result(scalar_one_or_none=tpl),
        _result(scalar_one_or_none=rule),
    ]
    created = await s.create_routing_rule(
        RoutingRuleCreate(name="r", template_id=1, priority=5)
    )
    assert created is not None

    # match: list_routing_rules -> execute scalars
    db.execute.side_effect = [
        _result(scalars=[rule]),
    ]
    matched = await s.match_routing_rule(project_id=1)
    assert matched is rule

    db.get.return_value = rule
    assert await s.delete_routing_rule(1) is True


@pytest.mark.asyncio
async def test_update_routing_rule_not_found(svc):
    s, db = svc
    db.get.return_value = None
    assert await s.update_routing_rule(1, RoutingRuleUpdate(name="x")) is None


@pytest.mark.asyncio
async def test_check_overdue_steps(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    step.assigned_at = datetime.now(timezone.utc) - timedelta(hours=48)
    step.deadline_hours = 1
    step.escalated_at = None
    inst = _instance()
    step.instance = inst
    admin_user = _user(2, role="admin")
    db.execute.side_effect = [
        _result(scalars=[step]),  # overdue steps
        _result(scalars=[admin_user]),  # admins
    ]
    monkeypatch.setattr(
        "app.modules.workflow.notifications.notify_step_overdue", AsyncMock()
    )
    monkeypatch.setattr(
        "app.modules.workflow.notifications.notify_step_escalated", AsyncMock()
    )
    result = await s.check_overdue_steps()
    assert result["checked"] == 1


@pytest.mark.asyncio
async def test_check_upcoming_deadlines(svc, monkeypatch):
    s, db = svc
    step = _step(10)
    step.assigned_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    step.deadline_hours = 1
    step.reminded_at = None
    inst = _instance()
    step.instance = inst
    db.execute.return_value = _result(scalars=[step])
    monkeypatch.setattr(
        "app.modules.workflow.notifications.notify_step_deadline_soon", AsyncMock()
    )
    result = await s.check_upcoming_deadlines()
    assert result["checked"] == 1


@pytest.mark.asyncio
async def test_get_my_tasks(svc):
    s, db = svc
    step = _step(10)
    step.instance = _instance()
    step.instance.template = _template()
    db.execute.return_value = _result(scalars=[step])
    tasks = await s.get_my_tasks(1)
    assert len(tasks) == 1


@pytest.mark.asyncio
async def test_get_deadline_overview(svc):
    s, db = svc
    step = _step(10)
    step.instance = _instance()
    step.instance.template = _template()
    db.execute.return_value = _result(scalars=[step])
    db.execute.return_value = _result(scalars=[])
    overview = await s.get_deadline_overview()
    assert "rows" in overview


@pytest.mark.asyncio
async def test_serialize_instance(svc):
    s, db = svc
    inst = _instance()
    step = _step(10)
    db.get.return_value = _template()
    db.execute.side_effect = [
        _result(scalars=[step]),  # steps
        _result(all_data=[]),  # comment count
    ]
    serialized = await s.serialize_instance(inst)
    assert serialized.id == inst.id
