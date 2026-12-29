"""Quem cursa dois cursos longos tem uma inscrição só e aparece nas duas turmas."""

from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.academic import (
    Assessment,
    AssessmentKind,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.user import UserRole
from tests.turma import Person, School


@pytest.fixture
async def school(client: AsyncClient, db_session: AsyncSession, test_settings: Settings) -> School:
    return await School.open(db_session, test_settings)


async def test_aluno_de_dois_cursos_longos_aparece_nas_duas_turmas(
    client: AsyncClient, school: School
) -> None:
    teacher = await school.staff("Gil Professor")
    both = await school.student("Fábio Luz", "analise", "algebra")
    await school.student("Ana Reis", "algebra")

    async def read(person: Person, path: str) -> dict:
        resp = await client.get(f"/api/v1/academic/{path}", headers=person.headers)
        assert resp.status_code == 200, resp.text
        return resp.json()

    for slug, names in (("analise", ["Fábio Luz"]), ("algebra", ["Ana Reis", "Fábio Luz"])):
        course = f"courses/{school.courses[slug]}"
        roster = await read(teacher, f"{course}/roster")
        assert [student["full_name"] for student in roster["students"]] == names
        assert roster["course"]["enrolled_count"] == len(names)
        gradebook = await read(teacher, f"{course}/gradebook")
        assert [student["full_name"] for student in gradebook["students"]] == names
        await read(both, f"{course}/materials")

    assert {course["name"] for course in await read(both, "courses")} == {"Álgebra", "Análise"}
    for path in ("attendance/me", "grades/me"):
        courses = (await read(both, path))["courses"]
        assert {course["course_name"] for course in courses} == {"Álgebra", "Análise"}


async def test_nos_indicadores_conta_em_cada_turma_e_uma_vez_no_total(
    client: AsyncClient, school: School, db_session: AsyncSession
) -> None:
    coordinator = await school.staff("Profª Coordenação", UserRole.SUPERVISOR)

    async def read(path: str) -> dict:
        resp = await client.get(f"/api/v1/{path}", headers=coordinator.headers)
        assert resp.status_code == 200, resp.text
        return resp.json()

    async def totals() -> list[int]:
        dashboard = await read("analytics/dashboard")
        kpis = dashboard["kpis"]
        return [
            kpis["total_enrolled"],
            kpis["eligible_certificate_count"],
            dashboard["grades"]["sample_size"],
        ]

    before = await totals()  # O banco de testes já tem um aluno de exemplo.
    both = await school.student("Fábio Luz", "analise", "algebra")
    ana = await school.student("Ana Reis", "algebra")
    for slug, students in (("analise", [both]), ("algebra", [both, ana])):
        lesson = ClassSession(
            course_id=school.courses[slug],
            session_date=date(2027, 3, 13),
            topic="Aula 1",
            status=SessionStatus.ENCERRADA,
        )
        test = Assessment(
            course_id=school.courses[slug], title="Teste", kind=AssessmentKind.TESTE, max_score=10
        )
        db_session.add_all([lesson, test])
        await db_session.flush()
        for student in students:
            present = AttendanceRecord(
                session_id=lesson.id, student_user_id=student.id, status=AttendanceStatus.PRESENTE
            )
            grade = Grade(assessment_id=test.id, student_user_id=student.id, score=8)
            db_session.add_all([present, grade])
    await db_session.commit()

    assert await totals() == [count + 2 for count in before]
    dashboard = await read("analytics/dashboard")
    in_dashboard = dashboard["attendance"]["by_course"]
    in_mcp = (await read("mcp/courses"))["courses"]
    for rows, slug in ((in_dashboard, "course_slug"), (in_mcp, "slug")):
        enrolled = {row[slug]: row["enrolled_count"] for row in rows}
        assert (enrolled["analise"], enrolled["algebra"]) == (1, 2)
    [edition] = [item for item in dashboard["editions_comparison"] if item["enrolled_count"]]
    assert edition["retention_pct"] == 100
    # Olhando só a turma que é o segundo curso de um deles.
    algebra = school.courses["algebra"]
    only_algebra = await read(f"analytics/dashboard?course_id={algebra}")
    assert only_algebra["kpis"]["total_applicants"] == 2
    summary = await read(f"mcp/courses/{algebra}/attendance-summary")
    assert summary["enrolled_count"] == 2
