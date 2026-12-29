"""Seleção e inscrição conforme o Regulamento 2027/1 (v1.1), seções 3.2 a 3.7 e 5."""

import hashlib
from datetime import date, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import exams as exams_module
from app.api.v1 import selection as selection_module
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import User, UserRole
from tests.application_payload import HOME_AND_SATURDAYS

PASSWORD = "senha-candidato-123"


@pytest.fixture(autouse=True)
def _reset_selection_limiters() -> None:
    exams_module.exam_start_limiter.reset()
    selection_module.application_create_limiter.reset()


async def _register(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"Candidato {email}", "password": PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["user"]


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


def _birth_for_age(age: int) -> str:
    today = date.today()
    # Um dia a menos que o aniversário de `age` anos: idade exata `age`.
    return (today.replace(year=today.year - age) - timedelta(days=1)).isoformat()


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "modality": "minicurso",
        "is_returning_student": False,
        "school_name": "Escola Estadual",
        **HOME_AND_SATURDAYS,
        "school_type": "publica",
        "grade_level": "2_em",
        "birth_date": _birth_for_age(20),
        "accepts_regulation": True,
    }
    payload.update(overrides)
    return payload


# --- Inscrição (seção 1 e seção 7) ------------------------------------------------


async def test_minimum_age_is_twelve(client: AsyncClient) -> None:
    await _register(client, "onze@exemplo.org")
    minor_extra = {
        "guardian_name": "Responsável",
        "guardian_email": "resp@exemplo.org",
        "guardian_consent": True,
        "grade_level": "8_ef",
    }
    eleven = await client.post(
        "/api/v1/selection/applications",
        json=_payload(birth_date=_birth_for_age(11), **minor_extra),
    )
    assert eleven.status_code == 422
    assert "12 anos" in eleven.text

    twelve = await client.post(
        "/api/v1/selection/applications",
        json=_payload(birth_date=_birth_for_age(12), **minor_extra),
    )
    assert twelve.status_code == 201, twelve.text


async def test_regulation_declaration_is_required_and_stored(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "declara@exemplo.org")
    missing = await client.post(
        "/api/v1/selection/applications", json=_payload(accepts_regulation=False)
    )
    assert missing.status_code == 422
    assert "Regulamento" in missing.text

    created = await client.post("/api/v1/selection/applications", json=_payload())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["regulation_accepted_at"] is not None
    # Adulto: não há declaração do responsável.
    assert body["guardian_consent_at"] is None

    app = (
        await db_session.execute(
            select(Application).where(Application.id == UUID(body["id"]))
        )
    ).scalar_one()
    assert app.regulation_accepted_at is not None
    audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "selection.application_created")
        )
    ).scalar_one()
    assert audit.metadata_json["regulation_version"] == "2027/1 (v1.1)"


async def test_minor_needs_guardian_consent_declaration(client: AsyncClient) -> None:
    await _register(client, "menor@exemplo.org")
    minor = {
        "birth_date": _birth_for_age(15),
        "grade_level": "1_em",
        "guardian_name": "Responsável Legal",
        "guardian_email": "resp@exemplo.org",
    }
    without = await client.post("/api/v1/selection/applications", json=_payload(**minor))
    assert without.status_code == 422
    assert "responsável legal" in without.text

    with_consent = await client.post(
        "/api/v1/selection/applications",
        json=_payload(guardian_consent=True, **minor),
    )
    assert with_consent.status_code == 201, with_consent.text
    assert with_consent.json()["guardian_consent_at"] is not None


# --- Nota no certificado só a pedido (seção 5) ------------------------------------


async def test_new_application_does_not_include_cr_by_default(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "cr@exemplo.org")
    created = await client.post("/api/v1/selection/applications", json=_payload())
    assert created.status_code == 201, created.text
    app = (
        await db_session.execute(
            select(Application).where(Application.id == UUID(created.json()["id"]))
        )
    ).scalar_one()
    assert app.include_cr_in_certificate is False

    server_default = Application.__table__.c.include_cr_in_certificate.server_default
    assert server_default is not None
    assert str(server_default.arg.compile(dialect=postgresql.dialect())) == "false"


