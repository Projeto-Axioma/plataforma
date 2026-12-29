"""Chamada com o celular cadastrado de cada aluno.

Cria `student_phones` e acrescenta `class_sessions.head_count` (a contagem da sala) e, em
`attendance_records`, `marked_at` e `refused_checkin_at`. A coluna `class_sessions.qr_short_code`
fica sem uso, para o código anterior continuar funcionando durante o deploy e em um rollback.

Revision ID: 0019_chamada_pelo_celular
Revises: 0018_atividades_online
Create Date: 2026-12-29 02:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0019_chamada_pelo_celular"
down_revision: str | Sequence[str] | None = "0018_atividades_online"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "student_phones",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column("credential_id", sa.String(length=1400), nullable=False),
        sa.Column("public_key", sa.LargeBinary(), nullable=False),
        sa.Column("sign_count", sa.BigInteger(), nullable=False),
        sa.Column("label", sa.String(length=40), nullable=False),
        sa.Column("waiting_session_id", sa.Uuid(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["student_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["waiting_session_id"], ["class_sessions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["confirmed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("credential_id"),
    )
    # Um celular confirmado e um à espera por aluno.
    for name, condition in (
        ("uq_student_phones_confirmed", "confirmed_at IS NOT NULL"),
        ("uq_student_phones_waiting", "confirmed_at IS NULL"),
    ):
        op.create_index(
            name,
            "student_phones",
            ["student_user_id"],
            unique=True,
            postgresql_where=sa.text(condition),
            sqlite_where=sa.text(condition),
        )
    op.add_column("class_sessions", sa.Column("head_count", sa.Integer(), nullable=True))
    for name in ("marked_at", "refused_checkin_at"):
        op.add_column(
            "attendance_records", sa.Column(name, sa.DateTime(timezone=True), nullable=True)
        )
    op.execute("UPDATE attendance_records SET marked_at = updated_at")


def downgrade() -> None:
    op.drop_column("attendance_records", "refused_checkin_at")
    op.drop_column("attendance_records", "marked_at")
    op.drop_column("class_sessions", "head_count")
    op.drop_table("student_phones")
