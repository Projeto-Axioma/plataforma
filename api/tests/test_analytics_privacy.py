"""KEY-05: grupos pequenos suprimidos e pseudônimos calculados com segredo do servidor."""

import csv
import hashlib
import hmac
import io
import json
import re
import statistics
import uuid
from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.analytics import member_pseudonym, student_pseudonym
from app.core.config import Settings
from app.core.security import hash_password
from app.models.academic import (
    Assessment,
    AssessmentKind,
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.edition import Edition
from app.models.operations import ExtensionActivityCategory, ExtensionHourLog
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole
from app.schemas.analytics import MIN_GROUP_SIZE
from app.services.selection_helpers import get_current_edition

STUDENT_REF_PATTERN = re.compile(r"^ALUNO-[0-9A-F]{8}$")
MEMBER_REF_PATTERN = re.compile(r"^MEMBRO-[0-9A-F]{8}$")


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _create_user(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    role: UserRole,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password("axioma-test-123"),
        role=role,
        auth_provider=AuthProvider.LOCAL
        if role in (UserRole.PUBLICO, UserRole.ALUNO)
        else AuthProvider.GOOGLE,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user


async def _seed_cohort(
    factory: async_sessionmaker[AsyncSession],
    *,
    slug: str,
    scores: list[float | None],
    edition_code: str | None = None,
    status: ApplicationStatus = ApplicationStatus.MATRICULADO,
    school_types: list[SchoolType] | None = None,
) -> dict:
    """Cria uma turma com um aluno por item de `scores` (None = sem nota)."""
    async with factory() as session:
        if edition_code is None:
            edition = await get_current_edition(session)
        else:
            edition = Edition(code=edition_code, title=f"Edição {edition_code}", status="encerrada")
            session.add(edition)
            await session.flush()

        course = Course(
            edition_id=edition.id,
            slug=slug,
            name=f"Turma {slug}",
            modality=CourseModality.MINICURSO,
            capacity=30,
            is_active=True,
        )
        session.add(course)
        await session.flush()

        assessment = Assessment(
            course_id=course.id,
            title="Prova",
            kind=AssessmentKind.PROVA,
            weight=1.0,
            max_score=10.0,
        )
        session.add(assessment)
        await session.flush()

        student_ids: list[uuid.UUID] = []
        for idx, score in enumerate(scores):
            student = await _create_user(
                session,
                email=f"{slug}.aluno{idx}@estudante.example",
                full_name=f"Aluno Privado {slug} {idx}",
                role=UserRole.ALUNO,
            )
            student_ids.append(student.id)
            school_type = school_types[idx] if school_types else SchoolType.PUBLICA
            session.add(
                Application(
                    edition_id=edition.id,
                    user_id=student.id,
                    modality=CourseModality.MINICURSO,
                    school_name="Escola Estadual Exemplo",
                    school_type=school_type,
                    grade_level=GradeLevel.EM_1,
                    birth_date=date(2010, 5, 10),
                    is_returning_student=False,
                    first_choice_course_id=course.id,
                    assigned_course_id=course.id,
                    status=status,
                )
            )
            if score is not None:
                session.add(
                    Grade(
                        assessment_id=assessment.id,
                        student_user_id=student.id,
                        score=score,
                    )
                )
        await session.commit()
        return {
            "edition_id": str(edition.id),
            "course_id": str(course.id),
            "assessment_id": assessment.id,
            "student_ids": student_ids,
        }


def _dashboard_url(cohort: dict) -> str:
    return (
        f"/api/v1/analytics/dashboard?edition_id={cohort['edition_id']}"
        f"&course_id={cohort['course_id']}"
    )


@pytest.mark.parametrize("n_students", [1, 2, 4])
async def test_grade_statistics_are_suppressed_below_min_group_size(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    n_students: int,
) -> None:
    assert n_students < MIN_GROUP_SIZE
    scores = [3.0 + 1.37 * i for i in range(n_students)]
    cohort = await _seed_cohort(db_session_factory, slug=f"pequena-{n_students}", scores=scores)

    await _login(client, UserRole.SUPERVISOR)
    resp = await client.get(_dashboard_url(cohort))
    assert resp.status_code == 200, resp.text
    payload = resp.json()

    grades = payload["grades"]
    assert grades["sample_size"] == n_students
    assert grades["suppressed"] is True
    assert grades["mean"] is None
    assert grades["median"] is None
    assert grades["stddev"] is None
    assert grades["u_shape_alert"] is False
    assert grades["buckets"] == []
    kpis = payload["kpis"]
    assert kpis["grade_average"] is None
    assert kpis["grade_median"] is None
    assert kpis["grade_stddev"] is None

    # Nenhuma nota individual (nem a média, que seria a própria nota) vaza nos painéis de
    # notas. O comparativo entre edições soma todas as turmas da edição e tem a própria
    # regra, conferida em test_edition_comparison_hides_small_average.
    grade_fields = json.dumps([grades, {k: v for k, v in kpis.items() if "grade" in k}])
    for score in scores:
        assert str(round(score, 2)) not in grade_fields


@pytest.mark.parametrize("n_students", [MIN_GROUP_SIZE, MIN_GROUP_SIZE + 1, 8])
async def test_grade_statistics_are_published_from_min_group_size(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    n_students: int,
) -> None:
    scores = [1.0, 1.5, 9.0, 9.5, 9.0, 1.0, 5.0, 5.5][:n_students]
    cohort = await _seed_cohort(db_session_factory, slug=f"grande-{n_students}", scores=scores)

    await _login(client, UserRole.SUPERVISOR)
    resp = await client.get(_dashboard_url(cohort))
    assert resp.status_code == 200, resp.text
    payload = resp.json()

    grades = payload["grades"]
    assert grades["sample_size"] == n_students
    assert grades["suppressed"] is False
    assert grades["mean"] == round(statistics.fmean(scores), 2)
    assert grades["median"] == round(statistics.median(scores), 2)
    assert grades["stddev"] == round(statistics.pstdev(scores), 2)
    assert len(grades["buckets"]) == 5
    assert sum(b["count"] for b in grades["buckets"]) == n_students
    assert payload["kpis"]["grade_average"] == grades["mean"]


async def test_u_shape_alert_only_with_enough_students(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    polarized = [1.0, 1.5, 9.0, 9.5, 9.0, 1.0]
    big = await _seed_cohort(db_session_factory, slug="polar-grande", scores=polarized)
    small = await _seed_cohort(db_session_factory, slug="polar-pequena", scores=polarized[:4])

    await _login(client, UserRole.SUPERVISOR)
    big_grades = (await client.get(_dashboard_url(big))).json()["grades"]
    small_grades = (await client.get(_dashboard_url(small))).json()["grades"]

    assert big_grades["u_shape_alert"] is True
    assert {b["label"]: b["count"] for b in big_grades["buckets"]} == {
        "0–2": 3,
        "2–4": 0,
        "4–6": 0,
        "6–8": 0,
        "8–10": 3,
    }
    # Com 4 alunos o alerta e as faixas dizem em que extremo cada um caiu.
    assert small_grades["u_shape_alert"] is False
    assert small_grades["buckets"] == []


async def test_lancamento_de_nota_nao_muda_a_resposta_de_turma_pequena(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Cenário do achado: comparar a resposta antes e depois de um lançamento."""
    cohort = await _seed_cohort(db_session_factory, slug="um-aluno", scores=[None])

    await _login(client, UserRole.SUPERVISOR)
    before = (await client.get(_dashboard_url(cohort))).json()

    async with db_session_factory() as session:
        session.add(
            Grade(
                assessment_id=cohort["assessment_id"],
                student_user_id=cohort["student_ids"][0],
                score=7.35,
            )
        )
        await session.commit()

    after_resp = await client.get(_dashboard_url(cohort))
    after = after_resp.json()

    assert before["grades"]["sample_size"] == 0
    assert after["grades"]["sample_size"] == 1
    # Antes e depois do lançamento, nenhuma estatística muda: continuam todas ocultas.
    for key in ("mean", "median", "stddev", "u_shape_alert"):
        assert after["grades"][key] == before["grades"][key]
    assert after["grades"]["suppressed"] is True
    assert after["grades"]["buckets"] == []
    assert after["kpis"]["grade_average"] is None
    assert "7.35" not in after_resp.text


async def test_demographics_are_suppressed_below_min_group_size(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    small = await _seed_cohort(
        db_session_factory,
        slug="demografia-pequena",
        scores=[None] * 4,
        school_types=[SchoolType.PRIVADA] + [SchoolType.PUBLICA] * 3,
    )
    big = await _seed_cohort(
        db_session_factory,
        slug="demografia-grande",
        scores=[None] * 5,
        school_types=[SchoolType.PRIVADA] + [SchoolType.PUBLICA] * 4,
    )

    await _login(client, UserRole.SUPERVISOR)
    small_funnel = (await client.get(_dashboard_url(small))).json()["funnel"]
    big_funnel = (await client.get(_dashboard_url(big))).json()["funnel"]

    assert small_funnel["demographics_suppressed"] is True
    assert small_funnel["school_type"] == []
    assert small_funnel["grade_level"] == []
    assert small_funnel["entry_type"] == []
    # As etapas do funil são só contagens e continuam.
    stages = {s["key"]: s["count"] for s in small_funnel["stages"]}
    assert stages["inscritos"] == 4
    assert stages["matriculados"] == 4

    assert big_funnel["demographics_suppressed"] is False
    school = {s["key"]: s["count"] for s in big_funnel["school_type"]}
    assert school == {"publica": 4, "privada": 1}
    assert {s["key"]: s["count"] for s in big_funnel["entry_type"]} == {
        "ingressante": 5,
        "reingressante": 0,
    }


async def test_edition_comparison_hides_small_average(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _seed_cohort(
        db_session_factory, slug="ed-pequena", scores=[6.0, 7.0], edition_code="2031.1"
    )
    await _seed_cohort(
        db_session_factory,
        slug="ed-grande",
        scores=[6.0, 7.0, 8.0, 5.0, 9.0],
        edition_code="2031.2",
    )

    await _login(client, UserRole.SUPERVISOR)
    payload = (await client.get("/api/v1/analytics/dashboard")).json()
    by_code = {item["code"]: item for item in payload["editions_comparison"]}

    assert by_code["2031.1"]["enrolled_count"] == 2
    assert by_code["2031.1"]["avg_grade"] is None
    assert by_code["2031.2"]["enrolled_count"] == 5
    assert by_code["2031.2"]["avg_grade"] == 7.0


async def test_report_csv_does_not_publish_small_group_statistics(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    cohort = await _seed_cohort(db_session_factory, slug="csv-pequena", scores=[4.25, 8.75])

    await _login(client, UserRole.SUPERVISOR)
    resp = await client.get(
        f"/api/v1/analytics/report.csv?edition_id={cohort['edition_id']}"
        f"&course_id={cohort['course_id']}"
    )
    assert resp.status_code == 200
    text = resp.content.decode("utf-8")
    assert "Média de notas" in text
    for forbidden in ("4.25", "8.75", "6.5"):
        assert forbidden not in text
    assert f"oculto: menos de {MIN_GROUP_SIZE} alunos com nota" in text


async def test_report_csv_quotes_every_field_and_sanitizes_the_download_name(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    cohort = await _seed_cohort(
        db_session_factory,
        slug="csv-aspas",
        scores=[4.0, 6.0],
        edition_code='e"1;x/y\r\nSet: a=b',
    )

    await _login(client, UserRole.SUPERVISOR)
    resp = await client.get(
        f"/api/v1/analytics/report.csv?edition_id={cohort['edition_id']}"
        f"&course_id={cohort['course_id']}"
    )
    assert resp.status_code == 200, resp.text
    assert resp.headers["cache-control"] == "private, no-store"
    disposition = resp.headers["content-disposition"]
    assert disposition == 'attachment; filename="relatorio-axioma-e-1-x-y-Set-a-b.csv"'
    assert "set-cookie" not in resp.headers

    raw = resp.content.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(raw)))
    assert len(rows) > 1
    # Reescrito com todas as células entre aspas, o texto tem de sair idêntico ao recebido: o
    # `;` do detalhe e do nome não parte a coluna no Excel em português.
    rewritten = io.StringIO()
    csv.writer(rewritten, quoting=csv.QUOTE_ALL).writerows(rows)
    assert rewritten.getvalue() == raw


async def test_mcp_grades_summary_hides_small_assessment_average(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    small = await _seed_cohort(db_session_factory, slug="mcp-pequena", scores=[2.0, 9.0, 5.0])
    big = await _seed_cohort(
        db_session_factory, slug="mcp-grande", scores=[2.0, 9.0, 5.0, 6.0, 8.0]
    )

    await _login(client, UserRole.MEMBRO)
    small_json = (
        await client.get(f"/api/v1/mcp/courses/{small['course_id']}/grades-summary")
    ).json()
    big_json = (await client.get(f"/api/v1/mcp/courses/{big['course_id']}/grades-summary")).json()

    assert small_json["grades"]["suppressed"] is True
    assert small_json["grades"]["mean"] is None
    assert small_json["assessments"][0]["graded_count"] == 3
    assert small_json["assessments"][0]["average_score"] is None

    assert big_json["grades"]["suppressed"] is False
    assert big_json["grades"]["mean"] == 6.0
    assert big_json["assessments"][0]["graded_count"] == 5
    assert big_json["assessments"][0]["average_score"] == 6.0


async def test_mcp_certificate_eligibility_hides_small_group_averages(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    # Quatro alunos com nota (e um sem): a média de cada um seria a nota de uma pessoa.
    small = await _seed_cohort(
        db_session_factory, slug="elegivel-pequena", scores=[2.0, 9.0, 5.0, 6.0, None]
    )
    big = await _seed_cohort(
        db_session_factory, slug="elegivel-grande", scores=[2.0, 9.0, 5.0, 6.0, 8.0]
    )

    await _login(client, UserRole.MEMBRO)

    async def averages(cohort: dict) -> list[float | None]:
        resp = await client.get(
            f"/api/v1/mcp/certificate-eligibility?course_id={cohort['course_id']}"
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        refs = body["eligible_refs"] + body["pending_refs"]
        assert len(refs) == 5
        return [ref["weighted_average"] for ref in refs]

    assert await averages(small) == [None] * 5
    assert sorted(await averages(big)) == [2.0, 5.0, 6.0, 8.0, 9.0]


def _expected_student_ref(secret: str, course_id: str, user_id: uuid.UUID) -> str:
    key = hmac.new(secret.encode(), b"axioma:pseudonimo:v1", hashlib.sha256).digest()
    digest = hmac.new(key, f"aluno:{course_id}:{user_id}".encode(), hashlib.sha256).hexdigest()
    return f"ALUNO-{digest[:8].upper()}"


async def _seed_dropout_course(
    factory: async_sessionmaker[AsyncSession], slug: str
) -> tuple[dict, uuid.UUID]:
    """Turma com uma aluna ausente em todos os encontros (alerta de evasão)."""
    cohort = await _seed_cohort(factory, slug=slug, scores=[None])
    async with factory() as session:
        sessions = [
            ClassSession(
                course_id=uuid.UUID(cohort["course_id"]),
                session_date=date(2030, 3, 2 + 7 * idx),
                topic=f"Encontro {idx + 1}",
                status=SessionStatus.ENCERRADA,
            )
            for idx in range(2)
        ]
        session.add_all(sessions)
        await session.flush()
        for cs in sessions:
            session.add(
                AttendanceRecord(
                    session_id=cs.id,
                    student_user_id=cohort["student_ids"][0],
                    status=AttendanceStatus.FALTA,
                    method=AttendanceMethod.MANUAL,
                )
            )
        await session.commit()
    return cohort, cohort["student_ids"][0]


async def test_student_pseudonym_uses_server_secret_not_a_public_hash(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    cohort, student_id = await _seed_dropout_course(db_session_factory, "pseudonimo-aluno")
    course_id = cohort["course_id"]

    await _login(client, UserRole.MEMBRO)
    resp = await client.get(f"/api/v1/mcp/courses/{course_id}/attendance-summary")
    assert resp.status_code == 200, resp.text
    ref = resp.json()["alerts"][0]["student_ref"]

    assert STUDENT_REF_PATTERN.match(ref)
    # O pseudônimo antigo era o SHA-256 de "turma:usuário": qualquer pessoa com a lista de
    # identificadores o recalculava. Agora ele não pode ser reproduzido sem o segredo.
    unkeyed_digest = hashlib.sha256(f"{course_id}:{student_id}".encode()).hexdigest()
    assert ref != f"ALUNO-{unkeyed_digest[:8].upper()}"
    assert ref == _expected_student_ref(test_settings.jwt_secret_key, course_id, student_id)

    # As demais rotas devolvem o mesmo pseudônimo para o mesmo aluno e a mesma turma.
    alerts = (await client.get(f"/api/v1/mcp/dropout-alerts?course_id={course_id}")).json()
    assert [a["student_ref"] for a in alerts["alerts"]] == [ref]
    eligibility = (
        await client.get(f"/api/v1/mcp/certificate-eligibility?course_id={course_id}")
    ).json()
    refs = [r["student_ref"] for r in eligibility["eligible_refs"] + eligibility["pending_refs"]]
    assert refs == [ref]


def test_pseudonyms_depend_on_the_secret_and_the_scope(test_settings: Settings) -> None:
    course_a, course_b, user = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    other = test_settings.model_copy(
        update={"jwt_secret_key": "outro-segredo-do-servidor-com-32-caracteres-ou-mais"}
    )

    ref = student_pseudonym(test_settings, course_a, user)
    assert STUDENT_REF_PATTERN.match(ref)
    assert student_pseudonym(test_settings, course_a, user) == ref
    assert student_pseudonym(other, course_a, user) != ref
    assert student_pseudonym(test_settings, course_b, user) != ref

    name, member_id = member_pseudonym(test_settings, user)
    assert MEMBER_REF_PATTERN.match(name)
    assert member_id != user
    assert member_pseudonym(test_settings, user) == (name, member_id)
    assert member_pseudonym(other, user) != (name, member_id)


async def test_dashboard_replaces_team_identity_on_the_mcp_channel_only(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        edition = await get_current_edition(session)
        edition_id = edition.id
        members = [
            await _create_user(
                session,
                email="monitora.real@impatech.edu.br",
                full_name="Monitora Nome Real",
                role=UserRole.MEMBRO,
            ),
            await _create_user(
                session,
                email="monitor.real@impatech.edu.br",
                full_name="Monitor Outro Nome",
                role=UserRole.MEMBRO,
            ),
        ]
        for idx, member in enumerate(members):
            session.add(
                ExtensionHourLog(
                    edition_id=edition_id,
                    member_id=member.id,
                    category=ExtensionActivityCategory.AULA,
                    hours=2.0 + idx,
                    activity_date=date(2030, 4, 6),
                    recorded_by_id=member.id,
                )
            )
        await session.commit()
        member_ids = {str(m.id) for m in members}
        member_names = {m.full_name for m in members}

    # Pelo site (sessão) a equipe continua com nome e identificador reais.
    await _login(client, UserRole.SUPERVISOR)
    web = await client.get(f"/api/v1/analytics/dashboard?edition_id={edition_id}")
    assert web.status_code == 200, web.text
    web_members = web.json()["extension_hours"]["by_member"]
    assert {m["member_name"] for m in web_members} == member_names
    assert {m["member_user_id"] for m in web_members} == member_ids

    # Por chave de API (canal mcp) os dois campos viram pseudônimo.
    key_resp = await client.post(
        "/api/v1/api-keys", json={"name": "Supervisão leitura", "scope": "read_only"}
    )
    assert key_resp.status_code == 201, key_resp.text
    headers = {"Authorization": f"Bearer {key_resp.json()['plain_key']}"}
    client.cookies.clear()

    mcp = await client.get(f"/api/v1/analytics/dashboard?edition_id={edition_id}", headers=headers)
    assert mcp.status_code == 200, mcp.text
    mcp_members = mcp.json()["extension_hours"]["by_member"]
    assert len(mcp_members) == 2
    for item in mcp_members:
        assert MEMBER_REF_PATTERN.match(item["member_name"])
        assert item["member_user_id"] not in member_ids
        uuid.UUID(item["member_user_id"])
    for real_name in member_names:
        assert real_name not in mcp.text
    for real_id in member_ids:
        assert real_id not in mcp.text
    assert "monitora.real" not in mcp.text

    # Os dados continuam utilizáveis: horas por integrante iguais às do site, pseudônimo
    # estável entre chamadas.
    web_hours = sorted(m["total_hours"] for m in web_members)
    assert sorted(m["total_hours"] for m in mcp_members) == web_hours
    again = await client.get(
        f"/api/v1/analytics/dashboard?edition_id={edition_id}", headers=headers
    )
    assert [m["member_name"] for m in again.json()["extension_hours"]["by_member"]] == [
        m["member_name"] for m in mcp_members
    ]
