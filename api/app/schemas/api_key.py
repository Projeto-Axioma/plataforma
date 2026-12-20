from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator
from pydantic_core import PydanticCustomError

from app.models.api_key import ApiKeyScope
from app.schemas.common import StrictSchema


class ApiKeyCreateRequest(StrictSchema):
    name: str = Field(min_length=2, max_length=120)
    scope: ApiKeyScope = ApiKeyScope.READ_ONLY
    # Validade curta por padrão: uma chave esquecida ou vazada deixa de valer sozinha.
    # Não existe chave sem prazo (KEY-02): `null` é recusado para qualquer perfil. As
    # chaves antigas sem prazo continuam valendo, e `expires_at` segue anulável nas
    # respostas só por causa delas.
    expires_in_days: int = Field(default=30, ge=1, le=365)

    @field_validator("expires_in_days", mode="before")
    @classmethod
    def require_expiry(cls, value: object) -> object:
        if value is None:
            raise PydanticCustomError(
                "expiry_required",
                "Toda chave de API precisa de prazo de validade (de 1 a 365 dias).",
            )
        return value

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
    # Registro de uso e alertas (visíveis ao dono da chave e ao ADM).
    last_used_ip: str | None = None
    last_used_user_agent: str | None = None
    use_count: int = 0
    origin_count: int = 0
    anomaly_count: int = 0
    last_anomaly_at: datetime | None = None
    last_anomaly_kind: str | None = None
    revoked_reason: str | None = None


class ApiKeyCreateResponse(StrictSchema):
    api_key: ApiKeyPublic
    plain_key: str


class ApiKeyListResponse(StrictSchema):
    items: list[ApiKeyPublic]
    can_manage_all: bool


class ApiKeyOriginItem(StrictSchema):
    ip: str
    network: str
    user_agent: str
    request_count: int
    first_seen_at: datetime
    last_seen_at: datetime


class ApiKeyAlertItem(StrictSchema):
    created_at: datetime
    kinds: list[str]
    ip: str
    user_agent: str
    action_taken: str


class ApiKeyUsageResponse(StrictSchema):
    api_key: ApiKeyPublic
    origins: list[ApiKeyOriginItem]
    alerts: list[ApiKeyAlertItem]


class ApiKeyRevokeAllRequest(StrictSchema):
    # ADM: `all_users=True` revoga as chaves de toda a equipe; `user_id` as de uma pessoa.
    # Sem nenhum dos dois, revoga apenas as chaves de quem chama.
    user_id: UUID | None = None
    all_users: bool = False


class ApiKeyRevokeAllResponse(StrictSchema):
    revoked_count: int


class ApiKeyLeakReportRequest(StrictSchema):
    key: str = Field(min_length=8, max_length=256)


class ApiKeyLeakReportResponse(StrictSchema):
    status: str
