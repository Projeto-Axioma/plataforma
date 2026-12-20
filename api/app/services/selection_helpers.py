from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ensure_utc
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    DocumentReviewStatus,
    EnrollmentDocType,
    EnrollmentDocument,
)
from app.models.user import User
from app.schemas.selection import (
    AdminApplicationItemResponse,
    ApplicationResponse,
)

REQUIRED_ENROLLMENT_DOC_TYPES: list[EnrollmentDocType] = [
    EnrollmentDocType.IDENTIDADE,
    EnrollmentDocType.COMPROVANTE_ESCOLAR,
    EnrollmentDocType.TERMO_ACEITE,
]


async def get_current_edition(db: AsyncSession) -> Edition:
    res = await db.execute(select(Edition).where(Edition.code == "2027.1"))
    edition = res.scalar_one_or_none()
    if edition is None:
        fallback_res = await db.execute(select(Edition).order_by(Edition.code.desc()).limit(1))
        edition = fallback_res.scalar_one_or_none()
    if edition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhuma edição ativa cadastrada.",
        )
    return edition


async def get_courses_map(db: AsyncSession, edition_id: UUID) -> dict[UUID, Course]:
    res = await db.execute(select(Course).where(Course.edition_id == edition_id))
    return {course.id: course for course in res.scalars().all()}


def exam_window_closed_reason(edition: Edition, now: datetime) -> str | None:
    """Motivo pelo qual a prova não aceita início nem respostas agora (None se aceita)."""
    if not edition.exam_open:
        return "A janela de realização da prova on-line não está aberta."
    if edition.exam_starts_at is not None and now < ensure_utc(edition.exam_starts_at):
        return "A prova on-line ainda não começou."
    if edition.exam_ends_at is not None and now >= ensure_utc(edition.exam_ends_at):
        return "O período da prova on-line já terminou."
    return None


def attempt_deadline(expires_at: datetime, edition: Edition) -> datetime:
    """Prazo efetivo de uma tentativa: o menor entre o cronômetro e o fim da janela."""
    deadline = ensure_utc(expires_at)
    if edition.exam_ends_at is not None:
        deadline = min(deadline, ensure_utc(edition.exam_ends_at))
    return deadline


async def returning_enrollment_verified(
    db: AsyncSession, *, user_id: UUID, edition_id: UUID
) -> bool:
    """Há matrícula confirmada do usuário em outra edição (reingresso legítimo)?"""
    res = await db.execute(
        select(Application.id)
        .where(
            Application.user_id == user_id,
            Application.edition_id != edition_id,
            Application.status == ApplicationStatus.MATRICULADO,
        )
        .limit(1)
    )
    return res.scalar_one_or_none() is not None


# Situações que o ranking atribui: revelam o resultado antes da hora.
_RANKING_OUTCOME_STATUSES = (ApplicationStatus.CONVOCADO, ApplicationStatus.LISTA_ESPERA)


def outcome_hidden_from_candidate(app: Application, *, results_published: bool) -> bool:
    """A convocação (ou a lista de espera) ainda não pode aparecer para o candidato?

    Vale para quem passa pela prova. O reingresso não é ranqueado: a equipe o convoca
    à mão e ele segue para a matrícula sem depender da publicação do resultado.
    """
    return (
        not results_published
        and not app.is_returning_student
        and app.status in _RANKING_OUTCOME_STATUSES
    )


def serialize_application(
    app: Application,
    courses_by_id: dict[UUID, Course],
    *,
    reveal_results: bool = False,
) -> ApplicationResponse:
    """Inscrição para o próprio candidato.

    Nota e posição só aparecem com `reveal_results` (resultado publicado). O padrão é
    esconder: quem chamar sem saber da publicação não vaza o resultado. Enquanto o
    resultado não sai, a convocação e a lista de espera aparecem como "inscrito" e a
    turma atribuída fica oculta.
    """
    hide_outcome = outcome_hidden_from_candidate(app, results_published=reveal_results)
    first_course = (
        courses_by_id.get(app.first_choice_course_id)
        if app.first_choice_course_id
        else None
    )
    second_course = (
        courses_by_id.get(app.second_choice_course_id)
        if app.second_choice_course_id
        else None
    )
    assigned_course = (
        courses_by_id.get(app.assigned_course_id)
        if app.assigned_course_id and not hide_outcome
        else None
    )
    assigned_second = (
        courses_by_id.get(app.assigned_second_course_id)
        if app.assigned_second_course_id and not hide_outcome
        else None
    )
    return ApplicationResponse(
        id=app.id,
        edition_id=app.edition_id,
        user_id=app.user_id,
        modality=app.modality,
        is_returning_student=app.is_returning_student,
        first_choice_course_id=app.first_choice_course_id,
        second_choice_course_id=app.second_choice_course_id,
        assigned_course_id=None if hide_outcome else app.assigned_course_id,
        wants_both_courses=bool(app.wants_both_courses),
        assigned_second_course_id=None if hide_outcome else app.assigned_second_course_id,
        first_choice_name=first_course.name if first_course else None,
        second_choice_name=second_course.name if second_course else None,
        assigned_course_name=assigned_course.name if assigned_course else None,
        assigned_second_course_name=assigned_second.name if assigned_second else None,
        school_name=app.school_name,
        school_type=app.school_type,
        grade_level=app.grade_level,
        birth_date=app.birth_date,
        guardian_name=app.guardian_name,
        guardian_email=app.guardian_email,
        previous_edition_note=app.previous_edition_note,
        status=ApplicationStatus.INSCRITO if hide_outcome else app.status,
        exam_score=app.exam_score if reveal_results else None,
        ranking_position=app.ranking_position if reveal_results else None,
        regulation_accepted_at=app.regulation_accepted_at,
        guardian_consent_at=app.guardian_consent_at,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


def serialize_admin_application(
    app: Application,
    user: User,
    courses_by_id: dict[UUID, Course],
    docs: list[EnrollmentDocument],
) -> AdminApplicationItemResponse:
    base = serialize_application(app, courses_by_id, reveal_results=True)
    approved_count = sum(
        1 for doc in docs if doc.review_status == DocumentReviewStatus.APROVADO
    )
    return AdminApplicationItemResponse(
        **base.model_dump(),
        admin_notes=app.admin_notes,
        # Reingresso sem conferência gravada (inscrição anterior à migration 0009) conta
        # como não verificado; só quem não pediu reingresso fica com `None`.
        returning_verified=(
            bool(app.returning_verified) if app.is_returning_student else None
        ),
        user_name=user.full_name,
        user_email=user.email,
        user_role=user.role,
        approved_docs_count=approved_count,
        total_docs_count=len(docs),
    )
