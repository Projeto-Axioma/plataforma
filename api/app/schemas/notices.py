from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import StrictSchema


class ForumNotice(StrictSchema):
    course_id: UUID
    course_name: str
    # Perguntas de outras pessoas sem nenhuma resposta.
    unanswered: int
    # Conversas com aviso de aluno à espera; só para quem modera.
    reported: int


class ReplyNotice(StrictSchema):
    """Chegou resposta a uma pergunta da própria pessoa."""

    question_id: UUID
    title: str


class OpenActivityNotice(StrictSchema):
    """Atividade aberta que o aluno ainda não entregou."""

    activity_id: UUID
    title: str
    course_name: str
    due_at: datetime | None


class ReviewNotice(StrictSchema):
    """Atividade com questão aberta à espera de correção."""

    activity_id: UUID
    title: str
    course_name: str
    waiting: int


class NoticesResponse(StrictSchema):
    forum: list[ForumNotice] = Field(default_factory=list)
    replies: list[ReplyNotice] = Field(default_factory=list)
    open_activities: list[OpenActivityNotice] = Field(default_factory=list)
    reviews: list[ReviewNotice] = Field(default_factory=list)
