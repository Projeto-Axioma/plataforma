"""Schemas Pydantic para tarefas da equipe e horas de extensão."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.operations import (
    ExtensionActivityCategory,
    TaskCategory,
    TaskPriority,
    TaskStatus,
)
from app.models.user import UserRole
from app.schemas.common import StrictSchema
from app.services.team_profiles import normalize_url


def _check_external_url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    normalized = normalize_url(value)
    if normalized is None:
        raise ValueError("Use um endereço completo começando por https://.")
    return normalized


def _clean_title(value: str) -> str:
    cleaned = " ".join(value.split())
    if len(cleaned) < 2:
        raise ValueError("O título precisa ter pelo menos 2 caracteres.")
    return cleaned


class StaffMemberSummary(BaseModel):
    id: UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class TeamTaskPublic(BaseModel):
    id: UUID
    edition_id: UUID
    edition_code: str
    title: str
    description: str
    category: TaskCategory
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    external_url: str | None
    created_by_id: UUID | None
    created_by_name: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    assignees: list[StaffMemberSummary]
    logged_hours_total: float


class TeamTasksListResponse(BaseModel):
    total: int
    items: list[TeamTaskPublic]


class TeamTaskCreateRequest(StrictSchema):
    edition_id: UUID | None = None
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=4000)
    category: TaskCategory
    priority: TaskPriority = TaskPriority.MEDIA
    status: TaskStatus = TaskStatus.A_FAZER
    due_date: date | None = None
    external_url: str | None = Field(default=None, max_length=500)
    assignee_ids: list[UUID] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _clean_title(value)

    @field_validator("external_url")
    @classmethod
    def validate_external_url(cls, value: str | None) -> str | None:
        return _check_external_url(value)


class TeamTaskUpdateRequest(StrictSchema):
    title: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    category: TaskCategory | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    external_url: str | None = Field(default=None, max_length=500)
    assignee_ids: list[UUID] | None = Field(default=None, max_length=20)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        return None if value is None else _clean_title(value)

    @field_validator("external_url")
    @classmethod
    def validate_external_url(cls, value: str | None) -> str | None:
        return _check_external_url(value)


class ExtensionHourPublic(BaseModel):
    id: UUID
    edition_id: UUID
    edition_code: str
    member_id: UUID
    member_name: str
    member_email: str
    member_is_active: bool
    task_id: UUID | None
    task_title: str | None
    category: ExtensionActivityCategory
    hours: float
    activity_date: date
    notes: str
    recorded_by_id: UUID | None
    created_at: datetime


class ExtensionHoursListResponse(BaseModel):
    total: int
    total_hours: float
    items: list[ExtensionHourPublic]


class ExtensionHourCreateRequest(StrictSchema):
    edition_id: UUID | None = None
    member_id: UUID | None = None
    task_id: UUID | None = None
    category: ExtensionActivityCategory
    hours: Decimal = Field(gt=Decimal("0"), le=Decimal("24"), max_digits=5, decimal_places=2)
    activity_date: date
    notes: str = Field(default="", max_length=1500)


class MemberHoursSummary(BaseModel):
    member_id: UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    total_hours: float
    entries_count: int
    by_category: dict[str, float]


class CategoryHoursSummary(BaseModel):
    category: ExtensionActivityCategory
    total_hours: float
    entries_count: int


class ExtensionHoursSummaryResponse(BaseModel):
    edition_id: UUID | None
    edition_code: str | None
    total_hours: float
    entries_count: int
    by_member: list[MemberHoursSummary]
    by_category: list[CategoryHoursSummary]
