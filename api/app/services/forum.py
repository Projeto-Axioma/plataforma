"""Situação de cada pergunta do fórum, para a lista da turma e os avisos do painel."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ensure_utc
from app.models.forum import ForumPost


@dataclass(frozen=True, slots=True)
class QuestionSummary:
    id: UUID
    course_id: UUID
    author_id: UUID | None
    title: str
    created_at: datetime
    last_post_at: datetime
    replies_count: int
    solved: bool
    # Chegou resposta depois da última vez que quem perguntou abriu a conversa.
    has_news: bool
    removed: bool
    # Há aviso de aluno à espera, inclusive sobre mensagem que o autor já apagou.
    reported: bool

    @property
    def unanswered(self) -> bool:
        return not self.removed and self.replies_count == 0


async def summarize_questions(
    db: AsyncSession, course_ids: Collection[UUID]
) -> list[QuestionSummary]:
    """Perguntas das turmas, da conversa mais recente para a mais antiga."""
    # Sem o texto das mensagens: basta saber quem escreveu, quando e em que situação está.
    posts = (
        await db.execute(
            select(
                ForumPost.id,
                ForumPost.course_id,
                ForumPost.question_id,
                ForumPost.author_id,
                ForumPost.title,
                ForumPost.created_at,
                ForumPost.author_saw_at,
                ForumPost.is_solution,
                ForumPost.removed_at,
                ForumPost.reported_at,
            )
            .where(ForumPost.course_id.in_(course_ids))
            .order_by(ForumPost.created_at)
        )
    ).all()
    replies = defaultdict(list)
    for post in posts:
        if post.question_id is not None:
            replies[post.question_id].append(post)

    summaries = []
    for question in posts:
        if question.question_id is not None:
            continue
        answers = [reply for reply in replies[question.id] if reply.removed_at is None]
        last_post_at = ensure_utc(answers[-1].created_at if answers else question.created_at)
        summaries.append(
            QuestionSummary(
                id=question.id,
                course_id=question.course_id,
                author_id=question.author_id,
                title=question.title,
                created_at=ensure_utc(question.created_at),
                last_post_at=last_post_at,
                replies_count=len(answers),
                solved=any(answer.is_solution for answer in answers),
                has_news=bool(answers)
                and last_post_at > ensure_utc(question.author_saw_at or question.created_at),
                removed=question.removed_at is not None,
                reported=any(
                    post.reported_at is not None for post in (question, *replies[question.id])
                ),
            )
        )
    return sorted(summaries, key=lambda summary: summary.last_post_at, reverse=True)
