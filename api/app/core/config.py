import base64
import json
from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_SECRET = "axioma-dev-only-insecure-secret-change-in-prod-32chars"


class Settings(BaseSettings):
    """Configuração 12-Factor da API do Projeto Axioma."""

    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Projeto Axioma API"
    app_env: Literal["development", "staging", "production"] = "development"

    database_url: str = Field(
        default="postgresql+psycopg://axioma:axioma_dev_password@localhost:5432/axioma_dev"
    )

    jwt_secret_key: str = Field(default=_DEV_FALLBACK_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    allowed_origins: str = "http://localhost:5000,http://127.0.0.1:5000"
    frontend_url: str = "http://localhost:5000"

    cookie_name: str = "axioma_session"
    cookie_secure: bool | None = None
    cookie_samesite: Literal["lax", "strict", "none"] | None = None

    dev_auth_bypass: bool = False

    google_oauth_client_id: str | None = None
    google_oauth_client_secret: str | None = None
    google_oauth_redirect_uri: str | None = None

    institutional_email_domain: str = "impatech.edu.br"
    owner_emails: str = ""
    adm_emails: str = ""
    supervisor_emails: str = ""
    membro_emails: str = ""

    upload_dir: str = "./storage"
    max_upload_bytes: int = 5 * 1024 * 1024

    google_service_account_json: str | None = None
    google_service_account_json_b64: str | None = None
    github_aulas_repo: str = "Projeto-Axioma/aulas"
    github_readonly_token: str | None = None

    # Formulário dos perfis da equipe (Google Forms). Sem TEAM_FORM_ID a importação
    # fica desligada. Usa a mesma conta de serviço da sincronização com o Sheets.
    team_form_id: str | None = None

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normaliza URLs postgres:// ou postgresql:// (ex.: Neon/Render) para psycopg v3."""
        if not isinstance(value, str):
            return value
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env != "development":
            if self.jwt_secret_key == _DEV_FALLBACK_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY precisa ter ao menos 32 caracteres fora de development."
                )
        return self

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env != "development"

    @property
    def effective_cookie_samesite(self) -> Literal["lax", "strict", "none"]:
        if self.cookie_samesite is not None:
            return self.cookie_samesite
        return "lax"

    @property
    def dev_bypass_enabled(self) -> bool:
        return self.app_env == "development" and self.dev_auth_bypass

    @property
    def google_oauth_enabled(self) -> bool:
        return bool(self.google_oauth_client_id and self.google_oauth_client_secret)

    def load_service_account_info(self) -> dict[str, Any] | None:
        """Decodifica credencial de Service Account Google sem expor segredos em logs."""
        raw_json: str | None = None
        if self.google_service_account_json_b64:
            cleaned_b64 = "".join(self.google_service_account_json_b64.split())
            cleaned_b64 += "=" * ((-len(cleaned_b64)) % 4)
            try:
                raw_json = base64.b64decode(cleaned_b64).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                return None
        elif self.google_service_account_json:
            raw_json = self.google_service_account_json.strip()

        if not raw_json:
            return None

        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            return None

        if (
            not isinstance(data, dict)
            or not data.get("client_email")
            or not data.get("private_key")
        ):
            return None
        return data

    @property
    def google_sheets_enabled(self) -> bool:
        return self.load_service_account_info() is not None

    def _parse_email_set(self, raw: str) -> set[str]:
        return {item.strip().lower() for item in raw.split(",") if item.strip()}

    @property
    def owner_email_set(self) -> set[str]:
        return self._parse_email_set(self.owner_emails)

    def is_owner_email(self, email: str) -> bool:
        return email.strip().lower() in self.owner_email_set

    @property
    def adm_email_set(self) -> set[str]:
        return self._parse_email_set(self.adm_emails) | self.owner_email_set

    @property
    def supervisor_email_set(self) -> set[str]:
        return self._parse_email_set(self.supervisor_emails)

    @property
    def membro_email_set(self) -> set[str]:
        return self._parse_email_set(self.membro_emails)


@lru_cache
def get_settings() -> Settings:
    return Settings()
