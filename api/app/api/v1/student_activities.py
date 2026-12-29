"""Listas, testes e provas online da turma, do lado do aluno."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from string import ascii_uppercase
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import DbSession, require_roles
from app.api.v1.auth import KeepLogin
from app.core.security import ensure_utc
from app.models.activity import (
    Activity,
    ActivityAnswer,
    ActivityAttempt,
    ActivityGrading,
    ActivityQuestion,
    QuestionKind,
)
from app.models.base import utc_now
from app.models.selection import Application, Course, ExamAttemptStatus
from app.models.user import User, UserRole
from app.schemas.activity import (
    AnswerRequest,
    QuestionFeedback,
    StudentActivityItem,
    StudentActivityState,
    StudentAttempt,
    StudentQuestion,
)
from app.services.activities import (
    attempt_deadline,
    deliver_attempt,
    earned_points,
    feedback_visible,
    is_closed,
    is_correct,
    is_over,
    load_answers,
    load_questions,
    parse_number,
    settle_activities,
    sync_grades,
)
from app.services.audit import record_audit
from app.services.classes import enrolled_in, get_course_or_404, is_enrolled
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/academic", tags=["atividades"])

StudentUser = Annotated[User, Depends(require_roles(UserRole.ALUNO))]


async def _get_activity(db: DbSession, activity_id: UUID, student: User) -> Activity:
    """Atividade publicada de uma turma do aluno."""
    activity = await db.get(Activity, activity_id)
    if (
        activity is None
        or activity.published_at is None
        or not await is_enrolled(db, student.id, activity.course_id)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Atividade não encontrada.")
    return activity


async def _attempts(
    db: DbSession, activity_ids: Sequence[UUID], student: User
) -> dict[UUID, list[ActivityAttempt]]:
    """Tentativas do aluno por atividade, em ordem."""
    attempts: dict[UUID, list[ActivityAttempt]] = defaultdict(list)
    for attempt in await db.scalars(
        select(ActivityAttempt)
        .where(
            ActivityAttempt.activity_id.in_(activity_ids),
            ActivityAttempt.student_user_id == student.id,
        )
        .order_by(ActivityAttempt.number)
    ):
        attempts[attempt.activity_id].append(attempt)
    return attempts


def _in_progress(attempts: Sequence[ActivityAttempt]) -> bool:
    return bool(attempts) and attempts[-1].status == ExamAttemptStatus.EM_ANDAMENTO


def _seconds_left(activity: Activity, attempt: ActivityAttempt, now: datetime) -> int | None:
    """Quanto falta de prova; nulo se a atividade não tem tempo marcado."""
    deadline = attempt_deadline(activity, attempt)
    if activity.time_limit_minutes is None or deadline is None:
        return None
    return max(0, int((deadline - now).total_seconds()))


def _item(
    activity: Activity,
    course_name: str,
    attempts: Sequence[ActivityAttempt],
    *,
    question_count: int,
    total_points: float,
    now: datetime,
) -> StudentActivityItem:
    graded = activity.grading != ActivityGrading.SEM_NOTA
    if activity.opens_at is not None and now < ensure_utc(activity.opens_at):
        phase = "em_breve"
    else:
        phase = "encerrada" if is_closed(activity, now) else "aberta"
    points = [attempt.points for attempt in attempts if attempt.points is not None]
    return StudentActivityItem(
        id=activity.id,
        course_id=activity.course_id,
        course_name=course_name,
        title=activity.title,
        kind=activity.kind,
        grading=activity.grading,
        weight=activity.weight if graded else None,
        max_score=activity.max_score if graded else None,
        phase=phase,
        opens_at=activity.opens_at,
        due_at=activity.due_at,
        time_limit_minutes=activity.time_limit_minutes,
        max_attempts=activity.max_attempts,
        attempts_used=len(attempts),
        in_progress=_in_progress(attempts),
        question_count=question_count,
        total_points=round(total_points, 2),
        best_points=max(points, default=None) if feedback_visible(activity, now) else None,
    )


async def _state(db: DbSession, activity: Activity, student: User) -> StudentActivityState:
    now = utc_now()
    course = await get_course_or_404(db, activity.course_id)
    questions = await load_questions(db, activity.id)
    attempts = (await _attempts(db, [activity.id], student))[activity.id]
    item = _item(
        activity,
        course.name,
        attempts,
        question_count=len(questions),
        total_points=sum(question.points for question in questions),
        now=now,
    )
    can_start = (
        item.phase == "aberta" and not item.in_progress and len(attempts) < activity.max_attempts
    )
    visible = feedback_visible(activity, now)
    state = StudentActivityState(
        activity=item,
        instructions=activity.instructions,
        feedback=activity.feedback,
        feedback_visible=visible,
        can_start=can_start,
        attempt=None,
        questions=[],
    )
    if not attempts:
        return state

    attempt = attempts[-1]
    corrected = visible and not item.in_progress
    state.attempt = StudentAttempt(
        number=attempt.number,
        status=attempt.status,
        submitted_at=attempt.submitted_at,
        remaining_seconds=_seconds_left(activity, attempt, now) if item.in_progress else None,
        points=attempt.points if corrected else None,
    )
    answers = await load_answers(db, attempt.id)
    for question in questions:
        answer = answers.get(question.id)
        feedback = None
        if corrected:
            feedback = QuestionFeedback(
                points=earned_points(activity, question, answer),
                correct=is_correct(question, answer.value) if answer else None,
                comment=answer.comment if answer else "",
                # Com tentativa sobrando, o gabarito estragaria a próxima.
                correct_answer=None if can_start else question.correct_answer,
                explanation="" if can_start else question.explanation,
            )
        state.questions.append(
            StudentQuestion(
                id=question.id,
                kind=question.kind,
                statement=question.statement,
                options=question.options,
                points=question.points,
                is_annulled=question.is_annulled,
                value=answer.value if answer else None,
                feedback=feedback,
            )
        )
    return state


async def _open(
    db: DbSession, activity: Activity, student: User, keep_login: KeepLogin
) -> StudentActivityState:
    """O estado para quem abre a página: se está respondendo, o login dura até o fim da prova."""
    state = await _state(db, activity, student)
    if state.attempt is not None and state.activity.in_progress:
        await keep_login(state.attempt.remaining_seconds)
    return state


@router.get("/student-activities", response_model=list[StudentActivityItem])
async def list_my_activities(db: DbSession, student: StudentUser) -> list[StudentActivityItem]:
    """Atividades publicadas das turmas do aluno, da que vence antes para a que vence depois."""
    edition = await get_current_edition(db)
    course_names = {
        course_id: name
        for course_id, name in await db.execute(
            select(Course.id, Course.name)
            .join(Application, enrolled_in(Course.id))
            .where(Course.edition_id == edition.id, Application.user_id == student.id)
        )
    }
    await settle_activities(db, list(course_names))
    activities = (
        await db.scalars(
            select(Activity)
            .where(
                Activity.course_id.in_(course_names),
                Activity.published_at.is_not(None),
            )
            .order_by(Activity.due_at.is_(None), Activity.due_at, Activity.published_at)
        )
    ).all()
    ids = [activity.id for activity in activities]
    totals = {
        activity_id: (count, points)
        for activity_id, count, points in await db.execute(
            select(
                ActivityQuestion.activity_id,
                func.count(),
                func.sum(ActivityQuestion.points),
            )
            .where(ActivityQuestion.activity_id.in_(ids))
            .group_by(ActivityQuestion.activity_id)
        )
    }
    attempts = await _attempts(db, ids, student)
    now = utc_now()
    items = []
    for activity in activities:
        question_count, total_points = totals.get(activity.id, (0, 0.0))
        items.append(
            _item(
                activity,
                course_names[activity.course_id],
                attempts[activity.id],
                question_count=question_count,
                total_points=total_points,
                now=now,
            )
        )
    return items


@router.get("/student-activities/{activity_id}", response_model=StudentActivityState)
async def get_my_activity(
    activity_id: UUID, db: DbSession, student: StudentUser, keep_login: KeepLogin
) -> StudentActivityState:
    activity = await _get_activity(db, activity_id, student)
    await settle_activities(db, [activity.course_id])
    return await _open(db, activity, student, keep_login)


@router.post("/student-activities/{activity_id}/attempts", response_model=StudentActivityState)
async def start_attempt(
    activity_id: UUID, db: DbSession, student: StudentUser, keep_login: KeepLogin
) -> StudentActivityState:
    activity = await _get_activity(db, activity_id, student)
    await settle_activities(db, [activity.course_id])
    state = await _open(db, activity, student, keep_login)
    if state.activity.in_progress:
        return state
    if not state.can_start:
        reasons = {
            "em_breve": "Esta atividade ainda não abriu.",
            "encerrada": "O prazo desta atividade já acabou.",
            "aberta": "Você já usou todas as tentativas desta atividade.",
        }
        raise HTTPException(status.HTTP_409_CONFLICT, reasons[state.activity.phase])
    db.add(
        ActivityAttempt(
            activity_id=activity.id,
            student_user_id=student.id,
            number=state.activity.attempts_used + 1,
            started_at=utc_now(),
        )
    )
    try:
        await db.commit()
    except IntegrityError:
        # Dois cliques em "Começar": o primeiro já abriu esta tentativa.
        await db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A atividade já foi iniciada. Atualize a página."
        ) from None
    return await _open(db, activity, student, keep_login)


async def _lock_attempt(db: DbSession, activity: Activity, student: User) -> ActivityAttempt | None:
    """Tentativa em andamento, travada: salvar e entregar não se atropelam."""
    return await db.scalar(
        select(ActivityAttempt)
        .where(
            ActivityAttempt.activity_id == activity.id,
            ActivityAttempt.student_user_id == student.id,
            ActivityAttempt.status == ExamAttemptStatus.EM_ANDAMENTO,
        )
        .with_for_update()
    )


@router.put(
    "/student-activities/{activity_id}/answers/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def save_answer(
    activity_id: UUID,
    question_id: UUID,
    payload: AnswerRequest,
    db: DbSession,
    student: StudentUser,
    keep_login: KeepLogin,
) -> None:
    activity = await _get_activity(db, activity_id, student)
    attempt = await _lock_attempt(db, activity, student)
    if attempt is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta entrega já terminou. Atualize a página."
        )
    now = utc_now()
    if is_over(activity, attempt, now):
        await deliver_attempt(db, activity, attempt, now)
        await sync_grades(db, activity)
        await db.commit()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "O tempo acabou. As respostas que já estavam salvas foram entregues.",
        )

    question = await db.get(ActivityQuestion, question_id)
    if question is None or question.activity_id != activity.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Questão não encontrada.")
    value = payload.value
    if value and question.kind == QuestionKind.MULTIPLA_ESCOLHA:
        if value not in list(ascii_uppercase[: len(question.options)]):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Alternativa inválida.")
    if value and question.kind == QuestionKind.NUMERICA:
        if len(value) > 40 or parse_number(value) is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, "Escreva só o número, como 3,5 ou 7/3."
            )

    answer = (await load_answers(db, attempt.id)).get(question.id)
    if answer is None:
        if value:
            db.add(ActivityAnswer(attempt_id=attempt.id, question_id=question.id, value=value))
    elif value:
        answer.value = value
    else:
        await db.delete(answer)
    await db.commit()
    await keep_login(_seconds_left(activity, attempt, now))


@router.post("/student-activities/{activity_id}/submit", response_model=StudentActivityState)
async def submit_attempt(
    activity_id: UUID, db: DbSession, student: StudentUser, keep_login: KeepLogin
) -> StudentActivityState:
    activity = await _get_activity(db, activity_id, student)
    attempt = await _lock_attempt(db, activity, student)
    # Sem tentativa em andamento, a entrega já aconteceu: por aqui ou porque o tempo acabou.
    if attempt is not None:
        await deliver_attempt(db, activity, attempt, utc_now())
        await sync_grades(db, activity)
        await record_audit(
            db,
            actor_id=student.id,
            action="activity.submitted",
            target=str(attempt.id),
            metadata={"activity_id": str(activity.id), "points": attempt.points},
        )
        await db.commit()
        await keep_login(None)
    return await _state(db, activity, student)
