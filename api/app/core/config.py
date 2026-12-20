import base64
import json
import logging
import os
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_SECRET = "axioma-dev-only-insecure-secret-change-in-prod-32chars"

# Variáveis que as plataformas de hospedagem definem sozinhas. Se alguma existir, o
# processo está em um ambiente publicado, mesmo que APP_ENV tenha ficado de fora.
_MANAGED_HOST_MARKERS = ("RENDER", "RENDER_SERVICE_ID", "RAILWAY_ENVIRONMENT", "FLY_APP_NAME")

MaintenanceMode = Literal["off", "read_only", "maintenance"]

logger = logging.getLogger("axioma.config")

_PUBLIC_API_URL_MAX_LENGTH = 2048
_LOCAL_HOSTNAMES = frozenset({"localhost", "127.0.0.1", "::1"})


def _clean_public_api_url(candidate: str) -> str | None:
    if (
        len(candidate) > _PUBLIC_API_URL_MAX_LENGTH
        or not candidate.isascii()
        or not candidate.isprintable()
        or " " in candidate
        or "\\" in candidate
    ):
        return None
    try:
        parts = urlsplit(candidate)
        hostname = parts.hostname
        _ = parts.port  # levanta ValueError para porta inválida
    except ValueError:
        return None
    secure_enough = parts.scheme == "https" or (
        parts.scheme == "http" and hostname in _LOCAL_HOSTNAMES
    )
    if (
        not hostname
        or not secure_enough
        or "@" in parts.netloc
        or parts.query
        or parts.fragment
    ):
        return None
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}"


class Settings(BaseSettings):
    """Configuração 12-Factor da API do Projeto Axioma."""

    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Projeto Axioma API"
    # O padrão é production de propósito: um serviço publicado sem APP_ENV cai no modo
    # mais restrito (segredo JWT próprio obrigatório, OWNER_EMAILS obrigatório, sem login
    # de desenvolvimento). Quem desenvolve define APP_ENV=development, como faz o
    # docker-compose.yml. Ver INF-01 em docs/seguranca/auditoria.md.
    app_env: Literal["development", "staging", "production"] = "production"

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

    # --- Segurança (docs/seguranca/auditoria.md) ---
    # Quantos proxies confiáveis existem na frente da API. 0 = usar o IP da conexão.
    trusted_proxy_hops: int = Field(default=0, ge=0, le=5)
    # Chaves de API (axm_): limite de chamadas por chave e detecção de anomalia.
    api_key_rate_limit_per_minute: int = Field(default=120, ge=0)
    api_key_dormant_days: int = Field(default=30, ge=1)
    api_key_max_tracked_origins: int = Field(default=50, ge=1)
    api_key_anomaly_action: Literal["alert", "revoke"] = "alert"
    # Login local: falhas toleradas por par (e-mail, IP) antes de responder 429. O limite
    # só por IP fica desligado (0) até TRUSTED_PROXY_HOPS estar correto: sem ele, todos os
    # usuários aparecem com o IP do proxy e um ataque bloquearia o login de todo mundo.
    login_max_failures: int = Field(default=10, ge=0)
    login_ip_max_failures: int = Field(default=0, ge=0)
    login_failure_window_minutes: int = Field(default=15, ge=1)
    password_reset_max_requests: int = Field(default=5, ge=0)
    # Modo de emergência definido por variável de ambiente (soma-se ao do banco).
    maintenance_mode: MaintenanceMode = "off"
    security_state_cache_seconds: float = Field(default=5.0, ge=0)
    # Swagger/ReDoc/OpenAPI: ligados em development, desligados fora dele por padrão.
    enable_api_docs: bool | None = None
    # Tamanho máximo do corpo de qualquer requisição. Sem valor, usa o limite de upload
    # mais 1 MiB de folga para os demais campos do formulário. 0 desliga o limite.
    max_request_body_bytes: int | None = Field(default=None, ge=0)
    # Endereço público da API, mostrado na tela de chaves para configurar clientes MCP.
    # Chega aqui já normalizado (ver `normalize_public_api_url`); sem valor, a tela usa
    # o próprio endereço do site.
    public_api_url: str | None = None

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

    @field_validator("public_api_url", mode="after")
    @classmethod
    def normalize_public_api_url(cls, value: str | None) -> str | None:
        """Aceita só `https://` (ou `http://` da máquina local), sem credenciais.

        O valor aparece na tela de chaves, dentro de um trecho de configuração que a
        pessoa copia para o cliente MCP. Por isso só passa `https://` (ou `http://` para
        a máquina local), sem usuário e senha, sem consulta e sem fragmento. Um valor ruim
        é ignorado com aviso: `/auth/config` alimenta a tela de login e não pode falhar.
        """
        if value is None or not value.strip():
            return None
        cleaned = _clean_public_api_url(value.strip())
        if cleaned is None:
            # Sem o valor no registro: se alguém pôs usuário e senha na URL, não vazam.
            logger.warning("PUBLIC_API_URL ignorada: use uma URL https:// (ou http:// local).")
        return cleaned

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        # Um serviço publicado (Render, Railway, Fly) com APP_ENV=development por engano
        # recebe as mesmas travas de produção: o segredo público deste repositório ou um
        # segredo curto deixariam qualquer pessoa forjar sessões.
        hosted_as_development = self.app_env == "development" and self.running_on_managed_host
        if self.app_env == "development" and not hosted_as_development:
            return self
        where = (
            "em ambiente hospedado (defina APP_ENV=production)"
            if hosted_as_development
            else "fora de development"
        )
        if self.jwt_secret_key == _DEV_FALLBACK_SECRET or len(self.jwt_secret_key) < 32:
            raise ValueError(
                f"JWT_SECRET_KEY precisa ser própria e ter ao menos 32 caracteres {where}."
            )
        if not self.owner_email_set:
            # Sem proprietário, nenhuma conta ADM fica protegida contra rebaixamento
            # ou desativação por outro ADM (AUT-08).
            raise ValueError(
                f"OWNER_EMAILS precisa ter ao menos um e-mail {where}: "
                "são as contas ADM protegidas contra rebaixamento e desativação."
            )
        return self

    @property
    def running_on_managed_host(self) -> bool:
        return any(os.environ.get(marker) for marker in _MANAGED_HOST_MARKERS)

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
        """Login de desenvolvimento: só em development e nunca em ambiente hospedado."""
        return (
            self.app_env == "development"
            and self.dev_auth_bypass
            and not self.running_on_managed_host
        )

    @property
    def api_docs_enabled(self) -> bool:
        if self.enable_api_docs is not None:
            return self.enable_api_docs
        return self.app_env == "development"

    @property
    def effective_max_request_body_bytes(self) -> int:
        if self.max_request_body_bytes is not None:
            return self.max_request_body_bytes
        return self.max_upload_bytes + 1024 * 1024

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
