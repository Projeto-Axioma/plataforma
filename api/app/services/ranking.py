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
from app.services.selection_helpers import exam_required_for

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
    double_course_allocations: int = 0
    exam_required: dict[str, bool] = field(default_factory=dict)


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


def allocate_long_course(
    app: Application,
    courses_by_id: dict[UUID, Course],
    course_counts: dict[UUID, int],
) -> list[UUID]:
    """Cursos longos em que o candidato entra na sua vez (Regulamento, seção 3.4).

    1. Quem pediu as duas opções e encontra vaga nas duas ganha as duas.
    2. Senão, a 1ª opção se houver vaga; depois a 2ª; depois o curso que não indicou.
    3. Sem vaga em nenhum curso longo, a lista é vazia (vai para a lista de espera).

    O limite de vagas de cada curso é estrito: nenhum curso passa da capacidade.
    `courses_by_id` deve vir na ordem em que os cursos não indicados são tentados.
    """

    def has_seat(course_id: UUID) -> bool:
        return (
            course_id in courses_by_id
            and course_counts[course_id] < courses_by_id[course_id].capacity
        )

    first = app.first_choice_course_id
    second = app.second_choice_course_id
    if (
        app.wants_both_courses
        and first is not None
        and second is not None
        and first != second
        and has_seat(first)
        and has_seat(second)
    ):
        return [first, second]
    for preferred in (first, second):
        if preferred is not None and has_seat(preferred):
            return [preferred]
    for course_id in courses_by_id:
        if course_id not in (first, second) and has_seat(course_id):
            return [course_id]
    return []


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
        if app.is_returning_student or app.status not in SEAT_HOLDER_STATUSES:
            continue
        for course_id in {app.assigned_course_id, app.assigned_second_course_id}:
            if course_id in already_enrolled_counts:
                already_enrolled_counts[course_id] += 1

    # Seção 3.3: na modalidade com prova, classifica quem tem nota; na modalidade sem
    # prova, todos os inscritos são convocados diretamente (a ordem do sorteio só
    # importa se as vagas mudarem depois do encerramento das inscrições).
    exam_required = {
        modality: exam_required_for(edition, modality)
        for modality in (CourseModality.MINICURSO, CourseModality.EXTENSIVO)
    }

    seeds: dict[str, str] = {}
    seeds_created: list[str] = []
    ordered: dict[CourseModality, list[Application]] = {}
    for modality, required in exam_required.items():
        apps = [
            a
            for a in all_apps
            if a.modality == modality
            and not a.is_returning_student
            and a.status not in EXCLUDED_FROM_RANKING
            and (a.exam_score is not None or not required)
        ]
        if not apps:
            ordered[modality] = []
            continue
        seed, created = ensure_draw_seed(edition, modality)
        seeds[modality.value] = seed
        if created:
            seeds_created.append(modality.value)
        ordered[modality] = (
            _ordered(apps, seed)
            if required
            else sorted(apps, key=lambda a, s=seed: draw_key(s, a.id))
        )

    convocados_minicurso = 0
    convocados_extensivo = 0
    lista_espera = 0
    kept = 0
    double_allocations = 0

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
        # Sem prova não há classificação.
        app.ranking_position = idx + 1 if exam_required[CourseModality.MINICURSO] else None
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
            app.assigned_second_course_id = None
            lista_espera += 1

    # 2) Cursos longos: lista única, alocada um a um na ordem de classificação.
    for idx, app in enumerate(ordered[CourseModality.EXTENSIVO]):
        app.ranking_position = idx + 1 if exam_required[CourseModality.EXTENSIVO] else None
        if app.status in SEAT_HOLDER_STATUSES:
            kept += 1
            continue
        chosen = allocate_long_course(app, extensivo_by_id, course_counts)
        if chosen:
            app.status = ApplicationStatus.CONVOCADO
            app.assigned_course_id = chosen[0]
            app.assigned_second_course_id = chosen[1] if len(chosen) > 1 else None
            for course_id in chosen:
                course_counts[course_id] += 1
            convocados_extensivo += 1
            if len(chosen) > 1:
                double_allocations += 1
        else:
            app.status = ApplicationStatus.LISTA_ESPERA
            app.assigned_course_id = None
            app.assigned_second_course_id = None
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
        double_course_allocations=double_allocations,
        exam_required={m.value: required for m, required in exam_required.items()},
    )
