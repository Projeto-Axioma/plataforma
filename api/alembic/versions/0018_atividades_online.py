"""Listas, testes e provas online das turmas, ligadas à planilha de notas.

Cria as tabelas das atividades e acrescenta duas colunas: `assessments.activity_id`, a
atividade que preenche a coluna da planilha, e `grades.from_activity`, que diz se a nota
acompanha a atividade ou foi lançada à mão. O código anterior continua funcionando sobre o
esquema novo, então um rollback do deploy não exige downgrade.

Revision ID: 0018_atividades_online
Revises: 0017_forum_de_duvidas
Create Date: 2026-12-28 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0018_atividades_online"
down_revision: str | Sequence[str] | None = "0017_forum_de_duvidas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _choice(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, length=24, create_constraint=True)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)
        for name in ("created_at", "updated_at")
    ]


def _moment(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True)


def upgrade() -> None:
    op.create_table(
        "activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column(
            "kind",
            _choice("assessmentkind", "teste", "apresentacao", "lista", "prova", "extra"),
            nullable=False,
        ),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column(
            "grading",
            _choice("activitygrading", "acertos", "respondidas", "sem_nota"),
            nullable=False,
        ),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("missing_counts_zero", sa.Boolean(), server_default=sa.false(), nullable=False),
        _moment("opens_at"),
        _moment("due_at"),
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column(
            "feedback",
            _choice("feedbackmoment", "ao_entregar", "apos_prazo", "quando_liberar"),
            nullable=False,
        ),
        _moment("feedback_released_at"),
        _moment("published_at"),
        _moment("settled_at"),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activities_course_id", "activities", ["course_id"])

    op.create_table(
        "activity_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column(
            "kind",
            _choice("questionkind", "multipla_escolha", "numerica", "aberta"),
            nullable=False,
        ),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column(
            "options",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("correct_answer", sa.String(length=40), nullable=True),
        sa.Column("tolerance", sa.Float(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("points", sa.Float(), nullable=False),
        sa.Column("is_annulled", sa.Boolean(), server_default=sa.false(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_activity_questions_activity_id", "activity_questions", ["activity_id"])

    op.create_table(
        "activity_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("activity_id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        _moment("submitted_at"),
        sa.Column(
            "status",
            _choice("examattemptstatus", "em_andamento", "enviada", "corrigida"),
            nullable=False,
        ),
        sa.Column("points", sa.Float(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["activity_id"], ["activities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "activity_id", "student_user_id", "number", name="uq_activity_attempts_number"
        ),
    )
    for column in ("activity_id", "student_user_id"):
        op.create_index(f"ix_activity_attempts_{column}", "activity_attempts", [column])

    op.create_table(
        "activity_answers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("given_points", sa.Float(), nullable=True),
        sa.Column("comment", sa.String(length=1000), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["attempt_id"], ["activity_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["activity_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attempt_id", "question_id", name="uq_activity_answers_question"),
    )
    for column in ("attempt_id", "question_id"):
        op.create_index(f"ix_activity_answers_{column}", "activity_answers", [column])

    # Em lote por causa do SQLite, que não acrescenta chave estrangeira a uma tabela pronta.
    with op.batch_alter_table("assessments") as batch:
        batch.add_column(sa.Column("activity_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            "fk_assessments_activity", "activities", ["activity_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_unique_constraint("uq_assessments_activity", ["activity_id"])
    op.add_column(
        "grades",
        sa.Column("from_activity", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("grades", "from_activity")
    with op.batch_alter_table("assessments") as batch:
        batch.drop_constraint("uq_assessments_activity", type_="unique")
        batch.drop_constraint("fk_assessments_activity", type_="foreignkey")
        batch.drop_column("activity_id")
    op.drop_table("activity_answers")
    op.drop_table("activity_attempts")
    op.drop_table("activity_questions")
    op.drop_table("activities")
