from datetime import date, datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.core.security import ensure_utc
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


class WaitingPasswordReset(StrictSchema):
    """Pedido de senha nova à espera de um ADM."""

    email: str
    full_name: str
    requested_at: datetime


class PasswordResetLinkRequest(StrictSchema):
    email: EmailStr

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class PasswordResetLinkResponse(StrictSchema):
    email: str
    full_name: str
    # Vai no link enviado ao dono da conta. Não é guardado nem mostrado de novo.
    code: str
    expires_at: datetime


class EditionPublic(StrictORMResponse):
    id: UUID
    code: str
    title: str
    status: str
    minicursos_vacancies: int
    extensivo_vacancies_each: int
    registration_open: bool
    # Nulo enquanto as inscrições estão abertas ou se o ADM ainda não as encerrou.
    registration_closed_at: datetime | None = None
    exam_open: bool
    exam_duration_minutes: int
    starts_at: date | None
    ends_at: date | None
    created_at: datetime

    @field_validator("registration_closed_at")
    @classmethod
    def closed_at_as_utc(cls, value: datetime | None) -> datetime | None:
        # O SQLite devolve sem fuso; a API responde sempre em UTC explícito.
        return ensure_utc(value) if value is not None else None