# --- Nome do curso longo -----------------------------------------------------------


async def test_long_course_is_named_probabilidade_e_calculo(client: AsyncClient) -> None:
    await _register(client, "nome@exemplo.org")
    courses = (await client.get("/api/v1/selection/current")).json()["courses"]
    names = {c["slug"]: c["name"] for c in courses}
    assert names["calculo-probabilidade"] == "Probabilidade e Cálculo"


# --- Apoio para a classificação ----------------------------------------------------


async def _edition(db: AsyncSession) -> Edition:
    edition = (
        await db.execute(select(Edition).where(Edition.code == "2027.1"))
    ).scalar_one()
    await db.refresh(edition)
    return edition


async def _courses(db: AsyncSession, edition: Edition) -> dict[str, Course]:
    rows = (
        await db.execute(select(Course).where(Course.edition_id == edition.id))
    ).scalars()
    return {c.slug: c for c in rows}


async def _set_capacity(db: AsyncSession, capacities: dict[str, int]) -> None:
    edition = await _edition(db)
    for slug, course in (await _courses(db, edition)).items():
        if slug in capacities:
            course.capacity = capacities[slug]
    await db.commit()


_counter = {"n": 0}


async def _make_app(
    db: AsyncSession,
    client: AsyncClient,
    *,
    modality: CourseModality = CourseModality.MINICURSO,
    score: float | None = None,
    first: Course | None = None,
    second: Course | None = None,
    wants_both: bool = False,
    returning: bool = False,
    status: ApplicationStatus = ApplicationStatus.INSCRITO,
) -> Application:
    _counter["n"] += 1
    user = await _register(client, f"cand{_counter['n']}@exemplo.org")
    edition = await _edition(db)
    extra: dict[str, object] = {}
    if wants_both:
        extra["wants_both_courses"] = True
    app = Application(
        edition_id=edition.id,
        user_id=UUID(user["id"]),
        modality=modality,
        is_returning_student=returning,
        first_choice_course_id=first.id if first else None,
        second_choice_course_id=second.id if second else None,
        school_name="Escola Teste",
        school_type=SchoolType.PUBLICA,
        grade_level=GradeLevel.EM_2,
        birth_date=date(2006, 4, 10),
        status=status,
        exam_score=score,
        **extra,
    )
    db.add(app)
    await db.commit()
    await db.refresh(app)
    return app


async def _reload(db: AsyncSession, app: Application) -> Application:
    await db.refresh(app)
    return app


async def _run_ranking(client: AsyncClient, db: AsyncSession) -> dict[str, object]:
    edition = await _edition(db)
    await _dev_login(client, UserRole.ADM)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/run-ranking", json={}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


# --- Empate por sorteio, sem passar das vagas (seção 3.3) ---------------------------


async def test_tie_at_cutoff_is_drawn_and_never_exceeds_vacancies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 2})
    tied = [await _make_app(db_session, client, score=5.0) for _ in range(3)]
    top = await _make_app(db_session, client, score=9.0)

    summary = await _run_ranking(client, db_session)
    assert summary["convocados_minicurso"] == 2
    assert summary["lista_espera"] == 2

    edition = await _edition(db_session)
    seed = summary["tiebreak_seeds"]["minicurso"]
    assert seed == edition.minicurso_draw_seed and len(seed) == 64
    assert (await _reload(db_session, top)).status == ApplicationStatus.CONVOCADO

    # A ordem entre os empatados é a do sorteio público: SHA-256 de "semente:id".
    expected = sorted(
        tied, key=lambda a: hashlib.sha256(f"{seed}:{a.id}".encode()).hexdigest()
    )
    reloaded = [await _reload(db_session, a) for a in expected]
    assert [a.ranking_position for a in reloaded] == [2, 3, 4]
    assert [a.status for a in reloaded] == [
        ApplicationStatus.CONVOCADO,
        ApplicationStatus.LISTA_ESPERA,
        ApplicationStatus.LISTA_ESPERA,
    ]

    audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "selection.ranking_executed")
        )
    ).scalar_one()
    assert audit.metadata_json["tiebreak_seeds"]["minicurso"] == seed


