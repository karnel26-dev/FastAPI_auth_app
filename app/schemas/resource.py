import uuid
from typing import Optional
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    name:        str           = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None


class ResourceResponse(BaseModel):
    id:          uuid.UUID
    name:        str
    description: Optional[str]

    model_config = {"from_attributes": True}
