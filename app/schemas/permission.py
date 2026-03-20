import uuid
from typing import Optional
from pydantic import BaseModel

from app.models.enums import ActionEnum


class PermissionCreate(BaseModel):
    action:      ActionEnum
    resource_id: uuid.UUID
    description: Optional[str] = None


class PermissionResponse(BaseModel):
    id:          uuid.UUID
    action:      ActionEnum
    resource_id: uuid.UUID
    description: Optional[str]

    model_config = {"from_attributes": True}
