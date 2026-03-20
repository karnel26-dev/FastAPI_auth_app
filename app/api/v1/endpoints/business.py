"""
Mock-эндпоинты бизнес-ресурсов.
Реальных таблиц в БД нет — возвращаются статические тестовые данные.
Доступ контролируется RBAC-системой.
"""
import uuid
from fastapi import APIRouter, Depends

from app.models import ActionEnum
from app.core.dependencies import require_permission

router = APIRouter(prefix="/business", tags=["Business Resources (Mock)"])


# ---------------------------------------------------------------------------
# Тестовые данные
# ---------------------------------------------------------------------------

MOCK_DOCUMENTS = [
    {"id": str(uuid.uuid4()), "title": "Q1 Financial Report", "author": "Alice", "status": "final"},
    {"id": str(uuid.uuid4()), "title": "System Architecture Overview", "author": "Bob", "status": "draft"},
    {"id": str(uuid.uuid4()), "title": "HR Policy 2025", "author": "Carol", "status": "final"},
]

MOCK_PROJECTS = [
    {"id": str(uuid.uuid4()), "name": "Project Phoenix", "department": "Engineering", "budget": 120000},
    {"id": str(uuid.uuid4()), "name": "Project Atlas", "department": "Marketing", "budget": 45000},
]

MOCK_REPORTS = [
    {"id": str(uuid.uuid4()), "name": "Sales Summary March", "period": "2026-03", "revenue": 980000},
    {"id": str(uuid.uuid4()), "name": "Customer Churn Analysis", "period": "2026-Q1", "churn_rate": 3.2},
]


# ---------------------------------------------------------------------------
# Документы
# ---------------------------------------------------------------------------

@router.get(
    "/documents",
    dependencies=[Depends(require_permission(ActionEnum.READ, "document"))],
    summary="Список документов (требует read:document)"
)
async def list_documents():
    return {"items": MOCK_DOCUMENTS, "total": len(MOCK_DOCUMENTS)}


@router.post(
    "/documents",
    status_code=201,
    dependencies=[Depends(require_permission(ActionEnum.CREATE, "document"))],
    summary="Создать документ (требует create:document)"
)
async def create_document(body: dict):
    mock_id = str(uuid.uuid4())
    return {"id": mock_id, "message": "Document created (mock)", **body}


@router.put(
    "/documents/{doc_id}",
    dependencies=[Depends(require_permission(ActionEnum.UPDATE, "document"))],
    summary="Обновить документ (требует update:document)"
)
async def update_document(doc_id: str, body: dict):
    return {"id": doc_id, "message": "Document updated (mock)", **body}


@router.delete(
    "/documents/{doc_id}",
    dependencies=[Depends(require_permission(ActionEnum.DELETE, "document"))],
    summary="Удалить документ (требует delete:document)"
)
async def delete_document(doc_id: str):
    return {"id": doc_id, "message": "Document deleted (mock)"}


# ---------------------------------------------------------------------------
# Проекты
# ---------------------------------------------------------------------------

@router.get(
    "/projects",
    dependencies=[Depends(require_permission(ActionEnum.READ, "project"))],
    summary="Список проектов (требует read:project)"
)
async def list_projects():
    return {"items": MOCK_PROJECTS, "total": len(MOCK_PROJECTS)}


@router.post(
    "/projects",
    status_code=201,
    dependencies=[Depends(require_permission(ActionEnum.CREATE, "project"))],
    summary="Создать проект (требует create:project)"
)
async def create_project(body: dict):
    return {"id": str(uuid.uuid4()), "message": "Project created (mock)", **body}


@router.delete(
    "/projects/{project_id}",
    dependencies=[Depends(require_permission(ActionEnum.DELETE, "project"))],
    summary="Удалить проект (требует delete:project)"
)
async def delete_project(project_id: str):
    return {"id": project_id, "message": "Project deleted (mock)"}


# ---------------------------------------------------------------------------
# Отчёты
# ---------------------------------------------------------------------------

@router.get(
    "/reports",
    dependencies=[Depends(require_permission(ActionEnum.READ, "report"))],
    summary="Список отчётов (требует read:report)"
)
async def list_reports():
    return {"items": MOCK_REPORTS, "total": len(MOCK_REPORTS)}


@router.post(
    "/reports",
    status_code=201,
    dependencies=[Depends(require_permission(ActionEnum.CREATE, "report"))],
    summary="Создать отчёт (требует create:report)"
)
async def create_report(body: dict):
    return {"id": str(uuid.uuid4()), "message": "Report created (mock)"}
