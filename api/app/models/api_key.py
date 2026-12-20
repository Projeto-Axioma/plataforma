"""Modelo de chaves pessoais revogáveis para acesso via API REST / axioma-mcp."""

import enum
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

# Linha agregada que recebe os usos vindos de origens além do limite rastreado por chave.
API_KEY_USAGE_OVERFLOW_IP = "outras-origens"


class ApiKeyScope(enum.StrEnum):
    READ_ONLY = "read_only"
    READ_WRITE = "read_write"


class ApiKey(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "api_keys"

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    scope: Mapped[ApiKeyScope] = mapped_column(
        Enum(
            ApiKeyScope,
            values_callable=lambda cls: [member.value for member in cls],
            name="api_key_scope",
            native_enum=False,
            length=32,
            create_constraint=True,
        ),
        nullable=False,
        default=ApiKeyScope.READ_ONLY,
    )
    is_revoked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_by_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Registro de uso: de onde a chave foi usada por último e quantas vezes.
    last_used_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    last_used_user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    use_count: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default="0",
    )
    # Detecção de anomalia: quantos alertas a chave já gerou e quando foi o último.
    anomaly_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_anomaly_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_anomaly_kind: Mapped[str | None] = mapped_column(String(80), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)


class ApiKeyUsage(UUIDPrimaryKeyMixin, Base):
    """Uso agregado de uma chave por origem (IP), para o ADM ver onde ela é usada."""

    __tablename__ = "api_key_usage"
    __table_args__ = (
        UniqueConstraint("api_key_id", "ip", name="uq_api_key_usage_key_ip"),
    )

    api_key_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("api_keys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ip: Mapped[str] = mapped_column(String(45), nullable=False)
    network: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    user_agent: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    request_count: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=0,
        server_default="0",
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
