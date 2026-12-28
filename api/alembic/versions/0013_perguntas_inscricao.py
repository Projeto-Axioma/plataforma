"""Perguntas novas da inscrição: onde o candidato mora, sábados, parceiro e conquistas.

Só acrescenta colunas anuláveis em `applications`; as inscrições anteriores ficam com
nulo. O código anterior continua funcionando sobre o esquema novo, então um rollback do
deploy não exige downgrade.

Revision ID: 0013_perguntas_inscricao
Revises: 0012_registration_closed_at
Create Date: 2026-12-28 17:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0013_perguntas_inscricao"
down_revision: str | Sequence[str] | None = "0012_registration_closed_at"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("city", sa.String(length=80), nullable=True))
    op.add_column(
        "applications", sa.Column("neighborhood", sa.String(length=120), nullable=True)
    )
    op.add_column(
        "applications", sa.Column("available_saturdays", sa.Boolean(), nullable=True)
    )
    op.add_column(
        "applications", sa.Column("partner_institution", sa.String(length=180), nullable=True)
    )
    op.add_column(
        "applications", sa.Column("achievements", sa.String(length=2000), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("applications", "achievements")
    op.drop_column("applications", "partner_institution")
    op.drop_column("applications", "available_saturdays")
    op.drop_column("applications", "neighborhood")
    op.drop_column("applications", "city")
