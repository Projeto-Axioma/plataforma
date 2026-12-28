"""Mapa de onde vêm os alunos: a versão pública e a conferência pela coordenação."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_roles
from app.models.user import User, UserRole
from app.schemas.origins import (
    AdminStudentOriginsResponse,
    StudentOriginsResponse,
    UnplacedStudent,
)
from app.services.selection_helpers import get_current_edition
from app.services.student_origins import (
    STARTED_STATUSES,
    enrolled_students,
    published_origins,
    summarize,
)

router = APIRouter(tags=["origem dos alunos"])

AdmUser = Annotated[User, Depends(require_roles(UserRole.ADM))]


@router.get("/student-origins", response_model=StudentOriginsResponse | None)
async def get_public_student_origins(db: DbSession) -> StudentOriginsResponse | None:
    """Nulo até um ADM registrar o início das aulas."""
    return await published_origins(db)


@router.get("/admin/student-origins", response_model=AdminStudentOriginsResponse)
async def get_admin_student_origins(db: DbSession, _admin: AdmUser) -> AdminStudentOriginsResponse:
    edition = await get_current_edition(db)
    students = await enrolled_students(db, edition.id)
    return AdminStudentOriginsResponse(
        edition_id=edition.id,
        edition_code=edition.code,
        classes_started=edition.status in STARTED_STATUSES,
        enrolled=len(students),
        unplaced=[
            UnplacedStudent(
                application_id=student.application_id,
                name=student.name,
                city=student.city,
                neighborhood=student.neighborhood,
            )
            for student in students
            if student.place is None
        ],
        preview=summarize(edition, students),
    )
