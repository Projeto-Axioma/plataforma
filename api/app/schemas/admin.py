from datetime import date, datetime
from uuid import UUID

from pydantic import Field

from app.models.user import UserRole
from app.schemas.auth import UserPublic
from app.schemas.common import StrictORMResponse, StrictSchema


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
    hours_sheets_spreadsheet_id: str | None = None
    hours_sheets_tab_name: str | None = None
    hours_last_synced_at: datetime | None = None
    created_at: datetime
