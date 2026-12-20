"""Aceita o 8º ano do ensino fundamental na série escolar das inscrições.

Revision ID: 0010_grade_level_ef_8
Revises: 0009_exam_window_and_results
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010_grade_level_ef_8"
down_revision: str | Sequence[str] | None = "0009_exam_window_and_results"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ANTIGAS = ("9_ef", "1_em", "2_em", "3_em")
NOVAS = ("8_ef", *ANTIGAS)


def _enum(valores: tuple[str, ...]) -> sa.Enum:
    return sa.Enum(
        *valores,
        name="gradelevel",
        native_enum=False,
        length=16,
        create_constraint=True,
    )


def _trocar(de: tuple[str, ...], para: tuple[str, ...]) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        # SQLite não altera CHECK no lugar: recria a tabela com a nova restrição.
        with op.batch_alter_table("applications", recreate="always") as batch_op:
            batch_op.alter_column(
                "grade_level",
                existing_type=_enum(de),
                type_=_enum(para),
                existing_nullable=False,
            )
        return
    lista = ", ".join(f"'{v}'" for v in para)
    op.drop_constraint("gradelevel", "applications", type_="check")
    op.create_check_constraint("gradelevel", "applications", f"grade_level IN ({lista})")


def upgrade() -> None:
    _trocar(ANTIGAS, NOVAS)


def downgrade() -> None:
    # Inscrições do 8º ano impediriam a restrição antiga; o downgrade falha de
    # propósito nesse caso, em vez de apagar ou alterar dados.
    _trocar(NOVAS, ANTIGAS)
