"""Registro de uso das chaves de API, invalidação de sessões e modo de emergência.

Só acrescenta colunas e tabelas, todas com valor padrão no banco: o código anterior
continua funcionando sobre o esquema novo (um rollback do deploy não exige downgrade).

Revision ID: 0008_security_hardening
Revises: 0007_edition_hours_sheets
Create Date: 2026-12-19 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_security_hardening"
down_revision: str | Sequence[str] | None = "0007_edition_hours_sheets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Chaves de API: último uso, contagem e alertas de anomalia.
    op.add_column("api_keys", sa.Column("last_used_ip", sa.String(length=45), nullable=True))
    op.add_column(
        "api_keys",
        sa.Column("last_used_user_agent", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("use_count", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.add_column(
        "api_keys",
        sa.Column("anomaly_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "api_keys",
        sa.Column("last_anomaly_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("last_anomaly_kind", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "api_keys",
        sa.Column("revoked_reason", sa.String(length=80), nullable=True),
    )

    op.create_table(
        "api_key_usage",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("api_key_id", sa.Uuid(), nullable=False),
        sa.Column("ip", sa.String(length=45), nullable=False),
        sa.Column("network", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("user_agent", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("request_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["api_key_id"], ["api_keys.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("api_key_id", "ip", name="uq_api_key_usage_key_ip"),
    )
    op.create_index("ix_api_key_usage_api_key_id", "api_key_usage", ["api_key_id"], unique=False)

    # Sessões: versão por usuário e época global; modo de emergência da API.
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "security_state",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("session_epoch", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("maintenance_mode", sa.String(length=16), nullable=False, server_default="off"),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.Column("updated_by", sa.String(length=120), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("security_state")
    op.drop_column("users", "session_version")
    op.drop_index("ix_api_key_usage_api_key_id", table_name="api_key_usage")
    op.drop_table("api_key_usage")
    op.drop_column("api_keys", "revoked_reason")
    op.drop_column("api_keys", "last_anomaly_kind")
    op.drop_column("api_keys", "last_anomaly_at")
    op.drop_column("api_keys", "anomaly_count")
    op.drop_column("api_keys", "use_count")
    op.drop_column("api_keys", "last_used_user_agent")
    op.drop_column("api_keys", "last_used_ip")
