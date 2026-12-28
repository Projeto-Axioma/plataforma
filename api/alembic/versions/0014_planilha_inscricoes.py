"""Planilha do Drive que recebe as inscrições de cada edição.

Só acrescenta colunas anuláveis em `editions`: o identificador da planilha e a hora do
último envio. Sem planilha vinculada, nada muda; um rollback do deploy não exige
downgrade.

Revision ID: 0014_planilha_inscricoes
Revises: 0013_perguntas_inscricao
Create Date: 2026-12-28 17:40:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_planilha_inscricoes"
down_revision: str | Sequence[str] | None = "0013_perguntas_inscricao"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "editions",
        sa.Column("applications_sheets_spreadsheet_id", sa.String(length=240), nullable=True),
    )
    op.add_column(
        "editions",
        sa.Column("applications_last_synced_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("editions", "applications_last_synced_at")
    op.drop_column("editions", "applications_sheets_spreadsheet_id")