async def test_draw_seed_is_kept_and_rerun_gives_same_order(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 1})
    apps = [await _make_app(db_session, client, score=7.0) for _ in range(4)]
    first = await _run_ranking(client, db_session)
    positions = {a.id: (await _reload(db_session, a)).ranking_position for a in apps}

    second = await _run_ranking(client, db_session)
    assert second["tiebreak_seeds"] == first["tiebreak_seeds"]
    assert {
        a.id: (await _reload(db_session, a)).ranking_position for a in apps
    } == positions


async def test_include_ties_option_was_removed(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    edition = await _edition(db_session)
    await _dev_login(client, UserRole.ADM)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/run-ranking",
        json={"include_ties_at_cutoff": True},
    )
    assert resp.status_code == 422


# --- Reexecutar a classificação não desconvoca ninguém ------------------------------


async def test_rerun_keeps_convoked_candidates(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 2})
    a = await _make_app(db_session, client, score=6.0)
    b = await _make_app(db_session, client, score=5.0)
    late = await _make_app(db_session, client, score=1.0)
    await _run_ranking(client, db_session)
    assert (await _reload(db_session, late)).status == ApplicationStatus.LISTA_ESPERA

    # Uma questão anulada sobe a nota de quem estava na lista de espera.
    late = await _reload(db_session, late)
    late.exam_score = 10.0
    await db_session.commit()

    summary = await _run_ranking(client, db_session)
    assert summary["seat_holders_kept"] == 2
    assert summary["convocados_minicurso"] == 0
    for app in (a, b):
        app = await _reload(db_session, app)
        assert app.status == ApplicationStatus.CONVOCADO
        assert app.assigned_course_id is not None
    late = await _reload(db_session, late)
    assert late.status == ApplicationStatus.LISTA_ESPERA
    assert late.ranking_position == 1


# --- Alocação nos cursos longos (seção 3.4) -----------------------------------------


async def test_long_course_allocation_follows_regulation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(
        db_session, {"algebra": 2, "analise": 2, "calculo-probabilidade": 2}
    )
    edition = await _edition(db_session)
    courses = await _courses(db_session, edition)
    alg, ana, cal = courses["algebra"], courses["analise"], courses["calculo-probabilidade"]
    ext = CourseModality.EXTENSIVO

    both = await _make_app(
        db_session, client, modality=ext, score=10, first=alg, second=ana, wants_both=True
    )
    b = await _make_app(db_session, client, modality=ext, score=9, first=alg, second=ana)
    c = await _make_app(db_session, client, modality=ext, score=8, first=alg, second=ana)
    # Pediu as duas, mas as duas estão completas: segue a regra normal (curso não indicado).
    d = await _make_app(
        db_session, client, modality=ext, score=7, first=alg, second=ana, wants_both=True
    )
    e = await _make_app(db_session, client, modality=ext, score=6, first=ana, second=alg)
    f = await _make_app(db_session, client, modality=ext, score=5, first=cal, second=alg)

    summary = await _run_ranking(client, db_session)
    assert summary["course_allocations"] == {
        "minicursos": 0,
        "algebra": 2,
        "analise": 2,
        "calculo-probabilidade": 2,
    }
    assert summary["double_course_allocations"] == 1
    assert summary["convocados_extensivo"] == 5
    assert summary["lista_espera"] == 1

    both = await _reload(db_session, both)
    assert (both.assigned_course_id, both.assigned_second_course_id) == (alg.id, ana.id)
    assert (await _reload(db_session, b)).assigned_course_id == alg.id
    assert (await _reload(db_session, c)).assigned_course_id == ana.id
    d = await _reload(db_session, d)
    assert (d.assigned_course_id, d.assigned_second_course_id) == (cal.id, None)
    assert (await _reload(db_session, e)).assigned_course_id == cal.id
    f = await _reload(db_session, f)
    assert f.status == ApplicationStatus.LISTA_ESPERA
    assert f.assigned_course_id is None


