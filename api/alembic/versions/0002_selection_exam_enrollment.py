"""Seleção, prova on-line, reingresso e matrícula (Bloco 2B).

Revision ID: 0002_selection_exam_enrollment
Revises: 0001_initial_foundation
Create Date: 2026-12-17 19:15:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_selection_exam_enrollment"
down_revision: str | Sequence[str] | None = "0001_initial_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "editions",
        sa.Column(
            "registration_open",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "editions",
        sa.Column(
            "exam_open",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "editions",
        sa.Column(
            "exam_duration_minutes",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("180"),
        ),
    )

    op.create_table(
        "courses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "modality",
            sa.Enum(
                "minicurso",
                "extensivo",
                name="coursemodality",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("edition_id", "slug", name="uq_courses_edition_slug"),
    )
    op.create_index("ix_courses_edition_id", "courses", ["edition_id"], unique=False)

    op.create_table(
        "applications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "modality",
            sa.Enum(
                "minicurso",
                "extensivo",
                name="coursemodality",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("is_returning_student", sa.Boolean(), nullable=False),
        sa.Column("first_choice_course_id", sa.Uuid(), nullable=True),
        sa.Column("second_choice_course_id", sa.Uuid(), nullable=True),
        sa.Column("assigned_course_id", sa.Uuid(), nullable=True),
        sa.Column("school_name", sa.String(length=180), nullable=False),
        sa.Column(
            "school_type",
            sa.Enum(
                "publica",
                "privada",
                name="schooltype",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "grade_level",
            sa.Enum(
                "9_ef",
                "1_em",
                "2_em",
                "3_em",
                name="gradelevel",
                native_enum=False,
                length=16,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("guardian_name", sa.String(length=180), nullable=True),
        sa.Column("guardian_email", sa.String(length=255), nullable=True),
        sa.Column("previous_edition_note", sa.String(length=240), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "inscrito",
                "convocado",
                "lista_espera",
                "nao_selecionado",
                "matriculado",
                "desistente",
                name="applicationstatus",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("exam_score", sa.Float(), nullable=True),
        sa.Column("ranking_position", sa.Integer(), nullable=True),
        sa.Column("admin_notes", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assigned_course_id"], ["courses.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["first_choice_course_id"], ["courses.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["second_choice_course_id"], ["courses.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("edition_id", "user_id", name="uq_applications_edition_user"),
    )
    op.create_index(
        "ix_applications_edition_id", "applications", ["edition_id"], unique=False
    )
    op.create_index("ix_applications_status", "applications", ["status"], unique=False)
    op.create_index("ix_applications_user_id", "applications", ["user_id"], unique=False)

    op.create_table(
        "exam_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column(
            "options_json",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("correct_option", sa.String(length=1), nullable=False),
        sa.Column("points", sa.Float(), nullable=False),
        sa.Column("is_annulled", sa.Boolean(), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_exam_questions_edition_id", "exam_questions", ["edition_id"], unique=False
    )

    op.create_table(
        "exam_attempts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "em_andamento",
                "enviada",
                "corrigida",
                name="examattemptstatus",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_exam_attempts_application_id",
        "exam_attempts",
        ["application_id"],
        unique=True,
    )
    op.create_index(
        "ix_exam_attempts_edition_id", "exam_attempts", ["edition_id"], unique=False
    )

    op.create_table(
        "exam_answers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("selected_option", sa.String(length=1), nullable=False),
        sa.Column("is_correct", sa.Boolean(), nullable=True),
        sa.Column("points_awarded", sa.Float(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["attempt_id"], ["exam_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["question_id"], ["exam_questions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "attempt_id", "question_id", name="uq_exam_answers_attempt_question"
        ),
    )
    op.create_index(
        "ix_exam_answers_attempt_id", "exam_answers", ["attempt_id"], unique=False
    )
    op.create_index(
        "ix_exam_answers_question_id", "exam_answers", ["question_id"], unique=False
    )

    op.create_table(
        "enrollment_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column(
            "doc_type",
            sa.Enum(
                "identidade",
                "comprovante_escolar",
                "termo_aceite",
                name="enrollmentdoctype",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(length=120), nullable=False),
        sa.Column("original_filename", sa.String(length=180), nullable=False),
        sa.Column("content_type", sa.String(length=80), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "review_status",
            sa.Enum(
                "pendente",
                "aprovado",
                "pendencia_correcao",
                "recusado",
                name="documentreviewstatus",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("review_note", sa.String(length=400), nullable=True),
        sa.Column("reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "application_id", "doc_type", name="uq_enrollment_docs_app_type"
        ),
    )
    op.create_index(
        "ix_enrollment_documents_application_id",
        "enrollment_documents",
        ["application_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_enrollment_documents_application_id", table_name="enrollment_documents"
    )
    op.drop_table("enrollment_documents")

    op.drop_index("ix_exam_answers_question_id", table_name="exam_answers")
    op.drop_index("ix_exam_answers_attempt_id", table_name="exam_answers")
    op.drop_table("exam_answers")

    op.drop_index("ix_exam_attempts_edition_id", table_name="exam_attempts")
    op.drop_index("ix_exam_attempts_application_id", table_name="exam_attempts")
    op.drop_table("exam_attempts")

    op.drop_index("ix_exam_questions_edition_id", table_name="exam_questions")
    op.drop_table("exam_questions")

    op.drop_index("ix_applications_user_id", table_name="applications")
    op.drop_index("ix_applications_status", table_name="applications")
    op.drop_index("ix_applications_edition_id", table_name="applications")
    op.drop_table("applications")

    op.drop_index("ix_courses_edition_id", table_name="courses")
    op.drop_table("courses")

    op.drop_column("editions", "exam_duration_minutes")
    op.drop_column("editions", "exam_open")
    op.drop_column("editions", "registration_open")
