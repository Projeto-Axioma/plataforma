"""Turmas, presença híbrida com QR, notas, materiais e sync Sheets (Bloco 2C).

Revision ID: 0003_academic_attendance_grades_sheets
Revises: 0002_selection_exam_enrollment
Create Date: 2026-12-18 01:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_academic_sheets"
down_revision: str | Sequence[str] | None = "0002_selection_exam_enrollment"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("github_path", sa.String(length=240), nullable=True),
    )
    op.add_column(
        "courses",
        sa.Column("sheets_spreadsheet_id", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "courses",
        sa.Column(
            "sheets_tab_name",
            sa.String(length=80),
            nullable=True,
            server_default="Axioma",
        ),
    )
    op.add_column(
        "courses",
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "applications",
        sa.Column(
            "include_cr_in_certificate",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    op.create_table(
        "class_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("topic", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "aberta",
                "encerrada",
                name="sessionstatus",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("qr_token_hash", sa.String(length=64), nullable=True),
        sa.Column("qr_short_code", sa.String(length=12), nullable=True),
        sa.Column("qr_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_class_sessions_course_id", "class_sessions", ["course_id"], unique=False
    )
    op.create_index(
        "ix_class_sessions_qr_token_hash",
        "class_sessions",
        ["qr_token_hash"],
        unique=False,
    )
    op.create_index(
        "ix_class_sessions_session_date",
        "class_sessions",
        ["session_date"],
        unique=False,
    )

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "presente",
                "falta",
                "justificada",
                name="attendancestatus",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "method",
            sa.Enum(
                "manual",
                "qr",
                name="attendancemethod",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.Column("recorded_by_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["session_id"], ["class_sessions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "session_id", "student_user_id", name="uq_attendance_session_student"
        ),
    )
    op.create_index(
        "ix_attendance_records_session_id",
        "attendance_records",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "ix_attendance_records_student_user_id",
        "attendance_records",
        ["student_user_id"],
        unique=False,
    )

    op.create_table(
        "assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "teste",
                "apresentacao",
                "lista",
                "prova",
                "extra",
                name="assessmentkind",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("max_score", sa.Float(), nullable=False),
        sa.Column("question_count", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("answer_key_url", sa.String(length=500), nullable=True),
        sa.Column("answer_key_released", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assessments_course_id", "assessments", ["course_id"], unique=False
    )

    op.create_table(
        "grades",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("student_user_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column(
            "question_scores_json",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("feedback", sa.String(length=400), nullable=True),
        sa.Column("updated_by_id", sa.Uuid(), nullable=True),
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
            ["assessment_id"], ["assessments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["updated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assessment_id", "student_user_id", name="uq_grades_assessment_student"
        ),
    )
    op.create_index(
        "ix_grades_assessment_id", "grades", ["assessment_id"], unique=False
    )
    op.create_index(
        "ix_grades_student_user_id", "grades", ["student_user_id"], unique=False
    )

    op.create_table(
        "course_materials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "nota_aula",
                "exercicio",
                "prova",
                "gabarito",
                "referencia",
                name="materialcategory",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("github_path", sa.String(length=300), nullable=True),
        sa.Column("external_url", sa.String(length=500), nullable=False),
        sa.Column("is_released", sa.Boolean(), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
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
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_course_materials_course_id",
        "course_materials",
        ["course_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_course_materials_course_id", table_name="course_materials")
    op.drop_table("course_materials")

    op.drop_index("ix_grades_student_user_id", table_name="grades")
    op.drop_index("ix_grades_assessment_id", table_name="grades")
    op.drop_table("grades")

    op.drop_index("ix_assessments_course_id", table_name="assessments")
    op.drop_table("assessments")

    op.drop_index(
        "ix_attendance_records_student_user_id", table_name="attendance_records"
    )
    op.drop_index("ix_attendance_records_session_id", table_name="attendance_records")
    op.drop_table("attendance_records")

    op.drop_index("ix_class_sessions_session_date", table_name="class_sessions")
    op.drop_index("ix_class_sessions_qr_token_hash", table_name="class_sessions")
    op.drop_index("ix_class_sessions_course_id", table_name="class_sessions")
    op.drop_table("class_sessions")

    op.drop_column("applications", "include_cr_in_certificate")
    op.drop_column("courses", "last_synced_at")
    op.drop_column("courses", "sheets_tab_name")
    op.drop_column("courses", "sheets_spreadsheet_id")
    op.drop_column("courses", "github_path")
