"""
Эндпоинты управления RBAC-системой.
Все маршруты доступны только пользователям с ролью 'admin'.
"""
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.models import (
    User, Role, Permission, Resource,
    UserRole, RolePermission, UserPermission, ActionEnum
)
from app.schemas import (
    RoleCreate, RoleResponse, RoleWithPermissions,
    ResourceCreate, ResourceResponse,
    PermissionCreate, PermissionResponse,
    AssignRoleToUser, AssignPermissionToRole, AssignDirectPermission,
    UserResponse, MessageResponse,
)
from app.services.authorization_service import AuthorizationService
from app.core.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/admin", tags=["Admin"])
admin_dep = Depends(require_admin())


# ---------------------------------------------------------------------------
# Пользователи (вид администратора)
# ---------------------------------------------------------------------------

@router.get("/users", response_model=List[UserResponse], dependencies=[admin_dep])
async def list_users(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    """Получить список всех пользователей."""
    from app.services.user_service import UserService
    return await UserService.get_all(db, skip=skip, limit=limit)


@router.get("/users/{user_id}", response_model=UserResponse, dependencies=[admin_dep])
async def get_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Получить пользователя по UUID."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ---------------------------------------------------------------------------
# Роли
# ---------------------------------------------------------------------------

@router.get("/roles", response_model=List[RoleResponse], dependencies=[admin_dep])
async def list_roles(db: AsyncSession = Depends(get_db)):
    """Получить список всех ролей."""
    result = await db.execute(select(Role))
    return list(result.scalars().all())


@router.post("/roles", response_model=RoleResponse, status_code=201, dependencies=[admin_dep])
async def create_role(data: RoleCreate, db: AsyncSession = Depends(get_db)):
    """Создать новую роль."""
    existing = await db.execute(select(Role).where(Role.name == data.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Role already exists")
    role = Role(name=data.name, description=data.description)
    db.add(role)
    await db.flush()
    await db.refresh(role)
    return role


@router.delete("/roles/{role_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def delete_role(role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Удалить роль. Системные роли (is_system=True) удалить нельзя."""
    result = await db.execute(select(Role).where(Role.id == role_id))
    role = result.scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.is_system:
        raise HTTPException(status_code=400, detail="Cannot delete system role")
    await db.delete(role)
    await db.flush()
    return MessageResponse(message=f"Role '{role.name}' deleted")


# ---------------------------------------------------------------------------
# Ресурсы
# ---------------------------------------------------------------------------

@router.get("/resources", response_model=List[ResourceResponse], dependencies=[admin_dep])
async def list_resources(db: AsyncSession = Depends(get_db)):
    """Получить список всех ресурсов."""
    result = await db.execute(select(Resource))
    return list(result.scalars().all())


@router.post("/resources", response_model=ResourceResponse, status_code=201, dependencies=[admin_dep])
async def create_resource(data: ResourceCreate, db: AsyncSession = Depends(get_db)):
    """Создать новый тип ресурса."""
    existing = await db.execute(select(Resource).where(Resource.name == data.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Resource already exists")
    resource = Resource(name=data.name, description=data.description)
    db.add(resource)
    await db.flush()
    await db.refresh(resource)
    return resource


# ---------------------------------------------------------------------------
# Разрешения
# ---------------------------------------------------------------------------

@router.get("/permissions", response_model=List[PermissionResponse], dependencies=[admin_dep])
async def list_permissions(db: AsyncSession = Depends(get_db)):
    """Получить список всех разрешений."""
    result = await db.execute(select(Permission))
    return list(result.scalars().all())


@router.post("/permissions", response_model=PermissionResponse, status_code=201, dependencies=[admin_dep])
async def create_permission(data: PermissionCreate, db: AsyncSession = Depends(get_db)):
    """Создать новое разрешение (действие на ресурс)."""
    # Проверяем существование ресурса
    res = await db.execute(select(Resource).where(Resource.id == data.resource_id))
    if not res.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Resource not found")
    perm = Permission(action=data.action, resource_id=data.resource_id, description=data.description)
    db.add(perm)
    await db.flush()
    await db.refresh(perm)
    return perm


# ---------------------------------------------------------------------------
# Назначения: Роль ↔ Разрешение
# ---------------------------------------------------------------------------

@router.post("/roles/{role_id}/permissions/{permission_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def add_permission_to_role(role_id: uuid.UUID, permission_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Добавить разрешение к роли."""
    await AuthorizationService.assign_permission_to_role(db, role_id, permission_id)
    return MessageResponse(message="Permission assigned to role")


@router.delete("/roles/{role_id}/permissions/{permission_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def remove_permission_from_role(role_id: uuid.UUID, permission_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Убрать разрешение из роли."""
    await AuthorizationService.remove_permission_from_role(db, role_id, permission_id)
    return MessageResponse(message="Permission removed from role")


# ---------------------------------------------------------------------------
# Назначения: Пользователь ↔ Роль
# ---------------------------------------------------------------------------

@router.post("/users/{user_id}/roles/{role_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def assign_role(user_id: uuid.UUID, role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Назначить роль пользователю."""
    await AuthorizationService.assign_role_to_user(db, user_id, role_id)
    return MessageResponse(message="Role assigned to user")


@router.delete("/users/{user_id}/roles/{role_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def remove_role(user_id: uuid.UUID, role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Снять роль с пользователя."""
    await AuthorizationService.remove_role_from_user(db, user_id, role_id)
    return MessageResponse(message="Role removed from user")


# ---------------------------------------------------------------------------
# Прямые переопределения разрешений пользователя
# ---------------------------------------------------------------------------

@router.post("/users/{user_id}/permissions", response_model=MessageResponse, dependencies=[admin_dep])
async def set_direct_permission(user_id: uuid.UUID, data: AssignDirectPermission, db: AsyncSession = Depends(get_db)):
    """Установить прямое переопределение разрешения для пользователя (allow или deny)."""
    await AuthorizationService.set_direct_permission(
        db, user_id, data.permission_id, data.effect, data.reason
    )
    return MessageResponse(message=f"Direct permission set ({data.effect.value})")


@router.delete("/users/{user_id}/permissions/{permission_id}", response_model=MessageResponse, dependencies=[admin_dep])
async def remove_direct_permission(user_id: uuid.UUID, permission_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Удалить прямое переопределение разрешения."""
    await AuthorizationService.remove_direct_permission(db, user_id, permission_id)
    return MessageResponse(message="Direct permission removed")
