"""Quem faz parte de cada turma.

Quem cursa dois cursos longos tem uma inscrição só, com o segundo curso em
`assigned_second_course_id`: toda consulta de turma precisa olhar as duas colunas.
"""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models.selection import Application, ApplicationStatus, Course
from app.models.user import User, UserRole

# Quem acompanha todas as turmas, e quem dá aula e responde por elas.
STAFF_ROLES = (UserRole.ADM, UserRole.MEMBRO, UserRole.SUPERVISOR)
TEACHER_ROLES = (UserRole.ADM, UserRole.MEMBRO)


def enrolled_in(course_id: UUID | InstrumentedAttribute[UUID]) -> ColumnElement[bool]:
    """Condição SQL: a inscrição tem matrícula confirmada nesta turma."""
    return and_(
        Application.status == ApplicationStatus.MATRICULADO,
        or_(
            Application.assigned_course_id == course_id,
            Application.assigned_second_course_id == course_id,
        ),
    )


def assigned_courses(application: Application) -> list[UUID]:
    """Turmas da inscrição: uma, ou duas para quem cursa dois cursos longos."""
    courses = (application.assigned_course_id, application.assigned_second_course_id)
    return [course_id for course_id in courses if course_id is not None]


async def is_enrolled(db: AsyncSession, user_id: UUID, course_id: UUID) -> bool:
    found = await db.scalar(
        select(Application.id).where(Application.user_id == user_id, enrolled_in(course_id))
    )
    return found is not None


async def class_students(db: AsyncSession, course_id: UUID) -> list[User]:
    """Alunos matriculados na turma, por nome."""
    rows = await db.scalars(
        select(User)
        .join(Application, Application.user_id == User.id)
        .where(enrolled_in(course_id))
        .order_by(User.full_name)
    )
    return list(rows)


async def get_course_or_404(db: AsyncSession, course_id: UUID) -> Course:
    course = await db.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Turma não encontrada.")
    return course
