"""Listas, testes e provas online da turma, do lado de quem dá a aula."""

from collections import defaultdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, distinct, func, select

from app.api.deps import DbSession, require_roles
from app.core.security import ensure_utc
from app.models.academic import Assessment, Grade
from app.models.activity import (
    Activity,
    ActivityAnswer,
    ActivityAttempt,
    ActivityGrading,
    ActivityQuestion,
    QuestionKind,
)
from app.models.base import utc_now
from app.models.selection import ExamAttemptStatus
from app.models.user import User
from app.schemas.activity import (
    MAX_QUESTIONS,
    ActivityRequest,
    ActivityResultsResponse,
    AttemptReviewResponse,
    AttemptSummary,
    CourseActivitiesResponse,
    FeedbackReleaseRequest,
    GradeColumn,
    QuestionOrderRequest,
    QuestionRequest,
    QuestionStats,
    ReviewedAnswer,
    ReviewRequest,
    StaffActivityDetail,
    StaffActivityItem,
    StaffQuestion,
    StudentResult,
)
from app.services.activities import (
    earned_points,
    grade_attempt,
    grade_column,
    is_closed,
    is_correct,
    load_answers,
    load_questions,
    publish_column,
    regrade,
    settle_activities,
    sync_grades,
)
from app.services.audit import record_audit
from app.services.classes import TEACHER_ROLES, class_students, get_course_or_404

router = APIRouter(prefix="/academic", tags=["atividades"])

TeamStaff = Annotated[User, Depends(require_roles(*TEACHER_ROLES))]


async def _get_activity(db: DbSession, activity_id: UUID) -> Activity:
    activity = await db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Atividade não encontrada.")
    return activity


async def _get_question(db: DbSession, question_id: UUID) -> tuple[ActivityQuestion, Activity]:
    question = await db.get(ActivityQuestion, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Questão não encontrada.")
    return question, await _get_activity(db, question.activity_id)


async def _has_attempts(db: DbSession, activity: Activity) -> bool:
    found = await db.scalar(
        select(ActivityAttempt.id).where(ActivityAttempt.activity_id == activity.id).limit(1)
    )
    return found is not None


async def _require_no_attempts(db: DbSession, activity: Activity) -> None:
    if await _has_attempts(db, activity):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A turma já começou a responder: não dá mais para incluir, tirar ou reordenar "
            "questões. Se uma delas tem erro, corrija o texto ou anule a questão.",
        )


async def _columns(db: DbSession, course_id: UUID) -> list[GradeColumn]:
    with_grades = set(
        await db.scalars(
            select(Grade.assessment_id)
            .distinct()
            .join(Assessment, Assessment.id == Grade.assessment_id)
            .where(Assessment.course_id == course_id)
        )
    )
    columns = await db.scalars(
        select(Assessment).where(Assessment.course_id == course_id).order_by(Assessment.created_at)
    )
    return [
        GradeColumn(
            id=column.id,
            title=column.title,
            kind=column.kind,
            weight=column.weight,
            max_score=column.max_score,
            activity_id=column.activity_id,
            has_grades=column.id in with_grades,
        )
        for column in columns
    ]


async def _detail(db: DbSession, activity: Activity) -> StaffActivityDetail:
    course = await get_course_or_404(db, activity.course_id)
    columns = await _columns(db, course.id)
    return StaffActivityDetail(
        id=activity.id,
        course_id=course.id,
        course_name=course.name,
        title=activity.title,
        kind=activity.kind,
        instructions=activity.instructions,
        grading=activity.grading,
        weight=activity.weight,
        max_score=activity.max_score,
        column_id=next(
            (column.id for column in columns if column.activity_id == activity.id), None
        ),
        missing_counts_zero=activity.missing_counts_zero,
        opens_at=activity.opens_at,
        due_at=activity.due_at,
        time_limit_minutes=activity.time_limit_minutes,
        max_attempts=activity.max_attempts,
        feedback=activity.feedback,
        feedback_released=activity.feedback_released_at is not None,
        published=activity.published_at is not None,
        closed=is_closed(activity, utc_now()),
        has_attempts=await _has_attempts(db, activity),
        questions=[
            StaffQuestion.model_validate(question)
            for question in await load_questions(db, activity.id)
        ],
        columns=columns,
    )


# --- Coluna da planilha de notas --------------------------------------------------------


