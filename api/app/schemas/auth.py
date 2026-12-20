from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.models.user import AuthProvider, UserRole
from app.schemas.common import StrictORMResponse, StrictSchema


class UserPublic(StrictORMResponse):
    id: UUID
    email: EmailStr
    full_name: str
    role: UserRole
    auth_provider: AuthProvider
    is_active: bool
    created_at: datetime


class AuthConfigResponse(StrictSchema):
    google_oauth_enabled: bool
    dev_auth_bypass: bool
    institutional_domain: str
    # Endereço público da API (variável `PUBLIC_API_URL`), usado pelo painel de chaves
    # no trecho de configuração do cliente MCP. Ausente quando não está configurado.
    public_api_url: str | None = None


class RegisterRequest(StrictSchema):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=180)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class LoginRequest(StrictSchema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value


class AuthSessionResponse(StrictSchema):
    user: UserPublic


class MessageResponse(StrictSchema):
    message: str


class PasswordResetRequest(StrictSchema):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value


class PasswordResetRequestResponse(StrictSchema):
    message: str
    dev_reset_token: str | None = None


class PasswordResetConfirmRequest(StrictSchema):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class DevLoginRequest(StrictSchema):
    role: UserRole


class SessionStatusResponse(StrictSchema):
    authenticated: bool
    user: UserPublic | None = None
