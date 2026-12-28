from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from app.schemas.common import StrictSchema

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=160)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=5000)]


class ForumQuestionRequest(StrictSchema):
    title: Title
    body: Body


class ForumReplyRequest(StrictSchema):
    body: Body


class ForumSolutionRequest(StrictSchema):
    is_solution: bool


class ForumRemovalRequest(StrictSchema):
    removed: bool


class ForumReportRequest(StrictSchema):
    reported: bool


class ForumPostPublic(StrictSchema):
    id: UUID
    body: str
    author_name: str
    from_staff: bool
    is_mine: bool
    created_at: datetime
    is_solution: bool
    # Só a equipe recebe as mensagens removidas e sabe dos avisos dos alunos.
    removed: bool = False
    reported: bool = False


class ForumQuestionItem(StrictSchema):
    id: UUID
    title: str
    author_name: str
    from_staff: bool
    is_mine: bool
    created_at: datetime
    last_post_at: datetime
    replies_count: int
    solved: bool
    # Quem perguntou ainda não abriu a conversa depois da última resposta.
    has_news: bool
    removed: bool = False
    reported: bool = False


class ForumQuestionsResponse(StrictSchema):
    course_id: UUID
    course_name: str
    questions: list[ForumQuestionItem] = Field(default_factory=list)


class ForumThreadResponse(StrictSchema):
    course_id: UUID
    course_name: str
    title: str
    solved: bool
    question: ForumPostPublic
    replies: list[ForumPostPublic] = Field(default_factory=list)
