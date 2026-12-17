from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.security import ensure_utc
from app.models.base import utc_now
from app.models.selection import (
    Application,
    ExamAnswer,
    ExamAttempt,
    ExamAttemptStatus,
    ExamQuestion,
)
from app.schemas.selection import (
    CandidateExamQuestionResponse,
    ExamAnswerPublic,
    ExamAttemptPublic,
    ExamAttemptStateResponse,
    SaveExamAnswerRequest,
)
from app.services.audit import record_audit
from app.services.exam_grading import grade_attempt
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/exams", tags=["prova on-line"])


async def _load_published_questions(
    db: DbSession, edition_id: UUID
) -> list[ExamQuestion]:
    res = await db.execute(
        select(ExamQuestion)
        .where(
            ExamQuestion.edition_id == edition_id,
            ExamQuestion.is_published.is_(True),
        )
        .order_by(ExamQuestion.order_index.asc(), ExamQuestion.created_at.asc())
    )
    return list(res.scalars().all())


async def _finalize_if_expired(db: DbSession, attempt: ExamAttempt) -> bool:
    if (
        attempt.status == ExamAttemptStatus.EM_ANDAMENTO
        and utc_now() >= ensure_utc(attempt.expires_at)
    ):
        await grade_attempt(db, attempt)
        await db.commit()
        await db.refresh(attempt)
        return True
    return False


async def _build_attempt_state(
    db: DbSession,
    attempt: ExamAttempt,
) -> ExamAttemptStateResponse:
    questions = await _load_published_questions(db, attempt.edition_id)
    max_score = round(sum(q.points for q in questions), 2)

    answers_res = await db.execute(
        select(ExamAnswer).where(ExamAnswer.attempt_id == attempt.id)
    )
    answers = list(answers_res.scalars().all())

    remaining = 0
    if attempt.status == ExamAttemptStatus.EM_ANDAMENTO:
        remaining = max(
            0,
            int((ensure_utc(attempt.expires_at) - utc_now()).total_seconds()),
        )

    return ExamAttemptStateResponse(
        attempt=ExamAttemptPublic.model_validate(attempt),
        questions=[
            CandidateExamQuestionResponse.model_validate(q) for q in questions
        ],
        answers=[ExamAnswerPublic.model_validate(a) for a in answers],
        max_score=max_score,
        remaining_seconds=remaining,
    )


async def _get_candidate_application(
    db: DbSession, edition_id: UUID, user_id: UUID
) -> Application | None:
    res = await db.execute(
        select(Application).where(
            Application.edition_id == edition_id,
            Application.user_id == user_id,
        )
    )
    return res.scalar_one_or_none()


@router.get("/attempts/me", response_model=ExamAttemptStateResponse)
async def get_my_exam_attempt(
    db: DbSession,
    current_user: CurrentUser,
) -> ExamAttemptStateResponse:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        return ExamAttemptStateResponse()

    att_res = await db.execute(
        select(ExamAttempt).where(ExamAttempt.application_id == application.id)
    )
    attempt = att_res.scalar_one_or_none()
    if attempt is None:
        questions = await _load_published_questions(db, edition.id)
        return ExamAttemptStateResponse(
            attempt=None,
            questions=[],
            answers=[],
            max_score=round(sum(q.points for q in questions), 2),
            remaining_seconds=edition.exam_duration_minutes * 60,
        )

    await _finalize_if_expired(db, attempt)
    return await _build_attempt_state(db, attempt)


@router.post("/attempts/start", response_model=ExamAttemptStateResponse)
async def start_or_resume_exam(
    db: DbSession,
    current_user: CurrentUser,
) -> ExamAttemptStateResponse:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Realize sua inscrição antes de iniciar a prova on-line.",
        )

    if application.is_returning_student:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Candidatos em fluxo de reingresso são dispensados da prova on-line.",
        )

    att_res = await db.execute(
        select(ExamAttempt).where(ExamAttempt.application_id == application.id)
    )
    attempt = att_res.scalar_one_or_none()

    if attempt is not None:
        await _finalize_if_expired(db, attempt)
        return await _build_attempt_state(db, attempt)

    if not edition.exam_open:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A janela de realização da prova on-line não está aberta.",
        )

    questions = await _load_published_questions(db, edition.id)
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhuma questão publicada disponível para esta prova.",
        )

    now = utc_now()
    attempt = ExamAttempt(
        application_id=application.id,
        edition_id=edition.id,
        started_at=now,
        expires_at=now + timedelta(minutes=edition.exam_duration_minutes),
        status=ExamAttemptStatus.EM_ANDAMENTO,
    )
    db.add(attempt)
    await db.flush()

    await record_audit(
        db,
        actor_id=current_user.id,
        action="exam.attempt_started",
        target=str(attempt.id),
        metadata={"edition_code": edition.code},
    )
    await db.commit()
    await db.refresh(attempt)
    return await _build_attempt_state(db, attempt)


@router.put("/attempts/me/answers/{question_id}", response_model=ExamAnswerPublic)
async def save_exam_answer(
    question_id: UUID,
    payload: SaveExamAnswerRequest,
    db: DbSession,
    current_user: CurrentUser,
) -> ExamAnswerPublic:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tentativa de prova não encontrada.",
        )

    att_res = await db.execute(
        select(ExamAttempt).where(ExamAttempt.application_id == application.id)
    )
    attempt = att_res.scalar_one_or_none()
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inicie a prova antes de registrar respostas.",
        )

    if attempt.status != ExamAttemptStatus.EM_ANDAMENTO:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A prova já foi finalizada e não aceita novas alterações.",
        )

    if await _finalize_if_expired(db, attempt):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "O tempo limite de 3 horas foi atingido; suas respostas salvas "
                "foram enviadas automaticamente."
            ),
        )

    q_res = await db.execute(
        select(ExamQuestion).where(
            ExamQuestion.id == question_id,
            ExamQuestion.edition_id == edition.id,
            ExamQuestion.is_published.is_(True),
        )
    )
    if q_res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questão não encontrada nesta prova.",
        )

    ans_res = await db.execute(
        select(ExamAnswer).where(
            ExamAnswer.attempt_id == attempt.id,
            ExamAnswer.question_id == question_id,
        )
    )
    answer = ans_res.scalar_one_or_none()
    if answer is None:
        answer = ExamAnswer(
            attempt_id=attempt.id,
            question_id=question_id,
            selected_option=payload.selected_option,
        )
        db.add(answer)
    else:
        answer.selected_option = payload.selected_option

    await db.commit()
    await db.refresh(answer)
    return ExamAnswerPublic.model_validate(answer)


@router.post("/attempts/me/submit", response_model=ExamAttemptStateResponse)
async def submit_exam_attempt(
    db: DbSession,
    current_user: CurrentUser,
) -> ExamAttemptStateResponse:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhuma prova encontrada para envio.",
        )

    att_res = await db.execute(
        select(ExamAttempt).where(ExamAttempt.application_id == application.id)
    )
    attempt = att_res.scalar_one_or_none()
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inicie a prova antes de enviá-la.",
        )

    if attempt.status == ExamAttemptStatus.EM_ANDAMENTO:
        score, _ = await grade_attempt(db, attempt)
        await record_audit(
            db,
            actor_id=current_user.id,
            action="exam.attempt_submitted",
            target=str(attempt.id),
            metadata={"score": score},
        )
        await db.commit()
        await db.refresh(attempt)

    return await _build_attempt_state(db, attempt)