async def _column_has_grades(db: DbSession, column: Assessment) -> bool:
    found = await db.scalar(select(Grade.id).where(Grade.assessment_id == column.id).limit(1))
    return found is not None


async def _leave_column(db: DbSession, activity: Activity) -> None:
    """Tira a atividade da planilha de notas, o que só dá antes de haver nota."""
    column = await grade_column(db, activity)
    if column is None:
        return
    if await _column_has_grades(db, column):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Esta atividade já tem nota na planilha da turma e precisa continuar valendo nota.",
        )
    if ensure_utc(column.created_at) < ensure_utc(activity.created_at):
        # A coluna é anterior à atividade: o professor a criou, e ela fica para ele.
        column.activity_id = None
    else:
        await db.delete(column)
    await db.flush()


async def _choose_column(db: DbSession, activity: Activity, column_id: UUID | None) -> None:
    """Liga a atividade à coluna que o professor escolheu, se ela estiver livre."""
    if activity.grading == ActivityGrading.SEM_NOTA:
        await _leave_column(db, activity)
        return
    current = await grade_column(db, activity)
    if column_id == (current.id if current else None):
        return
    if current is not None and activity.published_at is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Esta atividade já tem a coluna dela na planilha de notas, e não dá para trocar.",
        )
    if current is not None:
        current.activity_id = None
        await db.flush()
    if column_id is None:
        return
    column = await db.get(Assessment, column_id)
    if column is None or column.course_id != activity.course_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Coluna não encontrada nesta turma.")
    if column.activity_id is not None or await _column_has_grades(db, column):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Escolha uma coluna vazia: essa já tem nota ou é de outra atividade.",
        )
    column.activity_id = activity.id
    await db.flush()


async def _publish_column(db: DbSession, activity: Activity) -> None:
    if activity.grading == ActivityGrading.SEM_NOTA:
        return
    # A importação de notas do Google Sheets acha a coluna pelo título.
    same_title = await db.scalar(
        select(Assessment.id)
        .where(
            Assessment.course_id == activity.course_id,
            func.lower(Assessment.title) == activity.title.lower(),
            Assessment.activity_id.is_distinct_from(activity.id),
        )
        .limit(1)
    )
    if same_title is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f'A planilha de notas já tem uma coluna "{activity.title}". Mude o título da '
            "atividade ou escolha essa coluna para receber as notas.",
        )
    await publish_column(db, activity)


# --- Atividades -------------------------------------------------------------------------


@router.get("/courses/{course_id}/activities", response_model=CourseActivitiesResponse)
async def list_activities(
    course_id: UUID, db: DbSession, _staff: TeamStaff
) -> CourseActivitiesResponse:
    course = await get_course_or_404(db, course_id)
    await settle_activities(db, [course.id])
    activities = (
        await db.scalars(
            select(Activity)
            .where(Activity.course_id == course.id)
            .order_by(Activity.created_at.desc())
        )
    ).all()
    ids = [activity.id for activity in activities]
    question_counts = {
        activity_id: count
        for activity_id, count in await db.execute(
            select(ActivityQuestion.activity_id, func.count())
            .where(ActivityQuestion.activity_id.in_(ids))
            .group_by(ActivityQuestion.activity_id)
        )
    }
    deliveries = {
        activity_id: (students, waiting)
        for activity_id, students, waiting in await db.execute(
            select(
                ActivityAttempt.activity_id,
                func.count(distinct(ActivityAttempt.student_user_id)),
                func.count(case((ActivityAttempt.status == ExamAttemptStatus.ENVIADA, 1))),
            )
            .where(
                ActivityAttempt.activity_id.in_(ids),
                ActivityAttempt.status != ExamAttemptStatus.EM_ANDAMENTO,
            )
            .group_by(ActivityAttempt.activity_id)
        )
    }
    now = utc_now()
    items = []
    for activity in activities:
        students, waiting = deliveries.get(activity.id, (0, 0))
        items.append(
            StaffActivityItem(
                id=activity.id,
                title=activity.title,
                kind=activity.kind,
                grading=activity.grading,
                published=activity.published_at is not None,
                opens_at=activity.opens_at,
                due_at=activity.due_at,
                closed=is_closed(activity, now),
                question_count=question_counts.get(activity.id, 0),
                students_delivered=students,
                waiting_review=waiting,
            )
        )
    return CourseActivitiesResponse(
        course_id=course.id,
        course_name=course.name,
        enrolled_count=len(await class_students(db, course.id)),
        activities=items,
    )


