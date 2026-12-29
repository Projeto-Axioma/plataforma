"""Postulado, o blog do Axioma: os textos publicados e a área em que a equipe os escreve.

ADM e membros escrevem. Só um ADM publica, muda um texto no ar ou o tira do ar.
"""

import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select

from app.api.deps import DbSession, require_roles
from app.models.base import utc_now
from app.models.blog import BlogImage, BlogPost, BlogPostStatus
from app.models.user import User, UserRole
from app.schemas.blog import (
    BlogImagePublic,
    BlogPostCard,
    BlogPostCreateRequest,
    BlogPostPage,
    BlogPostSaveRequest,
    BlogStatusRequest,
    EditorPost,
    EditorPostItem,
)
from app.services.audit import record_audit
from app.services.blog import (
    drop_unused_images,
    missing_to_publish,
    reading_minutes,
    unique_slug,
)
from app.services.classes import TEACHER_ROLES
from app.services.team_photos import MAX_INPUT_BYTES, PhotoError, process_photo

router = APIRouter(prefix="/blog", tags=["blog"])

Writer = Annotated[User, Depends(require_roles(*TEACHER_ROLES))]

IMAGE_MAX_SIDE = 1600
MAX_IMAGES_PER_POST = 20


# --- O blog, para todo mundo ------------------------------------------------------------


def _card_fields(post: BlogPost) -> dict[str, object]:
    return {
        "slug": post.slug,
        "title": post.title,
        "summary": post.summary,
        "area": post.area,
        "author_name": post.author_name,
        "author_about": post.author_about,
        "published_at": post.published_at,
        "reading_minutes": reading_minutes(post.body),
    }


@router.get("/posts", response_model=list[BlogPostCard])
async def list_published(db: DbSession) -> list[BlogPostCard]:
    posts = await db.scalars(
        select(BlogPost)
        .where(BlogPost.status == BlogPostStatus.PUBLICADO)
        .order_by(BlogPost.published_at.desc())
    )
    return [BlogPostCard(**_card_fields(post)) for post in posts]


@router.get("/posts/{slug}", response_model=BlogPostPage)
async def read_published(slug: str, db: DbSession) -> BlogPostPage:
    post = await db.scalar(
        select(BlogPost).where(BlogPost.slug == slug, BlogPost.status == BlogPostStatus.PUBLICADO)
    )
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Texto não encontrado.")
    return BlogPostPage(
        **_card_fields(post), body=post.body, images=await _images_of(db, post)
    )


async def _images_of(db: DbSession, post: BlogPost) -> list[BlogImagePublic]:
    rows = await db.execute(
        select(BlogImage.id, BlogImage.width, BlogImage.height)
        .where(BlogImage.post_id == post.id)
        .order_by(BlogImage.created_at)
    )
    return [BlogImagePublic.model_validate(row) for row in rows]


def _image_response(data: bytes | None, cache_control: str) -> Response:
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem não encontrada.")
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={"Cache-Control": cache_control, "X-Content-Type-Options": "nosniff"},
    )


@router.get("/images/{image_id}")
async def get_published_image(image_id: UUID, db: DbSession) -> Response:
    data = await db.scalar(
        select(BlogImage.data)
        .join(BlogPost, BlogPost.id == BlogImage.post_id)
        .where(BlogImage.id == image_id, BlogPost.status == BlogPostStatus.PUBLICADO)
    )
    # Um dia, e não para sempre: a imagem de um texto que saiu do ar precisa sumir.
    return _image_response(data, "public, max-age=86400")


# --- A área de escrita ------------------------------------------------------------------


async def _editor_post(db: DbSession, post: BlogPost) -> EditorPost:
    fields = {
        name: getattr(post, name) for name in EditorPost.model_fields if name != "images"
    }
    return EditorPost(**fields, images=await _images_of(db, post))


async def _get_post(db: DbSession, post_id: UUID, *, version: int | None = None) -> BlogPost:
    """O texto. Com `version`, travado para mudar, se ainda for o que a pessoa tem na tela."""
    query = select(BlogPost).where(BlogPost.id == post_id)
    post = await db.scalar(query if version is None else query.with_for_update())
    if post is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este texto foi apagado.")
    if version not in (None, post.version):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Outra pessoa mudou este texto depois que você o abriu. Recarregue a página para "
            "ver como ele está agora.",
        )
    return post


def _only_adm_when_published(user: User, *statuses: BlogPostStatus) -> None:
    if BlogPostStatus.PUBLICADO in statuses and user.role != UserRole.ADM:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Só um ADM publica um texto, muda um que está no ar ou o tira do ar.",
        )


