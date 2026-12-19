"""Quadro de tarefas da equipe e horas de extensão.

Revision ID: 0005_tasks_and_extension_hours
Revises: 0004_team_profiles
Create Date: 2026-12-18 23:45:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_tasks_and_extension_hours"
down_revision: str | Sequence[str] | None = "0004_team_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "category",
            sa.Enum(
                "aulas_ementas",
                "avaliacoes",
                "captacao_divulgacao",
                "administrativo_cie",
                "tech_plataforma",
                "acompanhamento",
                name="taskcategory",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "a_fazer",
                "em_andamento",
                "revisao",
                "concluido",
                name="taskstatus",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column(
            "priority",
            sa.Enum(
                "baixa",
                "media",
                "alta",
                name="taskpriority",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("external_url", sa.String(length=500), nullable=True),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tasks_edition_id", "tasks", ["edition_id"], unique=False)
    op.create_index("ix_tasks_category", "tasks", ["category"], unique=False)
    op.create_index("ix_tasks_status", "tasks", ["status"], unique=False)
    op.create_index("ix_tasks_due_date", "tasks", ["due_date"], unique=False)

    op.create_table(
        "task_assignees",
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("task_id", "user_id"),
    )

    op.create_table(
        "extension_hours",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("member_id", sa.Uuid(), nullable=False),
        sa.Column("task_id", sa.Uuid(), nullable=True),
        sa.Column(
            "category",
            sa.Enum(
                "aula",
                "monitoria",
                "preparacao",
                "reuniao",
                "administrativo",
                "divulgacao",
                "tech",
                "acompanhamento",
                name="extensionactivitycategory",
                native_enum=False,
                length=32,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("activity_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("recorded_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["member_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["recorded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_extension_hours_edition_id", "extension_hours", ["edition_id"], unique=False
    )
    op.create_index(
        "ix_extension_hours_member_id", "extension_hours", ["member_id"], unique=False
    )
    op.create_index(
        "ix_extension_hours_task_id", "extension_hours", ["task_id"], unique=False
    )
    op.create_index(
        "ix_extension_hours_category", "extension_hours", ["category"], unique=False
    )
    op.create_index(
        "ix_extension_hours_activity_date", "extension_hours", ["activity_date"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_extension_hours_activity_date", table_name="extension_hours")
    op.drop_index("ix_extension_hours_category", table_name="extension_hours")
    op.drop_index("ix_extension_hours_task_id", table_name="extension_hours")
    op.drop_index("ix_extension_hours_member_id", table_name="extension_hours")
    op.drop_index("ix_extension_hours_edition_id", table_name="extension_hours")
    op.drop_table("extension_hours")

    op.drop_table("task_assignees")

    op.drop_index("ix_tasks_due_date", table_name="tasks")
    op.drop_index("ix_tasks_status", table_name="tasks")
    op.drop_index("ix_tasks_category", table_name="tasks")
    op.drop_index("ix_tasks_edition_id", table_name="tasks")
    op.drop_table("tasks")
