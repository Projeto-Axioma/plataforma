"""Senha esquecida: pedido que espera um ADM e link gerado por ele.

`password_reset_tokens.issued_at` fica nulo enquanto há só o pedido e recebe a hora em que o
ADM gera o link. O código anterior continua funcionando sobre o esquema novo, então um
rollback do deploy não exige downgrade.

Revision ID: 0016_link_de_senha
Revises: 0015_documentos_no_drive
Create Date: 2026-12-28 20:10:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0016_link_de_senha"
down_revision: str | Sequence[str] | None = "0015_documentos_no_drive"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "password_reset_tokens", sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("password_reset_tokens", "issued_at")
