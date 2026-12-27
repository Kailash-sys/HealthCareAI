from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field

RoleLiteral = Literal["patient", "caregiver", "doctor"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    role: RoleLiteral = "patient"
    full_name: str = Field(default="", max_length=150)
    phone: str = Field(default="", max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    message: str
    access_token: str | None = None
    user_id: str | None = None
    email: str | None = None
    role: RoleLiteral = "patient"


class AccountProfile(BaseModel):
    id: str
    email: str = ""
    full_name: str = ""
    phone: str = ""
    role: RoleLiteral = "patient"
    age: int | None = None
    gender: str = ""
    address: str = ""
    created_at: str | None = None
    updated_at: str | None = None


class AccountProfileResponse(BaseModel):
    message: str
    profile: AccountProfile


class AccountProfileUpdate(BaseModel):
    """
    Self-service profile update.
    `extra="forbid"` ensures clients cannot inject or modify `role` or `id`.
    """
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=20)
    age: int | None = Field(default=None, ge=0, le=150)
    gender: str | None = Field(default=None, min_length=1, max_length=50)
    address: str | None = Field(default=None, min_length=1, max_length=500)
