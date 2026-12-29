"""Postulado, o blog do Axioma, com o rascunho do primeiro texto.

Cria `blog_posts` e `blog_images`. O texto sobre as frases de Escher entra como rascunho:
não aparece no site até alguém da equipe revisar e um ADM publicar.

Revision ID: 0020_postulado
Revises: 0019_chamada_pelo_celular
Create Date: 2026-12-29 02:40:00

"""

from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision: str = "0020_postulado"
down_revision: str | Sequence[str] | None = "0019_chamada_pelo_celular"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ESCHER_SUMMARY = (
    "Existem frases que todo mundo entende, até alguém pedir para explicar. "
    "Uma escada impossível e uma conta de uma linha mostram por quê."
)
ESCHER_BODY = Path(__file__).with_name("0020_frases_de_escher.md")


def _choice(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, length=32, create_constraint=True)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        )
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    posts = op.create_table(
        "blog_posts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "area",
            _choice("blogarea", "matematica", "computacao", "dados", "fisica"),
            nullable=False,
        ),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("author_about", sa.String(length=160), nullable=False),
        sa.Column(
            "status",
            _choice("blogpoststatus", "rascunho", "em_revisao", "publicado"),
            nullable=False,
        ),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_blog_posts_status", "blog_posts", ["status"])
    op.create_table(
        "blog_images",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("post_id", sa.Uuid(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["post_id"], ["blog_posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_blog_images_post_id", "blog_images", ["post_id"])

    op.bulk_insert(
        posts,
        [
            {
                "id": uuid4(),
                "slug": "frases-de-escher",
                "title": "Frases de Escher",
                "summary": ESCHER_SUMMARY,
                "body": ESCHER_BODY.read_text(encoding="utf-8"),
                "area": "matematica",
                "author_name": "Equipe do Axioma",
                "author_about": "",
                "status": "rascunho",
                "version": 1,
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("blog_images")
    op.drop_table("blog_posts")
