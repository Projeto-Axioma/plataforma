"""Perfis da equipe do site, fotos e envios do formulário.

Revision ID: 0004_team_profiles
Revises: 0003_academic_sheets
Create Date: 2026-12-18 00:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_team_profiles"
down_revision: str | Sequence[str] | None = "0003_academic_sheets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "team_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column(
            "section",
            sa.Enum(
                "coordenacao",
                "professores",
                "organizacao",
                "fundadores",
                "ex_membros",
                name="teamsection",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("headline", sa.String(length=160), nullable=False),
        sa.Column("roles", _JSON, nullable=False),
        sa.Column("periods", _JSON, nullable=False),
        sa.Column("axioma_bio", sa.Text(), nullable=False),
        sa.Column("current_bio", sa.Text(), nullable=False),
        sa.Column("portfolio_url", sa.String(length=500), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "pendente",
                "publicado",
                "oculto",
                name="teamprofilestatus",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_team_profiles_slug", "team_profiles", ["slug"], unique=True)
    op.create_index(
        "ix_team_profiles_contact_email", "team_profiles", ["contact_email"], unique=True
    )
    op.create_index("ix_team_profiles_section", "team_profiles", ["section"], unique=False)
    op.create_index("ix_team_profiles_status", "team_profiles", ["status"], unique=False)

    op.create_table(
        "team_profile_photos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "institucional",
                "livre",
                name="teamphotokind",
                native_enum=False,
                length=24,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("source_file_id", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["team_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("profile_id", "kind", name="uq_team_profile_photos_profile_kind"),
    )
    op.create_index(
        "ix_team_profile_photos_profile_id", "team_profile_photos", ["profile_id"], unique=False
    )

    op.create_table(
        "team_profile_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("response_id", sa.String(length=255), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("respondent_email", sa.String(length=255), nullable=True),
        sa.Column("answers_json", _JSON, nullable=False),
        sa.Column("photo_institutional_file_id", sa.String(length=255), nullable=True),
        sa.Column("photo_casual_file_id", sa.String(length=255), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("applied_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["team_profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["applied_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "response_id",
            "submitted_at",
            name="uq_team_profile_submissions_response_version",
        ),
    )
    op.create_index(
        "ix_team_profile_submissions_profile_id",
        "team_profile_submissions",
        ["profile_id"],
        unique=False,
    )
    op.create_index(
        "ix_team_profile_submissions_response_id",
        "team_profile_submissions",
        ["response_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_team_profile_submissions_response_id", table_name="team_profile_submissions"
    )
    op.drop_index(
        "ix_team_profile_submissions_profile_id", table_name="team_profile_submissions"
    )
    op.drop_table("team_profile_submissions")

    op.drop_index("ix_team_profile_photos_profile_id", table_name="team_profile_photos")
    op.drop_table("team_profile_photos")

    op.drop_index("ix_team_profiles_status", table_name="team_profiles")
    op.drop_index("ix_team_profiles_section", table_name="team_profiles")
    op.drop_index("ix_team_profiles_contact_email", table_name="team_profiles")
    op.drop_index("ix_team_profiles_slug", table_name="team_profiles")
    op.drop_table("team_profiles")
