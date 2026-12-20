"""Janela absoluta da prova, publicação do resultado e reingresso conferido.

Só acrescenta colunas (todas anuláveis ou com valor padrão no banco), troca o valor
padrão de `editions.exam_open` para falso e dá a `exam_questions.is_published` o padrão
falso no banco (antes não tinha). Nenhuma linha existente muda de valor: uma edição com a
prova aberta continua aberta e uma questão publicada continua publicada. O código
anterior continua funcionando sobre o esquema novo, então um rollback do deploy não
exige downgrade.

Atenção no deploy: `results_published` começa falso em todas as edições, então nota e
classificação deixam de aparecer para o candidato até o ADM publicar o resultado.

Revision ID: 0009_exam_window_and_results
Revises: 0008_security_hardening
Create Date: 2026-12-19 23:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_exam_window_and_results"
down_revision: str | Sequence[str] | None = "0008_security_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "editions",
        sa.Column("exam_starts_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "editions",
        sa.Column("exam_ends_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "editions",
        sa.Column(
            "results_published",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    with op.batch_alter_table("editions") as batch_op:
        batch_op.alter_column(
            "exam_open",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )

    with op.batch_alter_table("exam_questions") as batch_op:
        batch_op.alter_column(
            "is_published",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.false(),
        )

    op.add_column(
        "applications",
        sa.Column("returning_verified", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("applications", "returning_verified")
    with op.batch_alter_table("exam_questions") as batch_op:
        batch_op.alter_column(
            "is_published",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=None,
        )
    with op.batch_alter_table("editions") as batch_op:
        batch_op.alter_column(
            "exam_open",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=sa.true(),
        )
    op.drop_column("editions", "results_published")
    op.drop_column("editions", "exam_ends_at")
    op.drop_column("editions", "exam_starts_at")
