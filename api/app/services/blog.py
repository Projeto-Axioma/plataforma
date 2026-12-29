"""Regras do Postulado, o blog do Axioma."""

import re
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.blog import BlogImage, BlogPost
from app.services.team_profiles import slugify

READING_WORDS_PER_MINUTE = 200
_IMAGE_RE = re.compile(r"\(imagem:([0-9a-f-]{36})\b")


async def unique_slug(db: AsyncSession, post: BlogPost) -> str:
    """Endereço a partir do título. Se já houver um igual, ganha um número no fim."""
    base = candidate = slugify(post.title)
    number = 1
    while await db.scalar(
        select(BlogPost.id).where(BlogPost.slug == candidate, BlogPost.id != post.id)
    ):
        number += 1
        candidate = f"{base}-{number}"
    return candidate


def reading_minutes(body: str) -> int:
    return max(1, round(len(body.split()) / READING_WORDS_PER_MINUTE))


def missing_to_publish(post: BlogPost) -> list[str]:
    fields = {"o resumo": post.summary, "o texto": post.body, "quem assina": post.author_name}
    return [name for name, value in fields.items() if not value.strip()]


async def drop_unused_images(db: AsyncSession, post: BlogPost) -> None:
    """Apaga as imagens que não estão no texto: elas ficariam públicas junto com ele."""
    used = [UUID(image_id) for image_id in _IMAGE_RE.findall(post.body)]
    await db.execute(
        delete(BlogImage).where(BlogImage.post_id == post.id, BlogImage.id.not_in(used))
    )
