from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field, model_validator


class UserRegister(BaseModel):
    first_name:      str           = Field(..., min_length=1, max_length=100)
    last_name:       str           = Field(..., min_length=1, max_length=100)
    middle_name:     Optional[str] = Field(None, max_length=100)
    email:           EmailStr
    password:        str           = Field(..., min_length=8)
    password_confirm: str

    @model_validator(mode="after")
    def passwords_match(self) -> "UserRegister":
        if self.password != self.password_confirm:
            raise ValueError("Passwords do not match")
        return self


class UserUpdate(BaseModel):
    first_name:  Optional[str]      = Field(None, min_length=1, max_length=100)
    last_name:   Optional[str]      = Field(None, min_length=1, max_length=100)
    middle_name: Optional[str]      = Field(None, max_length=100)
    email:       Optional[EmailStr] = None


class UserResponse(BaseModel):
    id:          uuid.UUID
    first_name:  str
    last_name:   str
    middle_name: Optional[str]
    email:       str
    is_active:   bool
    created_at:  datetime

    model_config = {"from_attributes": True}


class UserWithRoles(UserResponse):
    roles: List[str] = []