@router.get("/editor/posts", response_model=list[EditorPostItem])
async def list_for_editors(db: DbSession, _user: Writer) -> list[EditorPostItem]:
    posts = await db.scalars(select(BlogPost).order_by(BlogPost.updated_at.desc()))
    return [EditorPostItem.model_validate(post) for post in posts]


@router.post(
    "/editor/posts", response_model=EditorPost, status_code=status.HTTP_201_CREATED
)
async def create_post(payload: BlogPostCreateRequest, db: DbSession, user: Writer) -> EditorPost:
    post = BlogPost(title=payload.title, author_name=user.full_name, created_by_id=user.id)
    post.slug = await unique_slug(db, post)
    db.add(post)
    await db.commit()
    return await _editor_post(db, post)


@router.get("/editor/posts/{post_id}", response_model=EditorPost)
async def read_for_editors(post_id: UUID, db: DbSession, _user: Writer) -> EditorPost:
    return await _editor_post(db, await _get_post(db, post_id))


@router.put("/editor/posts/{post_id}", response_model=EditorPost)
async def save_post(
    post_id: UUID, payload: BlogPostSaveRequest, db: DbSession, user: Writer
) -> EditorPost:
    post = await _get_post(db, post_id, version=payload.version)
    _only_adm_when_published(user, post.status)
    for name, value in payload.model_dump(exclude={"version"}).items():
        setattr(post, name, value)
    post.version += 1
    if post.published_at is None:
        post.slug = await unique_slug(db, post)
    if post.status == BlogPostStatus.PUBLICADO:
        _require_complete(post)
        await drop_unused_images(db, post)
        await record_audit(
            db, actor_id=user.id, action="blog.published_post_changed", target=post.slug
        )
    await db.commit()
    return await _editor_post(db, post)


def _require_complete(post: BlogPost) -> None:
    missing = missing_to_publish(post)
    if missing:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"Antes, preencha {' e '.join(missing)}."
        )


@router.put("/editor/posts/{post_id}/status", response_model=EditorPost)
async def change_status(
    post_id: UUID, payload: BlogStatusRequest, db: DbSession, user: Writer
) -> EditorPost:
    """Envia para revisão, devolve, publica ou tira do ar."""
    post = await _get_post(db, post_id, version=payload.version)
    _only_adm_when_published(user, post.status, payload.status)
    if payload.status != BlogPostStatus.RASCUNHO:
        _require_complete(post)
    if payload.status == BlogPostStatus.PUBLICADO:
        post.published_at = post.published_at or utc_now()
        await drop_unused_images(db, post)
    await record_audit(
        db,
        actor_id=user.id,
        action="blog.status_changed",
        target=post.slug,
        metadata={"from": post.status.value, "to": payload.status.value},
    )
    post.status = payload.status
    post.review_note = (
        payload.review_note if payload.status == BlogPostStatus.RASCUNHO else None
    )
    post.version += 1
    await db.commit()
    return await _editor_post(db, post)


@router.delete("/editor/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(post_id: UUID, db: DbSession, user: Writer) -> None:
    post = await _get_post(db, post_id)
    if post.status == BlogPostStatus.PUBLICADO:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tire o texto do ar antes de apagar.")
    if user.role != UserRole.ADM and post.created_by_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Só quem criou o texto, ou um ADM, pode apagá-lo."
        )
    await record_audit(
        db,
        actor_id=user.id,
        action="blog.post_deleted",
        target=post.slug,
        metadata={"title": post.title},
    )
    await db.delete(post)
    await db.commit()


@router.post(
    "/editor/posts/{post_id}/images",
    response_model=BlogImagePublic,
    status_code=status.HTTP_201_CREATED,
)
async def add_image(
    post_id: UUID, db: DbSession, user: Writer, file: Annotated[UploadFile, File()]
) -> BlogImagePublic:
    """Guarda uma imagem para o texto. Ela só fica pública com ele, e se estiver nele."""
    post = await _get_post(db, post_id)
    _only_adm_when_published(user, post.status)
    count = await db.scalar(select(func.count()).where(BlogImage.post_id == post.id))
    if count >= MAX_IMAGES_PER_POST:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Um texto pode ter até {MAX_IMAGES_PER_POST} imagens."
        )
    raw = await file.read(MAX_INPUT_BYTES + 1)
    try:
        photo = await asyncio.to_thread(process_photo, raw, max_side=IMAGE_MAX_SIDE)
    except PhotoError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    image = BlogImage(post_id=post.id, data=photo.data, width=photo.width, height=photo.height)
    db.add(image)
    await db.commit()
    return BlogImagePublic.model_validate(image)


@router.get("/editor/images/{image_id}")
async def get_draft_image(image_id: UUID, db: DbSession, _user: Writer) -> Response:
    data = await db.scalar(select(BlogImage.data).where(BlogImage.id == image_id))
    return _image_response(data, "private, max-age=3600")
