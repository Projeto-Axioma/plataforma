from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edition import Edition
from app.models.selection import Application, ApplicationStatus, Course, CourseModality
from app.services.exam_grading import finalize_pending_attempts

# Situações que a reexecução do ranking não pode alterar: quem já se matriculou, quem
# desistiu e quem a coordenação desclassificou ("não selecionado").
EXCLUDED_FROM_RANKING = (
    ApplicationStatus.MATRICULADO,
    ApplicationStatus.DESISTENTE,
    ApplicationStatus.NAO_SELECIONADO,
)


@dataclass
class RankingResultSummary:
    convocados_minicurso: int
    convocados_extensivo: int
    lista_espera: int
    ties_included: int
    course_allocations: dict[str, int]
    attempts_finalized: int = 0


def _pick_balanced_extensivo_course(
    app: Application,
    courses_by_id: dict[UUID, Course],
    course_counts: dict[UUID, int],
) -> UUID | None:
    """Aloca em 1ª opção, depois 2ª opção, senão no curso extensivo menos cheio."""
    if not courses_by_id:
        return None

    for preferred_id in (app.first_choice_course_id, app.second_choice_course_id):
        if preferred_id is not None and preferred_id in courses_by_id:
            course = courses_by_id[preferred_id]
            if course_counts[preferred_id] < course.capacity:
                return preferred_id

    # Todos os preferidos já atingiram a capacidade: balanceia entre todos os cursos ativos.
    def _sort_key(cid: UUID) -> tuple[int, int, int, str]:
        course = courses_by_id[cid]
        overflow = max(0, course_counts[cid] - course.capacity)
        preference_rank = (
            0
            if cid == app.first_choice_course_id
            else (1 if cid == app.second_choice_course_id else 2)
        )
        return (overflow, course_counts[cid], preference_rank, course.slug)

    return min(courses_by_id.keys(), key=_sort_key)


async def run_edition_ranking(
    db: AsyncSession,
    edition: Edition,
    *,
    include_ties_at_cutoff: bool = True,
) -> RankingResultSummary:
    """Ranqueia candidatos não-reingressantes, aloca turmas equilibradas e marca convocados.

    Antes de ranquear, corrige as tentativas que ficaram "em andamento" depois do prazo
    (o candidato deixou o cronômetro acabar sem voltar ao site): as respostas salvas
    contam. Quem chama deve garantir que a prova está fechada.
    """
    attempts_finalized = await finalize_pending_attempts(db, edition)

    courses_res = await db.execute(
        select(Course)
        .where(Course.edition_id == edition.id, Course.is_active.is_(True))
        .order_by(Course.slug.asc())
    )
    active_courses = list(courses_res.scalars().all())
    minicurso_course = next(
        (c for c in active_courses if c.modality == CourseModality.MINICURSO), None
    )
    extensivo_courses = [
        c for c in active_courses if c.modality == CourseModality.EXTENSIVO
    ]
    extensivo_by_id = {c.id: c for c in extensivo_courses}

    apps_res = await db.execute(
        select(Application).where(Application.edition_id == edition.id)
    )
    all_apps = list(apps_res.scalars().all())

    already_enrolled_counts: dict[UUID, int] = {c.id: 0 for c in active_courses}
    for app in all_apps:
        if (
            not app.is_returning_student
            and app.status == ApplicationStatus.MATRICULADO
            and app.assigned_course_id in already_enrolled_counts
        ):
            already_enrolled_counts[app.assigned_course_id] += 1

    rankable = [
        app
        for app in all_apps
        if not app.is_returning_student
        and app.exam_score is not None
        and app.status not in EXCLUDED_FROM_RANKING
    ]

    minicurso_apps = sorted(
        [a for a in rankable if a.modality == CourseModality.MINICURSO],
        key=lambda a: (-(a.exam_score or 0.0), a.created_at, str(a.id)),
    )
    extensivo_apps = sorted(
        [a for a in rankable if a.modality == CourseModality.EXTENSIVO],
        key=lambda a: (-(a.exam_score or 0.0), a.created_at, str(a.id)),
    )

    convocados_minicurso = 0
    convocados_extensivo = 0
    lista_espera = 0
    ties_included = 0

    course_counts: dict[UUID, int] = dict(already_enrolled_counts)

    # 1) Minicursos
    minicurso_cap = (
        minicurso_course.capacity
        if minicurso_course is not None
        else edition.minicursos_vacancies
    )
    minicurso_already = (
        already_enrolled_counts.get(minicurso_course.id, 0)
        if minicurso_course is not None
        else 0
    )
    remaining_mini = max(0, minicurso_cap - minicurso_already)
    mini_cutoff = (
        minicurso_apps[remaining_mini - 1].exam_score
        if remaining_mini > 0 and len(minicurso_apps) >= remaining_mini
        else (minicurso_apps[-1].exam_score if remaining_mini > 0 and minicurso_apps else None)
    )

    for idx, app in enumerate(minicurso_apps):
        app.ranking_position = idx + 1
        within_slots = idx < remaining_mini
        tied_at_cutoff = (
            include_ties_at_cutoff
            and remaining_mini > 0
            and mini_cutoff is not None
            and app.exam_score == mini_cutoff
        )
        if within_slots or tied_at_cutoff:
            app.status = ApplicationStatus.CONVOCADO
            app.assigned_course_id = (
                minicurso_course.id if minicurso_course is not None else None
            )
            convocados_minicurso += 1
            if minicurso_course is not None:
                course_counts[minicurso_course.id] += 1
            if not within_slots:
                ties_included += 1
        else:
            app.status = ApplicationStatus.LISTA_ESPERA
            app.assigned_course_id = None
            lista_espera += 1

    # 2) Extensivos (cursos longos com 1ª e 2ª opção balanceadas)
    remaining_ext = sum(
        max(0, c.capacity - already_enrolled_counts.get(c.id, 0))
        for c in extensivo_courses
    )
    ext_cutoff = (
        extensivo_apps[remaining_ext - 1].exam_score
        if remaining_ext > 0 and len(extensivo_apps) >= remaining_ext
        else (extensivo_apps[-1].exam_score if remaining_ext > 0 and extensivo_apps else None)
    )

    for idx, app in enumerate(extensivo_apps):
        app.ranking_position = idx + 1
        within_slots = idx < remaining_ext
        tied_at_cutoff = (
            include_ties_at_cutoff
            and remaining_ext > 0
            and ext_cutoff is not None
            and app.exam_score == ext_cutoff
        )
        if within_slots or tied_at_cutoff:
            chosen_cid = _pick_balanced_extensivo_course(
                app, extensivo_by_id, course_counts
            )
            app.status = ApplicationStatus.CONVOCADO
            app.assigned_course_id = chosen_cid
            if chosen_cid is not None:
                course_counts[chosen_cid] += 1
            convocados_extensivo += 1
            if not within_slots:
                ties_included += 1
        else:
            app.status = ApplicationStatus.LISTA_ESPERA
            app.assigned_course_id = None
            lista_espera += 1

    allocations_by_slug = {
        c.slug: course_counts.get(c.id, 0) for c in active_courses
    }

    return RankingResultSummary(
        convocados_minicurso=convocados_minicurso,
        convocados_extensivo=convocados_extensivo,
        lista_espera=lista_espera,
        ties_included=ties_included,
        course_allocations=allocations_by_slug,
        attempts_finalized=attempts_finalized,
    )
