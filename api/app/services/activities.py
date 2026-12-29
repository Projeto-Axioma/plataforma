"""Correção das atividades online e ida das notas para a planilha da turma."""

import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from fractions import Fraction
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ensure_utc
from app.models.academic import Assessment, Grade
from app.models.activity import (
    Activity,
    ActivityAnswer,
    ActivityAttempt,
    ActivityGrading,
    ActivityQuestion,
    FeedbackMoment,
    QuestionKind,
)
from app.models.base import BRASILIA, utc_now
from app.models.selection import ExamAttemptStatus
from app.services.classes import class_students

_NUMBER_RE = re.compile(r"([+-]?[0-9]+(?:\.[0-9]+)?)(?:/([0-9]+(?:\.[0-9]+)?))?")


def parse_number(text: str) -> Fraction | None:
    """Número como o aluno e o professor escrevem: "3,5", "-2" ou "7/3"."""
    cleaned = "".join(text.split()).replace(",", ".").replace("−", "-")
    match = _NUMBER_RE.fullmatch(cleaned)
    if match is None:
        return None
    numerator, denominator = match.groups(default="1")
    return Fraction(numerator) / Fraction(denominator) if Fraction(denominator) else None


def is_correct(question: ActivityQuestion, value: str) -> bool | None:
    """A resposta bate com o gabarito? Nulo em questão aberta, que a equipe corrige."""
    if question.kind == QuestionKind.ABERTA or question.correct_answer is None:
        return None
    if question.kind == QuestionKind.MULTIPLA_ESCOLHA:
        return value == question.correct_answer
    answer, expected = parse_number(value), parse_number(question.correct_answer)
    if answer is None or expected is None:
        return False
    # Em fração, para 0,1 + 0,2 não virar um erro de arredondamento.
    return abs(answer - expected) <= Fraction(str(question.tolerance))


def earned_points(
    activity: Activity, question: ActivityQuestion, answer: ActivityAnswer | None
) -> float | None:
    """Pontos do aluno na questão. Nulo enquanto falta corrigir uma questão aberta."""
    if question.is_annulled:
        return question.points
    if answer is None:
        return 0.0
    if activity.grading == ActivityGrading.RESPONDIDAS:
        return question.points
    if question.kind == QuestionKind.ABERTA:
        if answer.given_points is None:
            return None
        return min(answer.given_points, question.points)
    return question.points if is_correct(question, answer.value) else 0.0


def is_closed(activity: Activity, now: datetime) -> bool:
    return activity.due_at is not None and now >= ensure_utc(activity.due_at)


def attempt_deadline(activity: Activity, attempt: ActivityAttempt) -> datetime | None:
    """Até quando a tentativa aceita respostas: o tempo de prova ou o prazo, o que vier antes."""
    limits = []
    if activity.time_limit_minutes is not None:
        limits.append(
            ensure_utc(attempt.started_at) + timedelta(minutes=activity.time_limit_minutes)
        )
    if activity.due_at is not None:
        limits.append(ensure_utc(activity.due_at))
    return min(limits, default=None)


def is_over(activity: Activity, attempt: ActivityAttempt, now: datetime) -> bool:
    deadline = attempt_deadline(activity, attempt)
    return deadline is not None and now >= deadline


def feedback_visible(activity: Activity, now: datetime) -> bool:
    """O aluno já pode ver a nota e a correção?"""
    if activity.feedback == FeedbackMoment.APOS_PRAZO:
        return is_closed(activity, now)
    if activity.feedback == FeedbackMoment.QUANDO_LIBERAR:
        return activity.feedback_released_at is not None
    return True


async def load_questions(db: AsyncSession, activity_id: UUID) -> list[ActivityQuestion]:
    return list(
        await db.scalars(
            select(ActivityQuestion)
            .where(ActivityQuestion.activity_id == activity_id)
            .order_by(ActivityQuestion.order_index)
        )
    )


async def load_answers(db: AsyncSession, attempt_id: UUID) -> dict[UUID, ActivityAnswer]:
    """Respostas da tentativa, por questão."""
    answers = await db.scalars(
        select(ActivityAnswer).where(ActivityAnswer.attempt_id == attempt_id)
    )
    return {answer.question_id: answer for answer in answers}


async def grade_attempt(db: AsyncSession, activity: Activity, attempt: ActivityAttempt) -> None:
    """Corrige uma tentativa entregue. Fica "enviada" se há questão aberta sem pontos."""
    answers = await load_answers(db, attempt.id)
    points = [
        earned_points(activity, question, answers.get(question.id))
        for question in await load_questions(db, activity.id)
    ]
    if None in points:
        attempt.status, attempt.points = ExamAttemptStatus.ENVIADA, None
    else:
        attempt.status = ExamAttemptStatus.CORRIGIDA
        attempt.points = round(sum(points), 2)


async def deliver_attempt(
    db: AsyncSession, activity: Activity, attempt: ActivityAttempt, now: datetime
) -> None:
    """Dá a tentativa por entregue, com as respostas que estiverem salvas."""
    deadline = attempt_deadline(activity, attempt)
    attempt.submitted_at = min(now, deadline) if deadline else now
    await grade_attempt(db, activity, attempt)


