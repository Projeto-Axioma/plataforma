"""Classificação e convocação da seleção (Regulamento 2027/1, seções 3.3 e 3.4).

Toda decisão é do servidor. Empates na nota são resolvidos por sorteio reprodutível:
cada modalidade tem uma semente aleatória, gerada com `secrets` na primeira
classificação e guardada na edição. A ordem entre empatados é a do SHA-256 de
"<semente>:<id da inscrição>", então reexecutar a classificação dá a mesma ordem e
qualquer pessoa com a semente (registrada na auditoria) refaz o sorteio. Ninguém é
convocado acima das vagas.
"""

import hashlib
import secrets
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edition import Edition
from app.models.selection import Application, ApplicationStatus, Course, CourseModality
from app.services.exam_grading import finalize_pending_attempts

# Fora da classificação: quem desistiu e quem a coordenação desclassificou.
EXCLUDED_FROM_RANKING = (
    ApplicationStatus.DESISTENTE,
    ApplicationStatus.NAO_SELECIONADO,
)
# Quem já tem vaga: o convocado (mesmo sem ter se matriculado ainda) e o matriculado.
# Reexecutar a classificação não tira a vaga deles; ela só conta como ocupada.
SEAT_HOLDER_STATUSES = (
    ApplicationStatus.CONVOCADO,
    ApplicationStatus.MATRICULADO,
)

_SEED_ATTR = {
    CourseModality.MINICURSO: "minicurso_draw_seed",
    CourseModality.EXTENSIVO: "extensivo_draw_seed",
}


@dataclass
class RankingResultSummary:
    convocados_minicurso: int
    convocados_extensivo: int
    lista_espera: int
    course_allocations: dict[str, int]
    attempts_finalized: int = 0
    tiebreak_seeds: dict[str, str] = field(default_factory=dict)
    seeds_created: list[str] = field(default_factory=list)
    # Convocados e matriculados que a reexecução manteve na vaga.
    seat_holders_kept: int = 0


def draw_key(seed: str, application_id: UUID) -> str:
    """Posição de uma inscrição no sorteio de desempate (menor vem antes)."""
    return hashlib.sha256(f"{seed}:{application_id}".encode()).hexdigest()


def ensure_draw_seed(edition: Edition, modality: CourseModality) -> tuple[str, bool]:
    """Devolve a semente do sorteio da modalidade, criando-a se ainda não existe."""
    attr = _SEED_ATTR[modality]
    seed = getattr(edition, attr)
    if seed:
        return seed, False
    seed = secrets.token_hex(32)
    setattr(edition, attr, seed)
    return seed, True


def _ordered(apps: list[Application], seed: str) -> list[Application]:
    return sorted(apps, key=lambda a: (-(a.exam_score or 0.0), draw_key(seed, a.id)))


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
) -> RankingResultSummary:
    """Ranqueia candidatos não-reingressantes, aloca nas vagas e marca convocados.

    Convocações anteriores são preservadas: quem já foi convocado (ou se matriculou)
    mantém a vaga e a turma; a reexecução só distribui as vagas que sobraram.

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

    # Vagas já ocupadas por quem foi convocado ou se matriculou (reingressantes ocupam
    # vagas à parte e não entram nesta conta).
    already_enrolled_counts: dict[UUID, int] = {c.id: 0 for c in active_courses}
    for app in all_apps:
        if (
            not app.is_returning_student
            and app.status in SEAT_HOLDER_STATUSES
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

    seeds: dict[str, str] = {}
    seeds_created: list[str] = []
    ordered: dict[CourseModality, list[Application]] = {}
    for modality in (CourseModality.MINICURSO, CourseModality.EXTENSIVO):
        apps = [a for a in rankable if a.modality == modality]
        if not apps:
            ordered[modality] = []
            continue
        seed, created = ensure_draw_seed(edition, modality)
        seeds[modality.value] = seed
        if created:
            seeds_created.append(modality.value)
        ordered[modality] = _ordered(apps, seed)

    convocados_minicurso = 0
    convocados_extensivo = 0
    lista_espera = 0
    kept = 0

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

    for idx, app in enumerate(ordered[CourseModality.MINICURSO]):
        app.ranking_position = idx + 1
        if app.status in SEAT_HOLDER_STATUSES:
            kept += 1
            continue
        if remaining_mini > 0:
            remaining_mini -= 1
            app.status = ApplicationStatus.CONVOCADO
            app.assigned_course_id = (
                minicurso_course.id if minicurso_course is not None else None
            )
            convocados_minicurso += 1
            if minicurso_course is not None:
                course_counts[minicurso_course.id] += 1
        else:
            app.status = ApplicationStatus.LISTA_ESPERA
            app.assigned_course_id = None
            lista_espera += 1

    # 2) Cursos longos
    remaining_ext = sum(
        max(0, c.capacity - already_enrolled_counts.get(c.id, 0))
        for c in extensivo_courses
    )

    for idx, app in enumerate(ordered[CourseModality.EXTENSIVO]):
        app.ranking_position = idx + 1
        if app.status in SEAT_HOLDER_STATUSES:
            kept += 1
            continue
        if remaining_ext > 0:
            remaining_ext -= 1
            chosen_cid = _pick_balanced_extensivo_course(
                app, extensivo_by_id, course_counts
            )
            app.status = ApplicationStatus.CONVOCADO
            app.assigned_course_id = chosen_cid
            if chosen_cid is not None:
                course_counts[chosen_cid] += 1
            convocados_extensivo += 1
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
        course_allocations=allocations_by_slug,
        attempts_finalized=attempts_finalized,
        tiebreak_seeds=seeds,
        seeds_created=seeds_created,
        seat_holders_kept=kept,
    )
