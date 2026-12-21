from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.team import TeamPhotoKind, TeamProfileStatus, TeamSection
from app.schemas.common import StrictSchema
from app.services.team_profiles import MAX_BIO, MAX_HEADLINE, MAX_NAME, MAX_ROLE, normalize_url

PeriodStr = Annotated[str, Field(pattern=r"^\d{4}\.[12]$")]
RoleStr = Annotated[str, Field(min_length=1, max_length=MAX_ROLE)]


class TeamProfilePublic(BaseModel):
    """O que a página Equipe recebe. Não tem e-mail nem dados de revisão."""

    slug: str
    display_name: str
    section: TeamSection
    headline: str
    roles: list[str]
    periods: list[str]
    axioma_bio: str
    current_bio: str
    portfolio_url: str | None
    photo_institutional_path: str | None
    photo_casual_path: str | None
    updated_at: datetime


class TeamPhotoAdmin(BaseModel):
    id: UUID
    kind: TeamPhotoKind
    width: int
    height: int
    size_bytes: int
    sha256: str
    created_at: datetime
    admin_path: str


class TeamSubmissionAdmin(BaseModel):
    id: UUID
    response_id: str
    submitted_at: datetime
    respondent_email: str | None
    answers: dict[str, Any]
    has_photo_institutional: bool
    has_photo_casual: bool
    applied_at: datetime | None


class TeamProfileAdmin(BaseModel):
    id: UUID
    slug: str
    display_name: str
    contact_email: str | None
    section: TeamSection
    headline: str
    roles: list[str]
    periods: list[str]
    axioma_bio: str
    current_bio: str
    portfolio_url: str | None
    status: TeamProfileStatus
    display_order: int
    consent_at: datetime | None
    published_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    photos: list[TeamPhotoAdmin]
    pending_submissions: int


class TeamProfileAdminDetail(TeamProfileAdmin):
    submissions: list[TeamSubmissionAdmin]


class TeamProfilesListResponse(BaseModel):
    total: int
    items: list[TeamProfileAdmin]


def _check_url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    normalized = normalize_url(value)
    if normalized is None:
        raise ValueError("Use um endereço completo, começando por https://.")
    return normalized


class TeamProfileUpdateRequest(StrictSchema):
    display_name: str | None = Field(default=None, min_length=1, max_length=MAX_NAME)
    section: TeamSection | None = None
    headline: str | None = Field(default=None, max_length=MAX_HEADLINE)
    roles: list[RoleStr] | None = Field(default=None, max_length=10)
    periods: list[PeriodStr] | None = Field(default=None, max_length=16)
    axioma_bio: str | None = Field(default=None, max_length=MAX_BIO)
    current_bio: str | None = Field(default=None, max_length=MAX_BIO)
    portfolio_url: str | None = Field(default=None, max_length=500)
    display_order: int | None = Field(default=None, ge=0, le=1000)

    @field_validator("portfolio_url")
    @classmethod
    def validate_portfolio(cls, value: str | None) -> str | None:
        return _check_url(value)


class TeamProfileCreateRequest(StrictSchema):
    """Cadastro feito por um ADM, para quem não respondeu ao formulário."""

    display_name: str = Field(min_length=1, max_length=MAX_NAME)
    section: TeamSection
    headline: str = Field(default="", max_length=MAX_HEADLINE)
    roles: list[RoleStr] = Field(default_factory=list, max_length=10)
    periods: list[PeriodStr] = Field(default_factory=list, max_length=16)
    axioma_bio: str = Field(default="", max_length=MAX_BIO)
    current_bio: str = Field(default="", max_length=MAX_BIO)
    portfolio_url: str | None = Field(default=None, max_length=500)
    contact_email: EmailStr | None = None
    display_order: int = Field(default=100, ge=0, le=1000)
    # O ADM declara que a pessoa autorizou a publicação (por escrito, guardada fora daqui).
    consent_confirmed: Literal[True]

    @field_validator("portfolio_url")
    @classmethod
    def validate_portfolio(cls, value: str | None) -> str | None:
        return _check_url(value)


class TeamImportResult(BaseModel):
    responses_seen: int
    new_submissions: int
    created_profiles: int
    pending_updates: int
    skipped_duplicates: int
    skipped_without_consent: int
    photo_errors: list[str]


class TeamApplyResult(BaseModel):
    profile: TeamProfileAdmin
    changed_fields: list[str]
    photo_errors: list[str]


class TeamAccountsSyncResult(BaseModel):
    profiles_checked: int
    created_active: int
    created_inactive: int
    already_exists: int
    skipped: int
