from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.endpoints import archive as archive_router
from app.core.config import settings
from app.core.permissions import has_permission, require_permission
from app.modules.ai.router import router as ai_chatbot_router
from app.modules.analytics import router as analytics_router
from app.modules.audit import router as audit_router
from app.modules.auth import router as auth_router
from app.modules.auth.deps import get_current_active_user
from app.modules.auth.models import User
from app.modules.calendar import router as calendar_router
from app.modules.chat import router as chat_router
from app.modules.collaboration import router as collaboration_router
from app.modules.documents.router import router as documents_router
from app.modules.employees.router import router as employees_router
from app.modules.gamification import router as gamification_router
from app.modules.integrations.router import router as integrations_router
from app.modules.monitoring.router import router as monitoring_router
from app.modules.notifications import router as notifications_router
from app.modules.production.router import router as production_router
from app.modules.projects import router as projects_router
from app.modules.references.router import router as references_router
from app.modules.releases.router import router as releases_router
from app.modules.remarks import router as remarks_router
from app.modules.reports import router as reports_router
from app.modules.resources import router as resources_router
from app.modules.search.router import router as search_router
from app.modules.srm.router import router as srm_router
from app.modules.support.router import router as support_router
from app.modules.tasks import router as tasks_router
from app.modules.tenders import router as tenders_router
from app.modules.tenders.router_extended import router as tenders_extended_router
from app.modules.time_tracking import router as time_tracking_router
from app.modules.variables import router as variables_router
from app.modules.workflow.router import router as workflow_router

api_router = APIRouter()

api_router.include_router(
    auth_router, prefix=f"{settings.API_V1_STR}/auth", tags=["Auth"]
)
api_router.include_router(
    gamification_router,
    prefix=f"{settings.API_V1_STR}/gamification",
    tags=["Gamification"],
)
api_router.include_router(
    notifications_router,
    prefix=f"{settings.API_V1_STR}/notifications",
    tags=["Notifications"],
)
api_router.include_router(
    projects_router,
    prefix=f"{settings.API_V1_STR}/projects",
    tags=["Projects"],
    dependencies=[Depends(require_permission("projects.read"))],
)
api_router.include_router(
    tasks_router, prefix=f"{settings.API_V1_STR}/tasks", tags=["Tasks"]
)
api_router.include_router(
    documents_router,
    prefix=f"{settings.API_V1_STR}/documents",
    tags=["Documents"],
    dependencies=[Depends(require_permission("documents.read"))],
)
api_router.include_router(
    variables_router, prefix=f"{settings.API_V1_STR}/variables", tags=["Variables"]
)
api_router.include_router(
    time_tracking_router,
    prefix=f"{settings.API_V1_STR}/time-tracking",
    tags=["Time Tracking"],
)
api_router.include_router(
    tenders_router,
    prefix=f"{settings.API_V1_STR}/tenders",
    tags=["Tenders"],
    dependencies=[Depends(require_permission("tenders.read"))],
)
api_router.include_router(
    tenders_extended_router,
    prefix=f"{settings.API_V1_STR}/tenders",
    tags=["Tenders Extended"],
    dependencies=[Depends(require_permission("tenders.read"))],
)
# Проекты из выигранных тендеров для МТО — отдельным префиксом /srm,
# без гард tenders.read и _require_srm_access: эндпоинт проверяет права сам.
from app.modules.tenders.router_projects import (  # noqa: E402
    router as tenders_projects_router,
)

api_router.include_router(
    tenders_projects_router,
    prefix=f"{settings.API_V1_STR}/srm",
    tags=["SRM"],
)
api_router.include_router(
    analytics_router,
    prefix=f"{settings.API_V1_STR}/analytics",
    tags=["Analytics"],
    dependencies=[Depends(require_permission("analytics.read"))],
)
api_router.include_router(
    resources_router, prefix=f"{settings.API_V1_STR}/resources", tags=["Resources"]
)
api_router.include_router(
    collaboration_router,
    prefix=f"{settings.API_V1_STR}/collaboration",
    tags=["Collaboration"],
)
api_router.include_router(
    archive_router.router,
    prefix=f"{settings.API_V1_STR}/archive",
    tags=["Archive"],
    dependencies=[Depends(require_permission("archive.read"))],
)
api_router.include_router(
    workflow_router,
    prefix=f"{settings.API_V1_STR}/workflows",
    tags=["Workflows"],
    dependencies=[Depends(require_permission("workflow.read"))],
)
api_router.include_router(
    remarks_router,
    prefix=f"{settings.API_V1_STR}/remarks",
    tags=["Remarks"],
    dependencies=[Depends(require_permission("remarks.read"))],
)
api_router.include_router(
    audit_router,
    prefix=f"{settings.API_V1_STR}/audit",
    tags=["Audit"],
    dependencies=[Depends(require_permission("audit.read"))],
)
api_router.include_router(
    calendar_router, prefix=f"{settings.API_V1_STR}/calendar", tags=["Calendar"]
)
api_router.include_router(
    chat_router, prefix=f"{settings.API_V1_STR}/chat", tags=["Chat"]
)
api_router.include_router(
    reports_router,
    prefix=f"{settings.API_V1_STR}/reports",
    tags=["Reports"],
    dependencies=[Depends(require_permission("reports.read"))],
)
api_router.include_router(
    references_router,
    prefix=f"{settings.API_V1_STR}/references",
    tags=["References"],
    dependencies=[Depends(require_permission("references.read"))],
)
api_router.include_router(
    ai_chatbot_router,
    prefix=f"{settings.API_V1_STR}/ai",
    tags=["AI"],
    dependencies=[Depends(require_permission("ai.read"))],
)
api_router.include_router(
    integrations_router,
    prefix=f"{settings.API_V1_STR}/integrations",
    tags=["Integrations"],
)
api_router.include_router(monitoring_router, prefix="/monitoring", tags=["Monitoring"])
api_router.include_router(
    releases_router, prefix=f"{settings.API_V1_STR}/releases", tags=["Releases"]
)
api_router.include_router(
    support_router, prefix=f"{settings.API_V1_STR}/support", tags=["Support"]
)


async def _require_srm_access(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Доступ к SRM: полный — с srm.read; заявки на выдачу — у ПТО/кладовщика/монтажника."""
    if (
        has_permission(current_user, "srm.read")
        or has_permission(current_user, "srm.issues.pto")
        or has_permission(current_user, "srm.receipt.write")
        or has_permission(current_user, "srm.issues.installer")
    ):
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Недостаточно прав доступа для этого раздела",
    )


api_router.include_router(
    srm_router,
    prefix=f"{settings.API_V1_STR}/srm",
    tags=["SRM"],
    dependencies=[Depends(_require_srm_access)],
)
api_router.include_router(
    production_router,
    prefix=f"{settings.API_V1_STR}/production",
    tags=["Production"],
    dependencies=[Depends(require_permission("production.read"))],
)
api_router.include_router(
    employees_router, prefix=f"{settings.API_V1_STR}/employees", tags=["Employees"]
)

api_router.include_router(
    search_router,
    prefix=f"{settings.API_V1_STR}/search",
    tags=["Search"],
)