def _apply(activity: Activity, payload: ActivityRequest) -> None:
    for name, value in payload.model_dump(exclude={"column_id"}).items():
        setattr(activity, name, value)


@router.post(
    "/courses/{course_id}/activities",
    response_model=StaffActivityDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_activity(
    course_id: UUID, payload: ActivityRequest, db: DbSession, actor: TeamStaff
) -> StaffActivityDetail:
    course = await get_course_or_404(db, course_id)
    activity = Activity(course_id=course.id, created_by_id=actor.id)
    _apply(activity, payload)
    db.add(activity)
    await db.flush()
    await _choose_column(db, activity, payload.column_id)
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.created",
        target=str(activity.id),
        metadata={"course_id": str(course.id), "kind": activity.kind.value},
    )
    await db.commit()
    return await _detail(db, activity)


@router.get("/activities/{activity_id}", response_model=StaffActivityDetail)
async def get_activity(activity_id: UUID, db: DbSession, _staff: TeamStaff) -> StaffActivityDetail:
    return await _detail(db, await _get_activity(db, activity_id))


@router.put("/activities/{activity_id}", response_model=StaffActivityDetail)
async def update_activity(
    activity_id: UUID, payload: ActivityRequest, db: DbSession, actor: TeamStaff
) -> StaffActivityDetail:
    activity = await _get_activity(db, activity_id)
    _apply(activity, payload)
    await _choose_column(db, activity, payload.column_id)
    if activity.published_at is not None:
        await _publish_column(db, activity)
        # O prazo e o modo de avaliar podem ter mudado: refaz as notas.
        activity.settled_at = None
        await regrade(db, activity)
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.updated",
        target=str(activity.id),
        metadata={
            "grading": activity.grading.value,
            "weight": activity.weight,
            "max_score": activity.max_score,
            "due_at": activity.due_at.isoformat() if activity.due_at else None,
        },
    )
    await db.commit()
    await settle_activities(db, [activity.course_id])
    return await _detail(db, activity)


@router.post("/activities/{activity_id}/publish", response_model=StaffActivityDetail)
async def publish_activity(
    activity_id: UUID, db: DbSession, actor: TeamStaff
) -> StaffActivityDetail:
    """Mostra a atividade à turma e, se vale nota, põe a coluna dela na planilha."""
    activity = await _get_activity(db, activity_id)
    if activity.published_at is not None:
        return await _detail(db, activity)
    if not await load_questions(db, activity.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Inclua pelo menos uma questão antes de publicar."
        )
    now = utc_now()
    if is_closed(activity, now):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "O prazo já passou. Mude o prazo antes de publicar."
        )
    activity.published_at = now
    await _publish_column(db, activity)
    await record_audit(db, actor_id=actor.id, action="activity.published", target=str(activity.id))
    await db.commit()
    return await _detail(db, activity)


@router.put("/activities/{activity_id}/feedback-release", response_model=StaffActivityDetail)
async def release_feedback(
    activity_id: UUID, payload: FeedbackReleaseRequest, db: DbSession, actor: TeamStaff
) -> StaffActivityDetail:
    """Libera ou esconde a nota e a correção, na atividade em que isso é feito à mão."""
    activity = await _get_activity(db, activity_id)
    activity.feedback_released_at = utc_now() if payload.released else None
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.feedback_released" if payload.released else "activity.feedback_hidden",
        target=str(activity.id),
    )
    await db.commit()
    return await _detail(db, activity)


@router.delete("/activities/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_activity(activity_id: UUID, db: DbSession, actor: TeamStaff) -> None:
    activity = await _get_activity(db, activity_id)
    if await _has_attempts(db, activity):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A turma já respondeu esta atividade, e apagá-la levaria as respostas junto. Para "
            "encerrá-la, mude o prazo para agora.",
        )
    await _leave_column(db, activity)
    await db.delete(activity)
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.deleted",
        target=str(activity.id),
        metadata={"course_id": str(activity.course_id), "title": activity.title},
    )
    await db.commit()


# --- Questões ---------------------------------------------------------------------------