async def test_wants_both_with_one_full_course_takes_single_seat(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(
        db_session, {"algebra": 1, "analise": 1, "calculo-probabilidade": 1}
    )
    edition = await _edition(db_session)
    courses = await _courses(db_session, edition)
    alg, ana = courses["algebra"], courses["analise"]
    ext = CourseModality.EXTENSIVO
    await _make_app(db_session, client, modality=ext, score=10, first=ana, second=alg)
    both = await _make_app(
        db_session, client, modality=ext, score=9, first=alg, second=ana, wants_both=True
    )
    summary = await _run_ranking(client, db_session)
    assert summary["double_course_allocations"] == 0
    both = await _reload(db_session, both)
    assert (both.assigned_course_id, both.assigned_second_course_id) == (alg.id, None)


async def test_wants_both_is_stored_and_only_for_long_courses(
    client: AsyncClient,
) -> None:
    await _register(client, "duas@exemplo.org")
    courses = (await client.get("/api/v1/selection/current")).json()["courses"]
    ext = [c for c in courses if c["modality"] == "extensivo"]
    mini = await client.post(
        "/api/v1/selection/applications", json=_payload(wants_both_courses=True)
    )
    assert mini.status_code == 422

    created = await client.post(
        "/api/v1/selection/applications",
        json=_payload(
            modality="extensivo",
            first_choice_course_id=ext[0]["id"],
            second_choice_course_id=ext[1]["id"],
            wants_both_courses=True,
        ),
    )
    assert created.status_code == 201, created.text
    assert created.json()["wants_both_courses"] is True


# --- Reingresso (seção 3.7) ---------------------------------------------------------


async def test_returning_student_gets_two_long_courses_outside_vacancies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"algebra": 1, "analise": 1})
    edition = await _edition(db_session)
    courses = await _courses(db_session, edition)
    alg, ana = courses["algebra"], courses["analise"]
    ext = CourseModality.EXTENSIVO
    returning = await _make_app(
        db_session, client, modality=ext, first=alg, second=ana,
        wants_both=True, returning=True,
    )
    regular = await _make_app(db_session, client, modality=ext, score=3, first=alg, second=ana)

    await _dev_login(client, UserRole.ADM)
    resp = await client.patch(
        f"/api/v1/admin/selection/applications/{returning.id}",
        json={"status": "convocado"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["assigned_course_id"] == str(alg.id)
    assert body["assigned_second_course_id"] == str(ana.id)

    # Vagas à parte: o reingressante não tira a vaga de Álgebra do candidato regular.
    summary = await _run_ranking(client, db_session)
    regular = await _reload(db_session, regular)
    assert regular.status == ApplicationStatus.CONVOCADO
    assert regular.assigned_course_id == alg.id
    assert summary["course_allocations"]["algebra"] == 1


# --- Dispensa de prova por modalidade (seção 3.3) ------------------------------------


async def _set_registration(
    client: AsyncClient, db: AsyncSession, *, is_open: bool
) -> dict[str, object]:
    edition = await _edition(db)
    await _dev_login(client, UserRole.ADM)
    resp = await client.patch(
        f"/api/v1/admin/selection/editions/{edition.id}",
        json={"registration_open": is_open},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _requirement(client: AsyncClient, db: AsyncSession) -> dict[str, dict]:
    edition = await _edition(db)
    await _dev_login(client, UserRole.ADM)
    resp = await client.get(
        f"/api/v1/admin/selection/editions/{edition.id}/exam-requirement"
    )
    assert resp.status_code == 200, resp.text
    return {m["modality"]: m for m in resp.json()["modalities"]}


async def test_minicurso_without_exam_when_applicants_fit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 2})
    apps = [await _make_app(db_session, client) for _ in range(2)]
    # Reingressante não conta para a demanda.
    await _make_app(db_session, client, returning=True)

    before = await _requirement(client, db_session)
    assert before["minicurso"]["exam_required_now"] is False
    assert before["minicurso"]["exam_required"] is None
    assert before["minicurso"]["applicants"] == 2

    closed = await _set_registration(client, db_session, is_open=False)
    assert closed["minicurso_exam_required"] is False
    # Nenhum candidato de curso longo: nada passa das vagas, sem prova também.
    assert closed["extensivo_exam_required"] is False
    after = await _requirement(client, db_session)
    assert after["minicurso"]["exam_required"] is False

    # O candidato vê a decisão e não consegue iniciar a prova.
    edition = await _edition(db_session)
    edition.exam_open = True
    await db_session.commit()
    user_id = apps[0].user_id
    user = (await db_session.execute(select(User).where(User.id == user_id))).scalar_one()
    login = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    assert login.status_code == 200
    current = (await client.get("/api/v1/selection/current")).json()
    assert current["edition"]["minicurso_exam_required"] is False
    start = await client.post("/api/v1/exams/attempts/start")
    assert start.status_code == 403
    assert "Não haverá prova" in start.text

    edition.exam_open = False
    await db_session.commit()
    summary = await _run_ranking(client, db_session)
    assert summary["exam_required"]["minicurso"] is False
    assert summary["convocados_minicurso"] == 2
    for app in apps:
        app = await _reload(db_session, app)
        assert app.status == ApplicationStatus.CONVOCADO
        assert app.ranking_position is None


async def test_minicurso_exam_when_applicants_exceed_vacancies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 2})
    for _ in range(3):
        await _make_app(db_session, client)
    closed = await _set_registration(client, db_session, is_open=False)
    assert closed["minicurso_exam_required"] is True

    # Reabrir as inscrições deixa a decisão pendente de novo.
    reopened = await _set_registration(client, db_session, is_open=True)
    assert reopened["minicurso_exam_required"] is None


