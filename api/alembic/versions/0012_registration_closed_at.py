"""Guarda quando as inscrições de uma edição foram encerradas.

Só acrescenta a coluna anulável `editions.registration_closed_at`; nenhuma linha existente
muda de valor. O código anterior continua funcionando sobre o esquema novo, então um
rollback do deploy não exige downgrade.

As edições existentes ficam com nulo, inclusive a 2027.1, mesmo que alguém já tenha
fechado as inscrições dela no painel: até elas abrirem e serem encerradas, o site continua
anunciando a data de abertura.

Revision ID: 0012_registration_closed_at
Revises: 0011_regulamento_2027_1
Create Date: 2026-12-28 10:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_registration_closed_at"
down_revision: str | Sequence[str] | None = "0011_regulamento_2027_1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "editions",
        sa.Column("registration_closed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("editions", "registration_closed_at")
