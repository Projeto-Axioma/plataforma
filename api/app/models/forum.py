from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ForumPost(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Mensagem do fórum de uma turma: uma pergunta ou a resposta a uma pergunta."""

    __tablename__ = "forum_posts"

    course_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Pergunta que esta mensagem responde; nulo na própria pergunta.
    question_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("forum_posts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    author_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    # Só em resposta: quem perguntou, ou a equipe, disse que ela resolveu a dúvida.
    is_solution: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    # Só em pergunta: última vez que quem perguntou abriu a conversa.
    author_saw_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # A mensagem removida some para os alunos. O texto fica guardado para a equipe.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Um aluno avisou a equipe sobre a mensagem, e ninguém resolveu ainda.
    reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