@router.post(
    "/activities/{activity_id}/questions",
    response_model=StaffActivityDetail,
    status_code=status.HTTP_201_CREATED,
)
async def add_question(
    activity_id: UUID, payload: QuestionRequest, db: DbSession, _staff: TeamStaff
) -> StaffActivityDetail:
    activity = await _get_activity(db, activity_id)
    await _require_no_attempts(db, activity)
    questions = await load_questions(db, activity.id)
    if len(questions) >= MAX_QUESTIONS:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Cada atividade aceita até {MAX_QUESTIONS} questões."
        )
    db.add(
        ActivityQuestion(
            activity_id=activity.id,
            order_index=questions[-1].order_index + 1 if questions else 1,
            **payload.model_dump(),
        )
    )
    await db.commit()
    return await _detail(db, activity)


@router.put("/activity-questions/{question_id}", response_model=StaffActivityDetail)
async def update_question(
    question_id: UUID, payload: QuestionRequest, db: DbSession, actor: TeamStaff
) -> StaffActivityDetail:
    question, activity = await _get_question(db, question_id)
    if payload.kind != question.kind or len(payload.options) != len(question.options):
        await _require_no_attempts(db, activity)
    for name, value in payload.model_dump().items():
        setattr(question, name, value)
    if activity.published_at is not None:
        await regrade(db, activity)
        await record_audit(
            db,
            actor_id=actor.id,
            action="activity.question_updated",
            target=str(activity.id),
            metadata={"question_id": str(question.id), "annulled": question.is_annulled},
        )
    await db.commit()
    return await _detail(db, activity)


@router.delete("/activity-questions/{question_id}", response_model=StaffActivityDetail)
async def delete_question(
    question_id: UUID, db: DbSession, _staff: TeamStaff
) -> StaffActivityDetail:
    question, activity = await _get_question(db, question_id)
    await _require_no_attempts(db, activity)
    if activity.published_at is not None and len(await load_questions(db, activity.id)) == 1:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "A atividade publicada precisa de pelo menos uma questão."
        )
    await db.delete(question)
    await db.commit()
    return await _detail(db, activity)


@router.put("/activities/{activity_id}/question-order", response_model=StaffActivityDetail)
async def reorder_questions(
    activity_id: UUID, payload: QuestionOrderRequest, db: DbSession, _staff: TeamStaff
) -> StaffActivityDetail:
    activity = await _get_activity(db, activity_id)
    await _require_no_attempts(db, activity)
    questions = {question.id: question for question in await load_questions(db, activity.id)}
    if sorted(payload.question_ids) != sorted(questions):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "As questões mudaram. Atualize a página e tente de novo."
        )
    for index, question_id in enumerate(payload.question_ids, start=1):
        questions[question_id].order_index = index
    await db.commit()
    return await _detail(db, activity)


# --- Resultados e correção --------------------------------------------------------------


@router.get("/activities/{activity_id}/results", response_model=ActivityResultsResponse)
async def get_results(
    activity_id: UUID, db: DbSession, _staff: TeamStaff
) -> ActivityResultsResponse:
    activity = await _get_activity(db, activity_id)
    await settle_activities(db, [activity.course_id])
    questions = await load_questions(db, activity.id)

    attempts_by_student: dict[UUID, list[AttemptSummary]] = defaultdict(list)
    for attempt in await db.scalars(
        select(ActivityAttempt)
        .where(ActivityAttempt.activity_id == activity.id)
        .order_by(ActivityAttempt.number)
    ):
        attempts_by_student[attempt.student_user_id].append(AttemptSummary.model_validate(attempt))

    values_by_question: dict[UUID, list[str]] = defaultdict(list)
    for question_id, value in await db.execute(
        select(ActivityAnswer.question_id, ActivityAnswer.value)
        .join(ActivityAttempt, ActivityAttempt.id == ActivityAnswer.attempt_id)
        .where(
            ActivityAttempt.activity_id == activity.id,
            ActivityAttempt.status != ExamAttemptStatus.EM_ANDAMENTO,
        )
    ):
        values_by_question[question_id].append(value)

    column = await grade_column(db, activity)
    grades = {
        grade.student_user_id: grade
        for grade in await db.scalars(
            select(Grade).where(Grade.assessment_id == (column.id if column else None))
        )
    }
    return ActivityResultsResponse(
        total_points=round(sum(question.points for question in questions), 2),
        delivered=sum(
            attempt.status != ExamAttemptStatus.EM_ANDAMENTO
            for attempts in attempts_by_student.values()
            for attempt in attempts
        ),
        students=[
            StudentResult(
                student_user_id=student.id,
                full_name=student.full_name,
                attempts=attempts_by_student[student.id],
                score=grade.score if (grade := grades.get(student.id)) else None,
                adjusted=grade is not None and not grade.from_activity,
            )
            for student in await class_students(db, activity.course_id)
        ],
        questions=[
            QuestionStats(
                question_id=question.id,
                answered=len(values_by_question[question.id]),
                correct=None
                if question.kind == QuestionKind.ABERTA
                else sum(
                    bool(is_correct(question, value)) for value in values_by_question[question.id]
                ),
            )
            for question in questions
        ],
    )


