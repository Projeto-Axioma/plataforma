"""Fórum de dúvidas de cada turma, fechado para os matriculados nela e a equipe."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.rate_limit import forum_post_limiter
from app.models.base import utc_now
from app.models.forum import ForumPost
from app.models.selection import Course
from app.models.user import User, UserRole
from app.schemas.forum import (
    ForumPostPublic,
    ForumQuestionItem,
    ForumQuestionRequest,
    ForumQuestionsResponse,
    ForumRemovalRequest,
    ForumReplyRequest,
    ForumReportRequest,
    ForumSolutionRequest,
    ForumThreadResponse,
)
from app.services.audit import record_audit
from app.services.classes import (
    STAFF_ROLES,
    TEACHER_ROLES,
    get_course_or_404,
    is_enrolled,
)
from app.services.forum import summarize_questions

router = APIRouter(prefix="/forum", tags=["fórum"])

# A supervisão lê, mas não escreve.
Writer = Annotated[User, Depends(require_roles(*TEACHER_ROLES, UserRole.ALUNO))]

# Freio contra rajadas: 12 mensagens por conta em 10 minutos.
POST_LIMIT = 12
POST_WINDOW_SECONDS = 10 * 60


async def _course_for(db: DbSession, course_id: UUID, user: User) -> Course:
    """Turma cujo fórum esta pessoa pode ver."""
    course = await get_course_or_404(db, course_id)
    if user.role not in STAFF_ROLES and not await is_enrolled(db, user.id, course.id):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Este fórum é só para quem está matriculado na turma."
        )
    return course


async def _visible_post(db: DbSession, post_id: UUID, user: User) -> tuple[ForumPost, ForumPost]:
    """A mensagem e a pergunta dela (a mesma, se for pergunta), se a pessoa pode vê-las."""
    post = await db.get(ForumPost, post_id)
    question = post
    if post is not None and post.question_id is not None:
        question = await db.get(ForumPost, post.question_id)
    if post is None or question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mensagem não encontrada.")
    await _course_for(db, question.course_id, user)
    if user.role not in STAFF_ROLES and (post.removed_at or question.removed_at):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mensagem não encontrada.")
    return post, question


def _limit_posts(user: User) -> None:
    decision = forum_post_limiter.hit(
        f"forum:{user.id}", limit=POST_LIMIT, window_seconds=POST_WINDOW_SECONDS
    )
    if not decision.allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas mensagens em pouco tempo. Aguarde alguns minutos.",
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )


def _author_fields(author: User | None, viewer: User) -> dict[str, object]:
    return {
        "author_name": author.full_name if author else "Conta apagada",
        "from_staff": author is not None and author.role in STAFF_ROLES,
        "is_mine": author is not None and author.id == viewer.id,
    }


async def _thread(db: DbSession, question: ForumPost, viewer: User) -> ForumThreadResponse:
    course = await get_course_or_404(db, question.course_id)
    is_staff = viewer.role in STAFF_ROLES
    query = (
        select(ForumPost, User)
        .outerjoin(User, User.id == ForumPost.author_id)
        .where((ForumPost.id == question.id) | (ForumPost.question_id == question.id))
        .order_by(ForumPost.created_at)
    )
    if not is_staff:
        query = query.where(ForumPost.removed_at.is_(None))
    posts = [
        (
            post,
            ForumPostPublic(
                id=post.id,
                body=post.body,
                created_at=post.created_at,
                is_solution=post.is_solution,
                removed=post.removed_at is not None,
                reported=is_staff and post.reported_at is not None,
                **_author_fields(author, viewer),
            ),
        )
        for post, author in await db.execute(query)
    ]
    replies = [public for post, public in posts if post.id != question.id]
    return ForumThreadResponse(
        course_id=course.id,
        course_name=course.name,
        title=question.title or "",
        solved=any(reply.is_solution and not reply.removed for reply in replies),
        question=next(public for post, public in posts if post.id == question.id),
        replies=replies,
    )


@router.get("/courses/{course_id}/questions", response_model=ForumQuestionsResponse)
async def list_questions(
    course_id: UUID, db: DbSession, user: CurrentUser
) -> ForumQuestionsResponse:
    course = await _course_for(db, course_id, user)
    is_staff = user.role in STAFF_ROLES
    summaries = [
        summary
        for summary in await summarize_questions(db, [course.id])
        if is_staff or not summary.removed
    ]
    author_ids = {summary.author_id for summary in summaries}
    authors = {
        author.id: author
        for author in await db.scalars(select(User).where(User.id.in_(author_ids)))
    }
    return ForumQuestionsResponse(
        course_id=course.id,
        course_name=course.name,
        questions=[
            ForumQuestionItem(
                id=summary.id,
                title=summary.title,
                created_at=summary.created_at,
                last_post_at=summary.last_post_at,
                replies_count=summary.replies_count,
                solved=summary.solved,
                has_news=summary.has_news and summary.author_id == user.id,
                removed=summary.removed,
                reported=is_staff and summary.reported,
                **_author_fields(authors.get(summary.author_id), user),
            )
            for summary in summaries
        ],
    )


@router.post(
    "/courses/{course_id}/questions",
    response_model=ForumThreadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ask_question(
    course_id: UUID, payload: ForumQuestionRequest, db: DbSession, user: Writer
) -> ForumThreadResponse:
    course = await _course_for(db, course_id, user)
    _limit_posts(user)
    question = ForumPost(
        course_id=course.id, author_id=user.id, title=payload.title, body=payload.body
    )
    db.add(question)
    await db.commit()
    return await _thread(db, question, user)


@router.get("/questions/{question_id}", response_model=ForumThreadResponse)
async def read_question(question_id: UUID, db: DbSession, user: CurrentUser) -> ForumThreadResponse:
    _, question = await _visible_post(db, question_id, user)
    if question.author_id == user.id:
        question.author_saw_at = utc_now()
        await db.commit()
    return await _thread(db, question, user)


@router.post(
    "/questions/{question_id}/replies",
    response_model=ForumThreadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def reply_to_question(
    question_id: UUID, payload: ForumReplyRequest, db: DbSession, user: Writer
) -> ForumThreadResponse:
    _, question = await _visible_post(db, question_id, user)
    if question.removed_at is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta pergunta foi removida. Restaure-a para responder."
        )
    _limit_posts(user)
    db.add(
        ForumPost(
            course_id=question.course_id,
            question_id=question.id,
            author_id=user.id,
            body=payload.body,
        )
    )
    await db.flush()
    if question.author_id == user.id:
        # Quem responde à própria pergunta está com a conversa aberta.
        question.author_saw_at = utc_now()
    await db.commit()
    return await _thread(db, question, user)


@router.put("/posts/{post_id}/solution", response_model=ForumThreadResponse)
async def mark_solution(
    post_id: UUID, payload: ForumSolutionRequest, db: DbSession, user: Writer
) -> ForumThreadResponse:
    """Diz qual resposta resolveu a dúvida. Vale uma por pergunta."""
    post, question = await _visible_post(db, post_id, user)
    if post is question:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Escolha uma das respostas.")
    if question.author_id != user.id and user.role not in TEACHER_ROLES:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Só quem perguntou ou a equipe diz qual resposta resolveu a dúvida.",
        )
    await db.execute(
        update(ForumPost).where(ForumPost.question_id == question.id).values(is_solution=False)
    )
    post.is_solution = payload.is_solution
    await db.commit()
    return await _thread(db, question, user)


@router.put("/posts/{post_id}/removal", status_code=status.HTTP_204_NO_CONTENT)
async def set_removal(
    post_id: UUID, payload: ForumRemovalRequest, db: DbSession, user: Writer
) -> None:
    """A equipe remove e restaura qualquer mensagem. O aluno só apaga a própria."""
    post, question = await _visible_post(db, post_id, user)
    if user.role not in TEACHER_ROLES:
        if post.author_id != user.id or not payload.removed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Só a equipe pode remover mensagens de outra pessoa."
            )
        if post is question and await _has_replies(db, question.id):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Sua pergunta já tem resposta. Se precisar removê-la, fale com a equipe.",
            )
    else:
        # A equipe viu a mensagem: o aviso está resolvido. Quando o próprio autor apaga, não.
        post.reported_at = None
    post.removed_at = utc_now() if payload.removed else None
    await record_audit(
        db,
        actor_id=user.id,
        action="forum.post_removed" if payload.removed else "forum.post_restored",
        target=str(post.id),
        metadata={"course_id": str(post.course_id), "own_post": post.author_id == user.id},
    )
    await db.commit()


async def _has_replies(db: DbSession, question_id: UUID) -> bool:
    found = await db.scalar(
        select(ForumPost.id)
        .where(ForumPost.question_id == question_id, ForumPost.removed_at.is_(None))
        .limit(1)
    )
    return found is not None


@router.put("/posts/{post_id}/report", status_code=status.HTTP_204_NO_CONTENT)
async def set_report(
    post_id: UUID, payload: ForumReportRequest, db: DbSession, user: Writer
) -> None:
    """O aluno avisa a equipe sobre uma mensagem. A equipe dá o aviso por resolvido."""
    post, _ = await _visible_post(db, post_id, user)
    if not payload.reported and user.role not in TEACHER_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só a equipe encerra um aviso.")
    if payload.reported == (post.reported_at is not None):
        return
    post.reported_at = utc_now() if payload.reported else None
    await record_audit(
        db,
        actor_id=user.id,
        action="forum.post_reported" if payload.reported else "forum.report_closed",
        target=str(post.id),
        metadata={"course_id": str(post.course_id)},
    )
    await db.commit()
