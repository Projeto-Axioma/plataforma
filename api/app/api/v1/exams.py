from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession
from app.api.v1.auth import KeepLogin
from app.core.rate_limit import exam_start_limiter
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    ExamAnswer,
    ExamAttempt,
    ExamAttemptStatus,
    ExamQuestion,
)
from app.models.user import User
from app.schemas.selection import (
    CandidateExamQuestionResponse,
    ExamAnswerPublic,
    ExamAttemptPublic,
    ExamAttemptStateResponse,
    SaveExamAnswerRequest,
)
from app.services.audit import record_audit
from app.services.exam_grading import grade_attempt
from app.services.selection_helpers import (
    attempt_deadline,
    exam_required_for,
    exam_window_closed_reason,
    get_current_edition,
)

router = APIRouter(prefix="/exams", tags=["prova on-line"])

# Limite por conta para `POST /attempts/start` (que também retoma a prova). Não há
# limite por IP de propósito: escolas inteiras fazem a prova atrás do mesmo IP e, sem
# proxy confiável configurado, a API vê o IP do proxy do Render para todo mundo.
EXAM_START_LIMIT = 20
EXAM_START_WINDOW_SECONDS = 10 * 60

# Só quem está com a inscrição em andamento ("inscrito") começa a prova ou salva
# resposta; desistentes e desclassificados, não.
_EXAM_ELIGIBLE_STATUSES = (ApplicationStatus.INSCRITO,)


async def _enforce_start_rate_limit(current_user: CurrentUser) -> User:
    decision = exam_start_limiter.hit(
        f"exam-start:{current_user.id}",
        limit=EXAM_START_LIMIT,
        window_seconds=EXAM_START_WINDOW_SECONDS,
    )
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Muitas tentativas de iniciar a prova. Aguarde alguns minutos.",
            headers={"Retry-After": str(max(1, decision.retry_after_seconds))},
        )
    return current_user


RateLimitedExamUser = Annotated[User, Depends(_enforce_start_rate_limit)]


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


async def _finalize_if_expired(
    db: DbSession, attempt: ExamAttempt, edition: Edition
) -> bool:
    """Corrige a tentativa se o prazo acabou ou se a prova foi fechada pelo ADM.

    Antes de corrigir, trava a tentativa e relê o estado: uma resposta sendo salva termina
    antes (e entra na nota), e uma tentativa já corrigida por outra requisição não é
    corrigida de novo.
    """
    if attempt.status != ExamAttemptStatus.EM_ANDAMENTO:
        return False
    if edition.exam_open and utc_now() < attempt_deadline(attempt.expires_at, edition):
        return False
    await db.execute(
        select(ExamAttempt)
        .where(ExamAttempt.id == attempt.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if attempt.status != ExamAttemptStatus.EM_ANDAMENTO:
        return False
    await grade_attempt(db, attempt)
    await db.commit()
    await db.refresh(attempt)
    return True


def _seconds_left(attempt: ExamAttempt, edition: Edition) -> int:
    deadline = attempt_deadline(attempt.expires_at, edition)
    return max(0, int((deadline - utc_now()).total_seconds()))


async def _build_attempt_state(
    db: DbSession,
    attempt: ExamAttempt,
    edition: Edition,
) -> ExamAttemptStateResponse:
    questions = await _load_published_questions(db, attempt.edition_id)
    max_score = round(sum(q.points for q in questions), 2)

    answers_res = await db.execute(
        select(ExamAnswer).where(ExamAnswer.attempt_id == attempt.id)
    )
    answers = list(answers_res.scalars().all())

    in_progress = attempt.status == ExamAttemptStatus.EM_ANDAMENTO
    attempt_public = ExamAttemptPublic.model_validate(attempt)
    if not edition.results_published:
        # A nota imediata deixava montar o gabarito com contas extras (EXM-01).
        attempt_public = attempt_public.model_copy(update={"score": None})

    return ExamAttemptStateResponse(
        attempt=attempt_public,
        questions=[
            CandidateExamQuestionResponse.model_validate(q) for q in questions
        ],
        answers=[ExamAnswerPublic.model_validate(a) for a in answers],
        max_score=max_score,
        remaining_seconds=_seconds_left(attempt, edition) if in_progress else 0,
        results_published=edition.results_published,
    )


async def _open_attempt(
    db: DbSession, attempt: ExamAttempt, edition: Edition, keep_login: KeepLogin
) -> ExamAttemptStateResponse:
    """O estado para quem abre a prova: se ela está em andamento, o login dura até o fim dela."""
    if attempt.status == ExamAttemptStatus.EM_ANDAMENTO:
        await keep_login(_seconds_left(attempt, edition))
    return await _build_attempt_state(db, attempt, edition)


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


async def _get_attempt(
    db: DbSession, application_id: UUID, *, lock: bool = False
) -> ExamAttempt | None:
    query = select(ExamAttempt).where(ExamAttempt.application_id == application_id)
    if lock:
        # Serializa salvar resposta e enviar prova da mesma tentativa (EXM-06).
        query = query.with_for_update()
    res = await db.execute(query)
    return res.scalar_one_or_none()


@router.get("/attempts/me", response_model=ExamAttemptStateResponse)
async def get_my_exam_attempt(
    db: DbSession,
    current_user: CurrentUser,
    keep_login: KeepLogin,
) -> ExamAttemptStateResponse:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        return ExamAttemptStateResponse(results_published=edition.results_published)

    attempt = await _get_attempt(db, application.id)
    if attempt is None:
        questions = await _load_published_questions(db, edition.id)
        return ExamAttemptStateResponse(
            attempt=None,
            questions=[],
            answers=[],
            max_score=round(sum(q.points for q in questions), 2),
            remaining_seconds=edition.exam_duration_minutes * 60,
            results_published=edition.results_published,
        )

    await _finalize_if_expired(db, attempt, edition)
    return await _open_attempt(db, attempt, edition, keep_login)


@router.post("/attempts/start", response_model=ExamAttemptStateResponse)
async def start_or_resume_exam(
    db: DbSession,
    current_user: RateLimitedExamUser,
    keep_login: KeepLogin,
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

    attempt = await _get_attempt(db, application.id)

    if attempt is not None:
        await _finalize_if_expired(db, attempt, edition)
        if (
            attempt.status == ExamAttemptStatus.EM_ANDAMENTO
            and application.status not in _EXAM_ELIGIBLE_STATUSES
        ):
            # Desistente ou desclassificado não retoma a prova que deixou aberta.
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sua inscrição não está apta a realizar a prova on-line.",
            )
        return await _open_attempt(db, attempt, edition, keep_login)

    if application.status not in _EXAM_ELIGIBLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sua inscrição não está apta a realizar a prova on-line.",
        )

    if not exam_required_for(edition, application.modality):
        # Seção 3.3: a modalidade foi dispensada da prova ao fim das inscrições.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Não haverá prova on-line na sua modalidade nesta chamada: "
                "os inscritos são convocados diretamente."
            ),
        )

    now = utc_now()
    closed_reason = exam_window_closed_reason(edition, now)
    if closed_reason is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=closed_reason,
        )

    questions = await _load_published_questions(db, edition.id)
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhuma questão publicada disponível para esta prova.",
        )

    attempt = ExamAttempt(
        application_id=application.id,
        edition_id=edition.id,
        started_at=now,
        expires_at=attempt_deadline(
            now + timedelta(minutes=edition.exam_duration_minutes), edition
        ),
        status=ExamAttemptStatus.EM_ANDAMENTO,
    )
    db.add(attempt)
    try:
        await db.flush()
        await record_audit(
            db,
            actor_id=current_user.id,
            action="exam.attempt_started",
            target=str(attempt.id),
            metadata={"edition_code": edition.code},
        )
        await db.commit()
    except IntegrityError:
        # Dois "iniciar" simultâneos: a tentativa é única por inscrição.
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A prova já foi iniciada. Atualize a página para retomá-la.",
        ) from None
    await db.refresh(attempt)
    return await _open_attempt(db, attempt, edition, keep_login)