async def test_long_courses_exam_depends_on_requested_courses(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(
        db_session, {"algebra": 2, "analise": 2, "calculo-probabilidade": 2}
    )
    edition = await _edition(db_session)
    courses = await _courses(db_session, edition)
    alg, ana = courses["algebra"], courses["analise"]
    ext = CourseModality.EXTENSIVO
    await _make_app(db_session, client, modality=ext, first=alg, second=ana)
    await _make_app(db_session, client, modality=ext, first=ana, second=alg)
    both = await _make_app(
        db_session, client, modality=ext, first=alg, second=ana, wants_both=True
    )

    # Álgebra: 2 primeiras opções; Análise: 1 primeira + 1 segunda de quem quer as duas.
    req = await _requirement(client, db_session)
    assert req["extensivo"]["exam_required_now"] is False
    demand = {c["slug"]: c["demand"] for c in req["extensivo"]["courses"]}
    assert demand == {"algebra": 2, "analise": 2, "calculo-probabilidade": 0}

    # Mais um pedido de Análise como 2ª opção de quem quer as duas: passa das vagas.
    await _make_app(
        db_session, client, modality=ext, first=courses["calculo-probabilidade"],
        second=ana, wants_both=True,
    )
    closed = await _set_registration(client, db_session, is_open=False)
    assert closed["extensivo_exam_required"] is True

    # Com prova, quem não tem nota não é convocado na classificação.
    summary = await _run_ranking(client, db_session)
    assert summary["exam_required"]["extensivo"] is True
    assert summary["convocados_extensivo"] == 0
    assert (await _reload(db_session, both)).status == ApplicationStatus.INSCRITO


async def test_long_courses_without_exam_convoke_requested_courses(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    edition = await _edition(db_session)
    courses = await _courses(db_session, edition)
    alg, ana = courses["algebra"], courses["analise"]
    ext = CourseModality.EXTENSIVO
    both = await _make_app(
        db_session, client, modality=ext, first=alg, second=ana, wants_both=True
    )
    single = await _make_app(db_session, client, modality=ext, first=ana, second=alg)
    closed = await _set_registration(client, db_session, is_open=False)
    assert closed["extensivo_exam_required"] is False

    summary = await _run_ranking(client, db_session)
    assert summary["convocados_extensivo"] == 2
    both = await _reload(db_session, both)
    assert (both.assigned_course_id, both.assigned_second_course_id) == (alg.id, ana.id)
    assert (await _reload(db_session, single)).assigned_course_id == ana.id


# --- Ausente na prova (seção 3.3) ---------------------------------------------------


async def test_absent_candidates_become_not_selected_on_publication(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 1})
    present = await _make_app(db_session, client, score=4.0)
    absent = await _make_app(db_session, client)
    returning = await _make_app(db_session, client, returning=True)
    closed = await _set_registration(client, db_session, is_open=False)
    assert closed["minicurso_exam_required"] is True

    await _run_ranking(client, db_session)
    # Antes da publicação, o ausente continua "inscrito" (nada vaza ao candidato).
    assert (await _reload(db_session, absent)).status == ApplicationStatus.INSCRITO

    edition = await _edition(db_session)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/results", json={"published": True}
    )
    assert resp.status_code == 200, resp.text
    assert (await _reload(db_session, absent)).status == ApplicationStatus.NAO_SELECIONADO
    assert (await _reload(db_session, present)).status == ApplicationStatus.CONVOCADO
    assert (await _reload(db_session, returning)).status == ApplicationStatus.INSCRITO
    audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "selection.results_published")
        )
    ).scalar_one()
    assert audit.metadata_json["absent_disqualified"] == 1


