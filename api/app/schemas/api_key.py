from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.models.api_key import ApiKeyScope
from app.schemas.common import StrictSchema


class ApiKeyCreateRequest(StrictSchema):
    name: str = Field(min_length=2, max_length=120)
    scope: ApiKeyScope = ApiKeyScope.READ_ONLY
    expires_in_days: int | None = Field(default=90, ge=1, le=365)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())
        return value


class ApiKeyPublic(StrictSchema):
    id: UUID
    user_id: UUID
    owner_name: str
    owner_email: str
    owner_role: str
    name: str
    key_prefix: str
    scope: ApiKeyScope
    is_revoked: bool
    revoked_at: datetime | None
    expires_at: datetime | None
    last_used_at: datetime | None
    created_at: datetime


class ApiKeyCreateResponse(StrictSchema):
    api_key: ApiKeyPublic
    plain_key: str


class ApiKeyListResponse(StrictSchema):
    items: list[ApiKeyPublic]
    can_manage_all: bool