@router.put("/attempts/me/answers/{question_id}", response_model=ExamAnswerPublic)
async def save_exam_answer(
    question_id: UUID,
    payload: SaveExamAnswerRequest,
    db: DbSession,
    current_user: CurrentUser,
    keep_login: KeepLogin,
) -> ExamAnswerPublic:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tentativa de prova não encontrada.",
        )

    attempt = await _get_attempt(db, application.id, lock=True)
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

    if await _finalize_if_expired(db, attempt, edition):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "O tempo da prova terminou; suas respostas salvas "
                "foram enviadas automaticamente."
            ),
        )

    if application.status not in _EXAM_ELIGIBLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sua inscrição não está apta a realizar a prova on-line.",
        )

    closed_reason = exam_window_closed_reason(edition, utc_now())
    if closed_reason is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=closed_reason,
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

    try:
        await db.commit()
    except IntegrityError:
        # Duas gravações simultâneas da mesma questão: a resposta é única por questão.
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sua resposta foi registrada por outra requisição. Tente novamente.",
        ) from None
    await db.refresh(answer)
    await keep_login(_seconds_left(attempt, edition))
    return ExamAnswerPublic.model_validate(answer)


@router.post("/attempts/me/submit", response_model=ExamAttemptStateResponse)
async def submit_exam_attempt(
    db: DbSession,
    current_user: CurrentUser,
    keep_login: KeepLogin,
) -> ExamAttemptStateResponse:
    edition = await get_current_edition(db)
    application = await _get_candidate_application(db, edition.id, current_user.id)
    if application is None or application.is_returning_student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhuma prova encontrada para envio.",
        )

    attempt = await _get_attempt(db, application.id, lock=True)
    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inicie a prova antes de enviá-la.",
        )

    if attempt.status == ExamAttemptStatus.EM_ANDAMENTO:
        if application.status not in _EXAM_ELIGIBLE_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sua inscrição não está apta a realizar a prova on-line.",
            )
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
        await keep_login(None)

    return await _build_attempt_state(db, attempt, edition)