async def regrade(db: AsyncSession, activity: Activity) -> None:
    """Refaz a correção de quem já entregou, depois de mudar a atividade ou uma questão."""
    attempts = await db.scalars(
        select(ActivityAttempt)
        .where(
            ActivityAttempt.activity_id == activity.id,
            ActivityAttempt.status != ExamAttemptStatus.EM_ANDAMENTO,
        )
        .order_by(ActivityAttempt.id)
        .with_for_update()
    )
    for attempt in attempts.all():
        await grade_attempt(db, activity, attempt)
    await sync_grades(db, activity)


async def grade_column(db: AsyncSession, activity: Activity) -> Assessment | None:
    """Coluna da planilha de notas que a atividade preenche."""
    return await db.scalar(select(Assessment).where(Assessment.activity_id == activity.id))


async def publish_column(db: AsyncSession, activity: Activity) -> None:
    """Cria a coluna da atividade publicada, ou a deixa igual ao que a atividade diz."""
    column = await grade_column(db, activity)
    if column is None:
        column = Assessment(course_id=activity.course_id, activity_id=activity.id)
        db.add(column)
    column.title = activity.title
    column.kind = activity.kind
    column.weight = activity.weight
    column.max_score = activity.max_score
    # A nota por questão fica na atividade; a planilha guarda só o total.
    column.question_count = 0
    column.due_date = (
        ensure_utc(activity.due_at).astimezone(BRASILIA).date() if activity.due_at else None
    )


async def sync_grades(db: AsyncSession, activity: Activity) -> None:
    """Leva as notas da atividade para a coluna dela na planilha de notas.

    Vale a melhor entrega corrigida de cada aluno. Passado o prazo, quem não entregou fica
    com zero, se o professor quis assim. Nota lançada ou ajustada à mão não muda.
    """
    if activity.published_at is None:
        return
    await db.flush()
    # A trava na coluna põe em fila as entregas simultâneas da turma.
    column = await db.scalar(
        select(Assessment).where(Assessment.activity_id == activity.id).with_for_update()
    )
    if column is None:
        return

    total = await db.scalar(
        select(func.sum(ActivityQuestion.points)).where(ActivityQuestion.activity_id == activity.id)
    )
    deliveries = await db.execute(
        select(ActivityAttempt.student_user_id, func.max(ActivityAttempt.points))
        .where(
            ActivityAttempt.activity_id == activity.id,
            ActivityAttempt.status != ExamAttemptStatus.EM_ANDAMENTO,
        )
        .group_by(ActivityAttempt.student_user_id)
    )
    # Quem entregou e ainda espera correção aparece com nulo: não tem nota nem zero.
    scores = {
        student_id: None if points is None else round(points / total * column.max_score, 2)
        for student_id, points in deliveries
    }
    if activity.missing_counts_zero and is_closed(activity, utc_now()):
        for student in await class_students(db, activity.course_id):
            scores.setdefault(student.id, 0.0)

    grades = {
        grade.student_user_id: grade
        for grade in await db.scalars(select(Grade).where(Grade.assessment_id == column.id))
    }
    for student_id, score in scores.items():
        grade = grades.get(student_id)
        if score is None:
            continue
        if grade is None:
            db.add(
                Grade(
                    assessment_id=column.id,
                    student_user_id=student_id,
                    score=score,
                    from_activity=True,
                )
            )
        elif grade.from_activity:
            grade.score = score
    for student_id, grade in grades.items():
        if grade.from_activity and scores.get(student_id) is None:
            await db.delete(grade)


async def settle_activities(db: AsyncSession, course_ids: Sequence[UUID]) -> None:
    """Fecha o que o relógio encerrou, sem depender de alguém abrir a atividade.

    Entrega as tentativas cujo tempo acabou e, passado o prazo, lança as notas e os zeros. As
    telas que mostram atividades e notas chamam esta função antes de ler.
    """
    now = utc_now()
    activities = await db.scalars(
        select(Activity).where(
            Activity.course_id.in_(course_ids),
            Activity.published_at.is_not(None),
            Activity.settled_at.is_(None),
        )
    )
    changed = False
    for activity in activities.all():
        closed = is_closed(activity, now)
        if not closed and activity.time_limit_minutes is None:
            continue
        in_progress = await db.scalars(
            select(ActivityAttempt)
            .where(
                ActivityAttempt.activity_id == activity.id,
                ActivityAttempt.status == ExamAttemptStatus.EM_ANDAMENTO,
            )
            .order_by(ActivityAttempt.id)
            .with_for_update()
        )
        late = [attempt for attempt in in_progress.all() if is_over(activity, attempt, now)]
        for attempt in late:
            await deliver_attempt(db, activity, attempt, now)
        if closed or late:
            await sync_grades(db, activity)
            changed = True
        if closed:
            activity.settled_at = now
    if changed:
        await db.commit()
