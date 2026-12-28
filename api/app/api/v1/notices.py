"""Avisos das turmas no início do painel, já que a plataforma não envia e-mail."""

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.api.v1.student_activities import list_my_activities
from app.models.activity import Activity, ActivityAttempt
from app.models.selection import Application, Course, ExamAttemptStatus
from app.models.user import UserRole
from app.schemas.notices import (
    ForumNotice,
    NoticesResponse,
    OpenActivityNotice,
    ReplyNotice,
    ReviewNotice,
)
from app.services.activities import settle_activities
from app.services.classes import STAFF_ROLES, TEACHER_ROLES, enrolled_in
from app.services.forum import summarize_questions
from app.services.selection_helpers import get_current_edition

router = APIRouter(prefix="/academic", tags=["avisos"])


@router.get("/notices", response_model=NoticesResponse)
async def get_notices(db: DbSession, user: CurrentUser) -> NoticesResponse:
    is_student = user.role == UserRole.ALUNO
    if not is_student and user.role not in STAFF_ROLES:
        return NoticesResponse()

    edition = await get_current_edition(db)
    query = (
        select(Course.id, Course.name)
        .where(Course.edition_id == edition.id, Course.is_active.is_(True))
        .order_by(Course.name)
    )
    if is_student:
        query = query.join(Application, enrolled_in(Course.id)).where(
            Application.user_id == user.id
        )
    courses = {course_id: name for course_id, name in await db.execute(query)}

    questions = [
        question
        for question in await summarize_questions(db, list(courses))
        if user.role in TEACHER_ROLES or not question.removed
    ]
    forum = []
    for course_id, course_name in courses.items():
        in_course = [question for question in questions if question.course_id == course_id]
        unanswered = sum(
            question.unanswered and question.author_id != user.id for question in in_course
        )
        reported = (
            sum(question.reported for question in in_course) if user.role in TEACHER_ROLES else 0
        )
        if unanswered or reported:
            forum.append(
                ForumNotice(
                    course_id=course_id,
                    course_name=course_name,
                    unanswered=unanswered,
                    reported=reported,
                )
            )
    notices = NoticesResponse(
        forum=forum,
        replies=[
            ReplyNotice(question_id=question.id, title=question.title)
            for question in questions
            if question.has_news and question.author_id == user.id
        ],
    )
    if is_student:
        notices.open_activities = [
            OpenActivityNotice(
                activity_id=activity.id,
                title=activity.title,
                course_name=activity.course_name,
                due_at=activity.due_at,
            )
            for activity in await list_my_activities(db, user)
            if activity.phase == "aberta" and (activity.in_progress or not activity.attempts_used)
        ]
    elif user.role in TEACHER_ROLES:
        await settle_activities(db, list(courses))
        waiting = await db.execute(
            select(Activity.id, Activity.title, Activity.course_id, func.count())
            .join(ActivityAttempt, ActivityAttempt.activity_id == Activity.id)
            .where(
                Activity.course_id.in_(courses),
                ActivityAttempt.status == ExamAttemptStatus.ENVIADA,
            )
            .group_by(Activity.id)
            .order_by(Activity.created_at)
        )
        notices.reviews = [
            ReviewNotice(
                activity_id=activity_id,
                title=title,
                course_name=courses[course_id],
                waiting=count,
            )
            for activity_id, title, course_id, count in waiting
        ]
    return notices
