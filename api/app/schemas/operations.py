"""Schemas Pydantic para tarefas da equipe e horas de extensão."""

import re
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer,
)

from app.models.operations import (
    ExtensionActivityCategory,
    TaskCategory,
    TaskPriority,
    TaskStatus,
)
from app.models.user import UserRole
from app.schemas.common import StrictSchema
from app.services.team_profiles import normalize_url

_SPREADSHEET_URL_RE = re.compile(r"/spreadsheets/d/([a-zA-Z0-9-_]+)")
# Identificador de planilha do Google: só letras, números, hífen e sublinhado. Ele entra no
# caminho das chamadas à API do Google, então nada além disso pode passar.
SPREADSHEET_ID_RE = re.compile(r"[A-Za-z0-9_-]{20,100}")


def _clean_opt_str(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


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


class _OmitsEmptyEmail(BaseModel):
    """Tira do JSON os campos de e-mail que vierem vazios.

    No canal MCP (chave de API) as respostas não levam e-mail de integrante: a rota deixa o
    campo como `None` e ele some da resposta, em vez de aparecer como `null`. Pelo site o
    e-mail sempre vem preenchido e a resposta não muda.
    """

    @model_serializer(mode="wrap")
    def _omit_empty_email(self, handler: SerializerFunctionWrapHandler):
        data = handler(self)
        for key in ("email", "member_email"):
            if key in data and data[key] is None:
                del data[key]
        return data


class StaffMemberSummary(_OmitsEmptyEmail):
    id: UUID
    full_name: str
    email: str | None = None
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


class ExtensionHourPublic(_OmitsEmptyEmail):
    id: UUID
    edition_id: UUID
    edition_code: str
    member_id: UUID
    member_name: str
    member_email: str | None = None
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
    hours: Decimal = Field(gt=Decimal("0"), max_digits=5, decimal_places=2)
    activity_date: date
    notes: str = Field(default="", max_length=1500)


class MemberHoursSummary(_OmitsEmptyEmail):
    member_id: UUID
    full_name: str
    email: str | None = None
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


class ExtensionHoursSheetsConfigRequest(StrictSchema):
    spreadsheet_id: str | None = Field(default=None, max_length=240)
    tab_name: str | None = Field(default=None, max_length=80)

    @field_validator("tab_name", mode="before")
    @classmethod
    def clean_tab_name(cls, value: object) -> object:
        return _clean_opt_str(value)

    @field_validator("spreadsheet_id", mode="before")
    @classmethod
    def extract_spreadsheet_id(cls, value: object) -> object:
        cleaned = _clean_opt_str(value)
        if not isinstance(cleaned, str):
            return cleaned
        match = _SPREADSHEET_URL_RE.search(cleaned)
        if match:
            return match.group(1)
        return cleaned

    @field_validator("spreadsheet_id")
    @classmethod
    def validate_spreadsheet_id(cls, value: str | None) -> str | None:
        if value is not None and SPREADSHEET_ID_RE.fullmatch(value) is None:
            raise ValueError(
                "Identificador de planilha inválido. Cole o endereço completo da planilha "
                "do Google ou só o código dela (20 a 100 letras, números, hífen ou sublinhado)."
            )
        return value


class ExtensionHoursSheetsStatusResponse(StrictSchema):
    edition_id: UUID
    edition_code: str
    configured: bool
    service_account_email: str | None
    spreadsheet_id: str | None
    spreadsheet_url: str | None
    tab_name: str
    summary_tab_name: str
    last_synced_at: datetime | None


class ExtensionHoursSheetsPushResponse(StrictSchema):
    edition_id: UUID
    edition_code: str
    members_count: int
    entries_count: int
    rows_written: int
    main_tab_name: str
    summary_tab_name: str
    service_account_email: str
    last_synced_at: datetime
