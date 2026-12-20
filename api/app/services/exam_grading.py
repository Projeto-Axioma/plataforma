from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ExamAnswer,
    ExamAttempt,
    ExamAttemptStatus,
    ExamQuestion,
)
from app.services.selection_helpers import attempt_deadline


async def grade_attempt(
    db: AsyncSession,
    attempt: ExamAttempt,
    *,
    mark_submitted: bool = True,
) -> tuple[float, float]:
    """Corrige todas as questões publicadas de uma tentativa e sincroniza a nota na inscrição."""
    questions_res = await db.execute(
        select(ExamQuestion)
        .where(
            ExamQuestion.edition_id == attempt.edition_id,
            ExamQuestion.is_published.is_(True),
        )
        .order_by(ExamQuestion.order_index.asc())
    )
    questions = list(questions_res.scalars().all())

    answers_res = await db.execute(
        select(ExamAnswer).where(ExamAnswer.attempt_id == attempt.id)
    )
    answers_by_qid = {ans.question_id: ans for ans in answers_res.scalars().all()}

    total_score = 0.0
    max_score = 0.0

    for question in questions:
        max_score += question.points
        answer = answers_by_qid.get(question.id)
        if question.is_annulled:
            total_score += question.points
            if answer is not None:
                answer.is_correct = True
                answer.points_awarded = question.points
            continue

        if answer is not None:
            is_correct = answer.selected_option.upper() == question.correct_option.upper()
            awarded = question.points if is_correct else 0.0
            answer.is_correct = is_correct
            answer.points_awarded = awarded
            total_score += awarded

    rounded_score = round(total_score, 2)
    attempt.score = rounded_score
    attempt.status = ExamAttemptStatus.CORRIGIDA
    if mark_submitted and attempt.submitted_at is None:
        attempt.submitted_at = utc_now()

    app_res = await db.execute(
        select(Application).where(Application.id == attempt.application_id)
    )
    application = app_res.scalar_one_or_none()
    if application is not None:
        application.exam_score = rounded_score

    return rounded_score, round(max_score, 2)


async def regrade_edition_attempts(db: AsyncSession, edition_id: UUID) -> int:
    """Recalcula tentativas já enviadas/corrigidas após alteração ou anulação de questão."""
    attempts_res = await db.execute(
        select(ExamAttempt).where(
            ExamAttempt.edition_id == edition_id,
            ExamAttempt.status.in_(
                [ExamAttemptStatus.ENVIADA, ExamAttemptStatus.CORRIGIDA]
            ),
        )
    )
    attempts = list(attempts_res.scalars().all())
    for attempt in attempts:
        await grade_attempt(db, attempt, mark_submitted=False)
    return len(attempts)


async def finalize_pending_attempts(
    db: AsyncSession,
    edition: Edition,
    *,
    now: datetime | None = None,
    include_unexpired: bool = False,
) -> int:
    """Corrige as tentativas "em andamento" que já não podem continuar.

    Entra quem passou do prazo (cronômetro ou fim da janela) e, com a prova fechada ou
    `include_unexpired`, todas as tentativas em andamento da edição. As respostas salvas
    contam como enviadas, como a tela da prova promete. Não faz commit.
    """
    current = now or utc_now()
    # Trava as tentativas (sempre na mesma ordem, contra impasse) antes de ler as
    # respostas: uma resposta sendo salva termina antes, e a nota já a inclui.
    attempts_res = await db.execute(
        select(ExamAttempt)
        .where(
            ExamAttempt.edition_id == edition.id,
            ExamAttempt.status == ExamAttemptStatus.EM_ANDAMENTO,
        )
        .order_by(ExamAttempt.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    finalize_all = include_unexpired or not edition.exam_open
    finalized = 0
    for attempt in attempts_res.scalars().all():
        if attempt.status != ExamAttemptStatus.EM_ANDAMENTO:
            continue
        if finalize_all or current >= attempt_deadline(attempt.expires_at, edition):
            await grade_attempt(db, attempt)
            finalized += 1
    return finalized
