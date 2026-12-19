from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.auth.models import AdminRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AdminResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: AdminRole
    is_active: bool
    last_login_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class AdminUserListItem(BaseModel):
    id: int
    full_name: str
    role: AdminRole
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _must_differ_from_current(cls, value: str, info: ValidationInfo) -> str:
        if value == info.data.get("current_password"):
            raise ValueError("كلمة المرور الجديدة يجب أن تختلف عن الحالية")
        return value
