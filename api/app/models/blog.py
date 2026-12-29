import enum
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.selection import _str_enum


class BlogArea(enum.StrEnum):
    MATEMATICA = "matematica"
    COMPUTACAO = "computacao"
    DADOS = "dados"
    FISICA = "fisica"


class BlogPostStatus(enum.StrEnum):
    RASCUNHO = "rascunho"
    # Pronto para um ADM ler e publicar.
    EM_REVISAO = "em_revisao"
    PUBLICADO = "publicado"


class BlogPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Texto do Postulado, o blog do Axioma."""

    __tablename__ = "blog_posts"

    # Endereço do texto no site. Acompanha o título até a primeira publicação.
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    summary: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    # Markdown, com fórmulas entre cifrões e imagens como `![descrição](imagem:<id>)`.
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    area: Mapped[BlogArea] = mapped_column(
        _str_enum(BlogArea), nullable=False, default=BlogArea.MATEMATICA
    )
    # Quem assina pode ser aluno ou convidado, sem conta na plataforma.
    author_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    author_about: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    status: Mapped[BlogPostStatus] = mapped_column(
        _str_enum(BlogPostStatus), nullable=False, default=BlogPostStatus.RASCUNHO, index=True
    )
    # O que mudar, dito pelo ADM que devolveu o texto.
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Primeira publicação: fica mesmo que o texto saia do ar e volte.
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Conta as mudanças, para ninguém gravar por cima do que outra pessoa acabou de escrever.
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class BlogImage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "blog_images"

    post_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("blog_posts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # JPEG, já reduzido e sem os dados da câmera (services/team_photos.py).
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
