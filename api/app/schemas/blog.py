from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field, StringConstraints

from app.models.blog import BlogArea, BlogPostStatus
from app.schemas.common import StrictORMResponse, StrictSchema

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=140)]


class BlogImagePublic(StrictORMResponse):
    id: UUID
    width: int
    height: int


class BlogPostCard(StrictSchema):
    """Texto publicado, como aparece na lista do blog."""

    slug: str
    title: str
    summary: str
    area: BlogArea
    author_name: str
    author_about: str
    published_at: datetime
    reading_minutes: int


class BlogPostPage(BlogPostCard):
    body: str
    images: list[BlogImagePublic]


class EditorPostItem(StrictORMResponse):
    id: UUID
    title: str
    area: BlogArea
    author_name: str
    status: BlogPostStatus
    review_note: str | None
    created_by_id: UUID | None
    updated_at: datetime
    published_at: datetime | None


class EditorPost(EditorPostItem):
    slug: str
    summary: str
    body: str
    author_about: str
    version: int
    images: list[BlogImagePublic]


class BlogPostCreateRequest(StrictSchema):
    title: Title


class BlogPostSaveRequest(StrictSchema):
    # A versão que a pessoa abriu. Se já houver outra, a gravação é recusada.
    version: int
    title: Title
    summary: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
    body: str = Field(max_length=40_000)
    area: BlogArea
    author_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
    author_about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


class BlogStatusRequest(StrictSchema):
    # Publicar vale para a versão que o ADM leu, e não para uma que chegou depois.
    version: int
    status: BlogPostStatus
    # Só ao devolver para rascunho.
    review_note: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=1000)
    ] = None
