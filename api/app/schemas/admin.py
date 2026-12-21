from datetime import date, datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.models.user import UserRole
from app.schemas.auth import UserPublic
from app.schemas.common import StrictORMResponse, StrictSchema


class AdminUserCreateRequest(StrictSchema):
    email: EmailStr
    full_name: str | None = Field(default=None, max_length=120)
    role: UserRole = UserRole.MEMBRO
    is_active: bool = True

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AdminUserUpdateRequest(StrictSchema):
    role: UserRole | None = None
    is_active: bool | None = None


class AdminUserItem(UserPublic):
    is_protected_owner: bool = False


class AdminUsersListResponse(StrictSchema):
    total: int
    items: list[AdminUserItem] = Field(default_factory=list)


class EditionPublic(StrictORMResponse):
    id: UUID
    code: str
    title: str
    status: str
    minicursos_vacancies: int
    extensivo_vacancies_each: int
    registration_open: bool
    exam_open: bool
    exam_duration_minutes: int
    starts_at: date | None
    ends_at: date | None
    created_at: datetime