async def test_absent_rule_does_not_apply_without_exam(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _set_capacity(db_session, {"minicursos": 5})
    app = await _make_app(db_session, client)
    await _set_registration(client, db_session, is_open=False)
    edition = await _edition(db_session)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/results", json={"published": True}
    )
    assert resp.status_code == 200, resp.text
    assert (await _reload(db_session, app)).status == ApplicationStatus.INSCRITO


# --- Dados pessoais só para ADM (seção 10) ------------------------------------------

_PERSONAL_FIELDS = (
    "birth_date",
    "school_name",
    "school_type",
    "guardian_name",
    "guardian_email",
    "user_email",
    "previous_edition_note",
    "admin_notes",
    "approved_docs_count",
    "total_docs_count",
    "regulation_accepted_at",
    "guardian_consent_at",
    "city",
    "neighborhood",
    "available_saturdays",
    "partner_institution",
    "achievements",
)


async def test_personal_data_in_selection_list_only_for_adm(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "pessoal@exemplo.org")
    created = await client.post(
        "/api/v1/selection/applications",
        json=_payload(school_name="Colégio Reservado"),
    )
    assert created.status_code == 201, created.text

    await _dev_login(client, UserRole.ADM)
    full = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    adm_item = next(i for i in full if i["id"] == created.json()["id"])
    assert adm_item["school_name"] == "Colégio Reservado"
    assert adm_item["user_email"] == "pessoal@exemplo.org"

    await _dev_login(client, UserRole.SUPERVISOR)
    resp = await client.get("/api/v1/admin/selection/applications")
    assert resp.status_code == 200
    sup_item = next(i for i in resp.json()["items"] if i["id"] == created.json()["id"])
    for name in _PERSONAL_FIELDS:
        assert name not in sup_item, name
    assert "Colégio Reservado" not in resp.text
    assert sup_item["user_name"] == "Candidato pessoal@exemplo.org"

    await _dev_login(client, UserRole.MEMBRO)
    assert (await client.get("/api/v1/admin/selection/applications")).status_code == 403
