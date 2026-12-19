"""Vínculo de planilha de horas de extensão no Google Sheets por edição.

Revision ID: 0007_edition_hours_sheets
Revises: 0006_api_keys
Create Date: 2026-12-19 14:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_edition_hours_sheets"
down_revision: str | Sequence[str] | None = "0006_api_keys"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "editions",
        sa.Column("hours_sheets_spreadsheet_id", sa.String(length=240), nullable=True),
    )
    op.add_column(
        "editions",
        sa.Column("hours_sheets_tab_name", sa.String(length=80), nullable=True),
    )
    op.add_column(
        "editions",
        sa.Column("hours_last_synced_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("editions", "hours_last_synced_at")
    op.drop_column("editions", "hours_sheets_tab_name")
    op.drop_column("editions", "hours_sheets_spreadsheet_id")
