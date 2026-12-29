"""Avisos do início do painel: cada perfil recebe só o que pode resolver."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.user import UserRole
from tests.turma import Person, School

EMPTY = {"forum": [], "replies": [], "open_activities": [], "reviews": []}


@pytest.fixture
async def school(client: AsyncClient, db_session: AsyncSession, test_settings: Settings) -> School:
    return await School.open(db_session, test_settings)


async def test_avisos_por_perfil(client: AsyncClient, school: School) -> None:
    algebra = school.courses["algebra"]
    ana = await school.student("Ana Lima", "algebra")
    bia = await school.student("Bia Reis", "algebra")
    outsider = await school.student("Caio Dias", "analise")
    teacher = await school.staff("Gil Professor")
    coordinator = await school.staff("Profª Coordenação", UserRole.SUPERVISOR)

    async def send(person: Person, method: str, path: str, json: object = None) -> dict:
        resp = await client.request(method, f"/api/v1{path}", json=json, headers=person.headers)
        assert resp.is_success, resp.text
        return resp.json() if resp.content else {}

    async def notices(person: Person) -> dict:
        return await send(person, "GET", "/academic/notices")

    everyone = (ana, bia, outsider, teacher, coordinator)
    assert [await notices(person) for person in everyone] == [EMPTY] * 5

    thread = await send(
        ana,
        "POST",
        f"/forum/courses/{algebra}/questions",
        {"title": "Dúvida da lista", "body": "Como começo a questão 2?"},
    )
    question = thread["question"]["id"]
    alert = {
        "course_id": str(algebra),
        "course_name": "Álgebra",
        "unanswered": 1,
        "reported": 0,
    }
    # A turma e a equipe ficam sabendo. Quem perguntou não precisa do aviso.
    for person in (bia, teacher, coordinator):
        assert (await notices(person))["forum"] == [alert]
    for person in (ana, outsider):
        assert await notices(person) == EMPTY
    # Pergunta removida não espera resposta de ninguém.
    for removed, unanswered in ((True, []), (False, [alert])):
        await send(teacher, "PUT", f"/forum/posts/{question}/removal", {"removed": removed})
        assert (await notices(bia))["forum"] == (await notices(teacher))["forum"] == unanswered

    await send(bia, "POST", f"/forum/questions/{question}/replies", {"body": "Por Lagrange."})
    reply = {"question_id": question, "title": "Dúvida da lista"}
    assert await notices(ana) == EMPTY | {"replies": [reply]}
    assert await notices(bia) == EMPTY
    await send(ana, "GET", f"/forum/questions/{question}")
    assert await notices(ana) == EMPTY

    # Aviso de aluno sobre uma mensagem: só para quem modera.
    await send(bia, "PUT", f"/forum/posts/{question}/report", {"reported": True})
    assert (await notices(teacher))["forum"] == [alert | {"unanswered": 0, "reported": 1}]
    assert await notices(coordinator) == EMPTY

    activity = await send(
        teacher,
        "POST",
        f"/academic/courses/{algebra}/activities",
        {"title": "Lista 1", "kind": "lista", "grading": "acertos"},
    )
    activity_id = activity["id"]
    open_question = {"kind": "aberta", "statement": "Demonstre."}
    activity = await send(
        teacher, "POST", f"/academic/activities/{activity_id}/questions", open_question
    )
    assert (await notices(bia))["open_activities"] == []
    await send(teacher, "POST", f"/academic/activities/{activity_id}/publish")
    listed = {"activity_id": activity_id, "title": "Lista 1", "course_name": "Álgebra"}
    assert (await notices(bia))["open_activities"] == [listed | {"due_at": None}]

    mine = f"/academic/student-activities/{activity_id}"
    await send(bia, "POST", f"{mine}/attempts")
    assert len((await notices(bia))["open_activities"]) == 1
    answer = f"{mine}/answers/{activity['questions'][0]['id']}"
    await send(bia, "PUT", answer, {"value": "Por absurdo."})
    await send(bia, "POST", f"{mine}/submit")
    assert await notices(bia) == EMPTY
    assert (await notices(teacher))["reviews"] == [listed | {"waiting": 1}]
    assert (await notices(coordinator))["reviews"] == []


async def test_candidato_nao_recebe_avisos(client: AsyncClient) -> None:
    await client.post("/api/v1/auth/dev-login", json={"role": UserRole.PUBLICO.value})
    assert (await client.get("/api/v1/academic/notices")).json() == EMPTY
