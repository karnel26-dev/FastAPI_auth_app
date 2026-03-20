import uuid
from typing import Optional, List
from pydantic import BaseModel, Field

from app.schemas.permission import PermissionResponse


class RoleCreate(BaseModel):
    name:        str           = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class RoleResponse(BaseModel):
    id:          uuid.UUID
    name:        str
    description: Optional[str]
    is_system:   bool

    model_config = {"from_attributes": True}


class RoleWithPermissions(RoleResponse):
    permissions: List[PermissionResponse] = []
