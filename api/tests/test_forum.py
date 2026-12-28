"""Fórum de dúvidas: quem vê, quem responde, avisos e moderação."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.forum import POST_LIMIT
from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.forum import ForumPost
from app.models.selection import ApplicationStatus
from app.models.user import User, UserRole
from tests.turma import Person, School

ALGEBRA = "algebra"
QUESTION = {"title": "Subgrupo normal", "body": "Por que $gHg^{-1} = H$?"}


@pytest.fixture
async def school(client: AsyncClient, db_session: AsyncSession, test_settings: Settings) -> School:
    return await School.open(db_session, test_settings)


class Forum:
    """O fórum de Álgebra pela API, com a pessoa de cada pedido no primeiro argumento."""

    def __init__(self, client: AsyncClient, school: School) -> None:
        self.client = client
        self.questions_url = f"/api/v1/forum/courses/{school.courses[ALGEBRA]}/questions"

    async def list(self, person: Person, expected: int = 200) -> list[dict]:
        resp = await self.client.get(self.questions_url, headers=person.headers)
        assert resp.status_code == expected, resp.text
        return resp.json().get("questions", [])

    async def ask(self, person: Person, expected: int = 201) -> str:
        resp = await self.client.post(self.questions_url, json=QUESTION, headers=person.headers)
        assert resp.status_code == expected, resp.text
        return resp.json().get("question", {}).get("id", "")

    async def read(self, person: Person, question: str, expected: int = 200) -> dict:
        resp = await self.client.get(f"/api/v1/forum/questions/{question}", headers=person.headers)
        assert resp.status_code == expected, resp.text
        return resp.json()

    async def reply(self, person: Person, question: str, expected: int = 201) -> str:
        resp = await self.client.post(
            f"/api/v1/forum/questions/{question}/replies",
            json={"body": "Porque o quociente é um grupo."},
            headers=person.headers,
        )
        assert resp.status_code == expected, resp.text
        return resp.json()["replies"][-1]["id"] if expected == 201 else ""

    async def change(self, person: Person, post: str, action: str, **body: bool) -> int:
        resp = await self.client.put(
            f"/api/v1/forum/posts/{post}/{action}", json=body, headers=person.headers
        )
        return resp.status_code


@pytest.fixture
def forum(client: AsyncClient, school: School) -> Forum:
    return Forum(client, school)


async def test_colega_responde_e_quem_perguntou_marca_a_solucao(
    school: School, forum: Forum
) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    bia = await school.student("Bia Reis", ALGEBRA)
    question = await forum.ask(ana)

    [item] = await forum.list(bia)
    assert (item["title"], item["author_name"]) == ("Subgrupo normal", "Ana Lima")
    assert (item["replies_count"], item["solved"], item["is_mine"]) == (0, False, False)

    reply = await forum.reply(bia, question)
    other = await forum.reply(ana, question)
    assert await forum.change(bia, reply, "solution", is_solution=True) == 403
    assert await forum.change(ana, other, "solution", is_solution=True) == 200
    # Só uma resposta fica marcada: a última escolhida.
    assert await forum.change(ana, reply, "solution", is_solution=True) == 200
    thread = await forum.read(bia, question)
    assert thread["solved"] is True
    assert [post["is_solution"] for post in thread["replies"]] == [True, False]
    assert thread["question"]["body"] == QUESTION["body"]


async def test_forum_fechado_para_a_turma_e_a_equipe(school: School, forum: Forum) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    question = await forum.ask(ana)
    outsiders = [
        await school.student("Caio Dias", "analise"),
        await school.student("Davi Melo", ALGEBRA, status=ApplicationStatus.CONVOCADO),
        await school.student("Eva Pinto", ALGEBRA, status=ApplicationStatus.DESISTENTE),
    ]
    for outsider in outsiders:
        await forum.list(outsider, expected=403)
        await forum.ask(outsider, expected=403)
        await forum.read(outsider, question, expected=403)
        await forum.reply(outsider, question, expected=403)
        assert await forum.change(outsider, question, "report", reported=True) == 403

    # Quem faz dois cursos longos participa dos dois fóruns.
    both = await school.student("Fábio Luz", "analise", ALGEBRA)
    assert len(await forum.list(both)) == 1

    coordinator = await school.staff("Profª Coordenação", UserRole.SUPERVISOR)
    assert len(await forum.list(coordinator)) == 1
    await forum.reply(coordinator, question, expected=403)
    member = await school.staff("Gil Monitor")
    await forum.reply(member, question)
    assert (await forum.read(ana, question))["replies"][0]["from_staff"] is True


async def test_visitante_sem_login_nao_ve_nada(school: School, forum: Forum) -> None:
    question = await forum.ask(await school.student("Ana Lima", ALGEBRA))
    nobody = Person(UUID(int=0), {})
    await forum.list(nobody, expected=401)
    await forum.read(nobody, question, expected=401)


async def test_quem_perguntou_sabe_que_chegou_resposta(school: School, forum: Forum) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    bia = await school.student("Bia Reis", ALGEBRA)
    question = await forum.ask(ana)

    async def news(person: Person) -> bool:
        return (await forum.list(person))[0]["has_news"]

    assert await news(ana) is False
    await forum.reply(bia, question)
    # A novidade é só para quem perguntou, e some quando a pessoa abre a conversa.
    assert (await news(ana), await news(bia)) == (True, False)
    await forum.read(ana, question)
    assert await news(ana) is False
    # A própria resposta não é novidade.
    await forum.reply(ana, question)
    assert await news(ana) is False


async def test_equipe_remove_e_restaura(
    school: School, forum: Forum, db_session: AsyncSession
) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    bia = await school.student("Bia Reis", ALGEBRA)
    member = await school.staff("Gil Monitor")
    question = await forum.ask(ana)
    reply = await forum.reply(bia, question)
    await forum.change(ana, reply, "solution", is_solution=True)

    assert await forum.change(ana, reply, "removal", removed=True) == 403
    assert await forum.change(member, reply, "removal", removed=True) == 204
    thread = await forum.read(ana, question)
    assert (thread["replies"], thread["solved"]) == ([], False)
    # Sem aquela resposta, a pergunta volta a esperar uma.
    assert (await forum.list(ana))[0]["replies_count"] == 0
    assert (await forum.read(member, question))["replies"][0]["removed"] is True

    assert await forum.change(member, question, "removal", removed=True) == 204
    assert await forum.list(ana) == []
    await forum.read(ana, question, expected=404)
    await forum.reply(ana, question, expected=404)
    await forum.reply(member, question, expected=409)
    assert (await forum.list(member))[0]["removed"] is True

    assert await forum.change(ana, question, "removal", removed=False) == 404
    assert await forum.change(member, question, "removal", removed=False) == 204
    assert await forum.change(member, reply, "removal", removed=False) == 204
    assert (await forum.read(ana, question))["solved"] is True

    log = (await db_session.scalars(select(AuditLog).order_by(AuditLog.created_at))).all()
    actions = [entry.action for entry in log if entry.action.startswith("forum.")]
    assert actions == ["forum.post_removed"] * 2 + ["forum.post_restored"] * 2


async def test_aluno_apaga_so_o_que_escreveu(school: School, forum: Forum) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    bia = await school.student("Bia Reis", ALGEBRA)
    question = await forum.ask(ana)
    reply = await forum.reply(bia, question)
    # Com resposta, a pergunta fica: apagá-la levaria junto o que os outros escreveram.
    assert await forum.change(ana, question, "removal", removed=True) == 409
    # Restaurar é só com a equipe.
    assert await forum.change(bia, reply, "removal", removed=False) == 403
    assert await forum.change(bia, reply, "removal", removed=True) == 204
    assert await forum.change(ana, question, "removal", removed=True) == 204
    assert await forum.list(bia) == []


async def test_aviso_a_equipe(school: School, forum: Forum) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    bia = await school.student("Bia Reis", ALGEBRA)
    member = await school.staff("Gil Monitor")
    question = await forum.ask(ana)
    reply = await forum.reply(bia, question)

    assert await forum.change(ana, reply, "report", reported=True) == 204
    # Os alunos não ficam sabendo do aviso.
    assert (await forum.list(bia))[0]["reported"] is False
    assert (await forum.read(bia, question))["replies"][0]["reported"] is False
    assert (await forum.list(member))[0]["reported"] is True
    assert await forum.change(bia, reply, "report", reported=False) == 403

    # Quem escreveu apaga a mensagem, e o aviso continua à espera da equipe.
    assert await forum.change(bia, reply, "removal", removed=True) == 204
    assert (await forum.list(member))[0]["reported"] is True
    assert await forum.change(member, reply, "report", reported=False) == 204
    assert (await forum.list(member))[0]["reported"] is False

    # Remover também resolve o aviso.
    await forum.change(ana, question, "report", reported=True)
    await forum.change(member, question, "removal", removed=True)
    assert (await forum.list(member))[0]["reported"] is False


async def test_freio_de_mensagens(school: School, forum: Forum) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    question = await forum.ask(ana)
    for _ in range(POST_LIMIT - 1):
        await forum.reply(ana, question)
    await forum.reply(ana, question, expected=429)
    await forum.ask(ana, expected=429)


async def test_conta_apagada_deixa_a_mensagem_sem_nome(
    school: School, forum: Forum, db_session: AsyncSession
) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    member = await school.staff("Gil Monitor")
    question = await forum.ask(ana)
    post = await db_session.get(ForumPost, UUID(question))
    post.author_id = None
    await db_session.commit()
    await db_session.delete(await db_session.get(User, ana.id))
    assert (await forum.read(member, question))["question"]["author_name"] == "Conta apagada"
    assert (await forum.list(member))[0]["author_name"] == "Conta apagada"


@pytest.mark.parametrize(
    "payload",
    [{"title": "Oi", "body": "Texto da dúvida"}, {"title": "   Título   ", "body": "  "}],
)
async def test_pergunta_precisa_de_titulo_e_texto(
    client: AsyncClient, school: School, forum: Forum, payload: dict[str, str]
) -> None:
    ana = await school.student("Ana Lima", ALGEBRA)
    resp = await client.post(forum.questions_url, json=payload, headers=ana.headers)
    assert resp.status_code == 422
