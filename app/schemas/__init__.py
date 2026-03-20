"""
Реэкспорт всех схем, чтобы можно было писать:

    from app.schemas import UserRegister, TokenResponse, RoleCreate, ...
"""

from app.schemas.user import UserRegister, UserUpdate, UserResponse, UserWithRoles
from app.schemas.token import LoginRequest, TokenResponse, RefreshRequest
from app.schemas.resource import ResourceCreate, ResourceResponse
from app.schemas.permission import PermissionCreate, PermissionResponse
from app.schemas.role import RoleCreate, RoleResponse, RoleWithPermissions
from app.schemas.assignment import AssignRoleToUser, AssignPermissionToRole, AssignDirectPermission
from app.schemas.common import MessageResponse, ErrorResponse

__all__ = [
    # пользователь
    "UserRegister",
    "UserUpdate",
    "UserResponse",
    "UserWithRoles",
    # токены / аутентификация
    "LoginRequest",
    "TokenResponse",
    "RefreshRequest",
    # ресурс
    "ResourceCreate",
    "ResourceResponse",
    # разрешение
    "PermissionCreate",
    "PermissionResponse",
    # роль
    "RoleCreate",
    "RoleResponse",
    "RoleWithPermissions",
    # назначения
    "AssignRoleToUser",
    "AssignPermissionToRole",
    "AssignDirectPermission",
    # общие
    "MessageResponse",
    "ErrorResponse",
]
