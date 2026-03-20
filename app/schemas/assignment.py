import uuid
from typing import Optional
from pydantic import BaseModel

from app.models.enums import PermissionEffect


class AssignRoleToUser(BaseModel):
    user_id: uuid.UUID
    role_id: uuid.UUID


class AssignPermissionToRole(BaseModel):
    role_id:       uuid.UUID
    permission_id: uuid.UUID


class AssignDirectPermission(BaseModel):
    user_id:       uuid.UUID
    permission_id: uuid.UUID
    effect:        PermissionEffect = PermissionEffect.ALLOW
    reason:        Optional[str]    = None