async def _review(
    db: DbSession, activity: Activity, attempt: ActivityAttempt
) -> AttemptReviewResponse:
    answers = await load_answers(db, attempt.id)
    student = await db.get(User, attempt.student_user_id)
    reviewed = []
    for question in await load_questions(db, activity.id):
        answer = answers.get(question.id)
        reviewed.append(
            ReviewedAnswer(
                question_id=question.id,
                value=answer.value if answer else None,
                points=earned_points(activity, question, answer),
                correct=is_correct(question, answer.value) if answer else None,
                given_points=answer.given_points if answer else None,
                comment=answer.comment if answer else "",
            )
        )
    return AttemptReviewResponse(
        attempt=AttemptSummary.model_validate(attempt),
        student_name=student.full_name if student else "",
        answers=reviewed,
    )


async def _get_attempt(db: DbSession, attempt_id: UUID) -> tuple[ActivityAttempt, Activity]:
    """Entrega terminada, travada para a correção."""
    attempt = await db.scalar(
        select(ActivityAttempt).where(ActivityAttempt.id == attempt_id).with_for_update()
    )
    if attempt is None or attempt.status == ExamAttemptStatus.EM_ANDAMENTO:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entrega não encontrada.")
    return attempt, await _get_activity(db, attempt.activity_id)


@router.get("/activity-attempts/{attempt_id}", response_model=AttemptReviewResponse)
async def get_attempt(attempt_id: UUID, db: DbSession, _staff: TeamStaff) -> AttemptReviewResponse:
    attempt, activity = await _get_attempt(db, attempt_id)
    return await _review(db, activity, attempt)


@router.put("/activity-attempts/{attempt_id}/review", response_model=AttemptReviewResponse)
async def review_attempt(
    attempt_id: UUID, payload: ReviewRequest, db: DbSession, actor: TeamStaff
) -> AttemptReviewResponse:
    """Pontos das questões abertas e comentários da equipe."""
    attempt, activity = await _get_attempt(db, attempt_id)
    questions = {question.id: question for question in await load_questions(db, activity.id)}
    answers = await load_answers(db, attempt.id)
    for item in payload.answers:
        question, answer = questions.get(item.question_id), answers.get(item.question_id)
        if question is None or answer is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "O aluno não respondeu uma das questões enviadas."
            )
        answer.comment = item.comment
        if question.kind != QuestionKind.ABERTA:
            continue
        if item.points is not None and item.points > question.points:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"A questão {question.order_index} vale até {question.points:g} ponto(s).",
            )
        answer.given_points = item.points
    await grade_attempt(db, activity, attempt)
    await sync_grades(db, activity)
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.attempt_reviewed",
        target=str(attempt.id),
        metadata={"activity_id": str(activity.id), "points": attempt.points},
    )
    await db.commit()
    return await _review(db, activity, attempt)


@router.post(
    "/activities/{activity_id}/students/{student_id}/restore-grade",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def restore_grade(
    activity_id: UUID, student_id: UUID, db: DbSession, actor: TeamStaff
) -> None:
    """Desfaz o ajuste à mão: a nota do aluno volta a acompanhar a atividade."""
    activity = await _get_activity(db, activity_id)
    column = await grade_column(db, activity)
    grade = column and await db.scalar(
        select(Grade).where(Grade.assessment_id == column.id, Grade.student_user_id == student_id)
    )
    if not grade:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Este aluno não tem nota na atividade.")
    old_score = grade.score
    grade.from_activity = True
    await sync_grades(db, activity)
    await record_audit(
        db,
        actor_id=actor.id,
        action="activity.grade_restored",
        target=str(activity.id),
        metadata={"student_user_id": str(student_id), "old_score": old_score},
    )
    await db.commit()
