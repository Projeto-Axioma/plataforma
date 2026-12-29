from dataclasses import dataclass, field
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
    CourseModality,
    DocumentReviewStatus,
    EnrollmentDocType,
    EnrollmentDocument,
    ExamAttempt,
)
from app.models.user import User
from app.schemas.selection import (
    AdminApplicationItemResponse,
    ApplicationResponse,
    SupervisorApplicationItemResponse,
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


# --- Haverá prova? (Regulamento, seção 3.3) -----------------------------------------

# Inscrições que não contam para a demanda: quem desistiu ou foi desclassificado.
_NOT_COUNTED_AS_APPLICANT = (ApplicationStatus.DESISTENTE, ApplicationStatus.NAO_SELECIONADO)
_EXAM_REQUIRED_ATTR = {
    CourseModality.MINICURSO: "minicurso_exam_required",
    CourseModality.EXTENSIVO: "extensivo_exam_required",
}


@dataclass
class CourseDemand:
    course: Course
    demand: int


@dataclass
class ModalityExamDemand:
    modality: CourseModality
    applicants: int
    vacancies: int
    exam_required: bool
    has_attempts: bool = False
    courses: list[CourseDemand] = field(default_factory=list)


def exam_required_for(edition: Edition, modality: CourseModality) -> bool:
    """Decisão gravada para a modalidade; sem decisão (inscrições abertas), há prova."""
    decided = getattr(edition, _EXAM_REQUIRED_ATTR[modality])
    return True if decided is None else bool(decided)


async def compute_exam_demand(
    db: AsyncSession, edition: Edition
) -> dict[CourseModality, ModalityExamDemand]:
    """Calcula, com as inscrições de agora, se cada modalidade precisa de prova.

    - Minicursos: há prova só se os inscritos (sem reingressantes) passam das vagas.
    - Cursos longos: a prova é dispensada só se todos cabem nos cursos pedidos (a 1ª
      opção e, para quem pediu as duas, também a 2ª) sem passar das vagas de nenhum
      curso; senão, todos os candidatos de curso longo fazem a prova.

    Se alguém da modalidade já começou a prova, ela continua valendo.
    """
    courses_res = await db.execute(
        select(Course)
        .where(Course.edition_id == edition.id, Course.is_active.is_(True))
        .order_by(Course.slug.asc())
    )
    courses = list(courses_res.scalars().all())
    minicurso = next((c for c in courses if c.modality == CourseModality.MINICURSO), None)
    long_courses = {c.id: c for c in courses if c.modality == CourseModality.EXTENSIVO}

    apps_res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.is_returning_student.is_(False),
            Application.status.not_in(_NOT_COUNTED_AS_APPLICANT),
        )
    )
    apps = list(apps_res.scalars().all())

    attempts_res = await db.execute(
        select(Application.modality)
        .join(ExamAttempt, ExamAttempt.application_id == Application.id)
        .where(Application.edition_id == edition.id)
        .distinct()
    )
    modalities_with_attempts = set(attempts_res.scalars().all())

    mini_apps = [a for a in apps if a.modality == CourseModality.MINICURSO]
    mini_vacancies = minicurso.capacity if minicurso else edition.minicursos_vacancies
    mini_has_attempts = CourseModality.MINICURSO in modalities_with_attempts
    mini = ModalityExamDemand(
        modality=CourseModality.MINICURSO,
        applicants=len(mini_apps),
        vacancies=mini_vacancies,
        exam_required=len(mini_apps) > mini_vacancies or mini_has_attempts,
        has_attempts=mini_has_attempts,
    )

    long_apps = [a for a in apps if a.modality == CourseModality.EXTENSIVO]
    demand = {course_id: 0 for course_id in long_courses}
    unplaceable = False
    for app in long_apps:
        wanted = [app.first_choice_course_id]
        if app.wants_both_courses:
            wanted.append(app.second_choice_course_id)
        for course_id in wanted:
            if course_id in demand:
                demand[course_id] += 1
            else:
                # Curso pedido fora da oferta: não dá para atender sem classificar.
                unplaceable = True
    long_has_attempts = CourseModality.EXTENSIVO in modalities_with_attempts
    over_capacity = any(demand[cid] > long_courses[cid].capacity for cid in demand)
    long = ModalityExamDemand(
        modality=CourseModality.EXTENSIVO,
        applicants=len(long_apps),
        vacancies=sum(c.capacity for c in long_courses.values()),
        exam_required=over_capacity or unplaceable or long_has_attempts,
        has_attempts=long_has_attempts,
        courses=[CourseDemand(course=c, demand=demand[c.id]) for c in long_courses.values()],
    )
    return {CourseModality.MINICURSO: mini, CourseModality.EXTENSIVO: long}


async def record_exam_requirement(db: AsyncSession, edition: Edition) -> dict[str, bool]:
    """Grava na edição a decisão de prova por modalidade (ao encerrar as inscrições)."""
    demand = await compute_exam_demand(db, edition)
    decision: dict[str, bool] = {}
    for modality, item in demand.items():
        setattr(edition, _EXAM_REQUIRED_ATTR[modality], item.exam_required)
        decision[modality.value] = item.exam_required
    return decision


async def disqualify_absent_candidates(db: AsyncSession, edition: Edition) -> int:
    """Quem precisava fazer a prova e não fez é eliminado (seção 3.3).

    Vale para inscrições ainda "inscrito", sem reingresso e sem nota, nas modalidades
    com prova. Chamado ao publicar o resultado; as tentativas pendentes já devem ter
    sido corrigidas.
    """
    res = await db.execute(
        select(Application).where(
            Application.edition_id == edition.id,
            Application.is_returning_student.is_(False),
            Application.status == ApplicationStatus.INSCRITO,
            Application.exam_score.is_(None),
        )
    )
    count = 0
    for app in res.scalars().all():
        if exam_required_for(edition, app.modality):
            app.status = ApplicationStatus.NAO_SELECIONADO
            app.ranking_position = None
            count += 1
    return count


def clear_exam_requirement(edition: Edition) -> None:
    for attr in _EXAM_REQUIRED_ATTR.values():
        setattr(edition, attr, None)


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
        city=app.city,
        neighborhood=app.neighborhood,
        available_saturdays=app.available_saturdays,
        partner_institution=app.partner_institution,
        achievements=app.achievements,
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


def serialize_supervisor_application(
    app: Application,
    user: User,
    courses_by_id: dict[UUID, Course],
) -> SupervisorApplicationItemResponse:
    """Inscrição sem dados pessoais nem documentos, para quem não é ADM."""
    base = serialize_application(app, courses_by_id, reveal_results=True)
    allowed = SupervisorApplicationItemResponse.model_fields.keys()
    return SupervisorApplicationItemResponse(
        **{k: v for k, v in base.model_dump().items() if k in allowed},
        returning_verified=(
            bool(app.returning_verified) if app.is_returning_student else None
        ),
        user_name=user.full_name,
        user_role=user.role,
    )
