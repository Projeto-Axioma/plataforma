"""Atividades online: o que o professor define, a correção e a ida para a planilha de notas."""

from datetime import UTC, datetime, timedelta
from fractions import Fraction
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import academic, activities, student_activities
from app.core.config import Settings
from app.core.security import ensure_utc
from app.models.audit import AuditLog
from app.models.user import UserRole
from app.services import activities as activities_service
from app.services.activities import parse_number
from tests.session_cookie import login_minutes
from tests.turma import Person, School

ALGEBRA = "algebra"
API = "/api/v1/academic"
START = datetime(2027, 3, 13, 12, 0, tzinfo=UTC)
TOMORROW = START + timedelta(days=1)

CHOICE = {
    "kind": "multipla_escolha",
    "statement": "Qual é a ordem de $S_3$?",
    "options": ["3", "6", "9"],
    "correct_answer": "B",
    "explanation": "São $3! = 6$ permutações.",
}
NUMBER = {"kind": "numerica", "statement": "Quanto é $7/3$?", "correct_answer": "7/3"}
OPEN = {"kind": "aberta", "statement": "Mostre que $S_3$ não é abeliano.", "points": 2}


class Clock:
    now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    for module in (academic, activities, student_activities, activities_service):
        monkeypatch.setattr(module, "utc_now", fake)
    return fake


@pytest.fixture
async def school(
    client: AsyncClient, db_session: AsyncSession, test_settings: Settings, clock: Clock
) -> School:
    return await School.open(db_session, test_settings)


@pytest.fixture
async def teacher(school: School) -> Person:
    return await school.staff("Gil Professor")


class Api:
    """Chamadas da turma de Álgebra, com a pessoa de cada pedido no primeiro argumento."""

    def __init__(self, client: AsyncClient, school: School) -> None:
        self.client = client
        self.course = f"{API}/courses/{school.courses[ALGEBRA]}"

    async def call(
        self, person: Person, method: str, url: str, json: object = None, expected: int = 200
    ) -> dict:
        resp = await self.client.request(method, url, json=json, headers=person.headers)
        assert resp.status_code == expected, resp.text
        return resp.json() if resp.content else {}

    async def create(
        self, teacher: Person, *questions: dict, publish: bool = True, **settings: object
    ) -> dict:
        """Lista que vale nota pelos acertos, com as questões dadas."""
        body = {"title": "Lista 1", "kind": "lista", "grading": "acertos", **settings}
        activity = await self.call(teacher, "POST", f"{self.course}/activities", body, 201)
        url = f"{API}/activities/{activity['id']}"
        for question in questions:
            activity = await self.call(teacher, "POST", f"{url}/questions", question, 201)
        if publish:
            activity = await self.call(teacher, "POST", f"{url}/publish")
        return activity

    async def update(
        self, teacher: Person, activity: dict, expected: int = 200, **changes: object
    ) -> dict:
        fields = (
            "title kind instructions grading weight max_score column_id missing_counts_zero "
            "opens_at due_at time_limit_minutes max_attempts feedback"
        ).split()
        body = {name: activity[name] for name in fields} | changes
        url = f"{API}/activities/{activity['id']}"
        return await self.call(teacher, "PUT", url, body, expected)

    async def start(self, student: Person, activity: dict, expected: int = 200) -> dict:
        url = f"{API}/student-activities/{activity['id']}/attempts"
        return await self.call(student, "POST", url, expected=expected)

    async def save(
        self, student: Person, activity: dict, index: int, value: str, expected: int = 204
    ) -> dict:
        question = activity["questions"][index]["id"]
        url = f"{API}/student-activities/{activity['id']}/answers/{question}"
        return await self.call(student, "PUT", url, {"value": value}, expected)

    async def submit(self, student: Person, activity: dict) -> dict:
        return await self.call(student, "POST", f"{API}/student-activities/{activity['id']}/submit")

    async def state(self, student: Person, activity: dict) -> dict:
        return await self.call(student, "GET", f"{API}/student-activities/{activity['id']}")

    async def answer_all(self, student: Person, activity: dict, *values: str) -> dict:
        """Começa, responde na ordem (vazio deixa em branco) e entrega."""
        await self.start(student, activity)
        for index, value in enumerate(values):
            if value:
                await self.save(student, activity, index, value)
        return await self.submit(student, activity)

    async def gradebook(self, teacher: Person) -> dict:
        return await self.call(teacher, "GET", f"{self.course}/gradebook")

    async def score(self, teacher: Person, activity: dict, student: Person) -> float | None:
        """Nota do aluno na coluna da atividade, como a planilha de notas mostra."""
        book = await self.gradebook(teacher)
        column = next(a["id"] for a in book["assessments"] if a["activity_id"] == activity["id"])
        row = next(s for s in book["students"] if s["student_user_id"] == str(student.id))
        return row["grades"][column]["score"] if column in row["grades"] else None

    async def report(self, student: Person) -> dict:
        """Boletim do aluno em Álgebra."""
        courses = (await self.call(student, "GET", f"{API}/grades/me"))["courses"]
        return next(course for course in courses if course["course_name"] == "Álgebra")

    async def results(self, teacher: Person, activity: dict) -> dict:
        return await self.call(teacher, "GET", f"{API}/activities/{activity['id']}/results")


@pytest.fixture
def api(client: AsyncClient, school: School) -> Api:
    return Api(client, school)


@pytest.fixture
async def ana(school: School) -> Person:
    return await school.student("Ana Lima", ALGEBRA)


@pytest.fixture
async def bia(school: School) -> Person:
    return await school.student("Bia Reis", ALGEBRA)


# --- Como a atividade vira nota ---------------------------------------------------------


async def test_pelos_acertos_a_nota_entra_sozinha_na_planilha(
    api: Api, teacher: Person, ana: Person, bia: Person
) -> None:
    draft = await api.create(teacher, CHOICE, NUMBER, publish=False, weight=3, max_score=8)
    # Rascunho não aparece para ninguém além da equipe, nem na planilha.
    assert (await api.gradebook(teacher))["assessments"] == []
    await api.call(ana, "GET", f"{API}/student-activities/{draft['id']}", expected=404)

    activity = await api.call(teacher, "POST", f"{API}/activities/{draft['id']}/publish")
    [column] = (await api.gradebook(teacher))["assessments"]
    assert column["activity_id"] == activity["id"]
    assert (column["title"], column["kind"]) == ("Lista 1", "lista")
    assert (column["weight"], column["max_score"], column["question_count"]) == (3, 8, 0)

    state = await api.answer_all(ana, activity, "B", "2,5")
    assert state["attempt"]["points"] == 1
    assert [q["feedback"]["correct"] for q in state["questions"]] == [True, False]
    await api.answer_all(bia, activity, "B", "7/3")
    assert await api.score(teacher, activity, ana) == 4
    assert await api.score(teacher, activity, bia) == 8

    # Convive com avaliação lançada à mão, cada uma com o seu peso.
    prova = {"title": "Prova", "kind": "prova", "weight": 1}
    manual = await api.call(teacher, "POST", f"{api.course}/assessments", prova, 201)
    grades = {"grades": [{"student_user_id": str(ana.id), "score": 9}]}
    await api.call(teacher, "PUT", f"{API}/assessments/{manual['id']}/grades", grades)
    assert (await api.report(ana))["weighted_average"] == 6  # (3 × 5 + 1 × 9) / 4


async def test_pelo_que_foi_respondido_conta_certo_ou_errado(
    api: Api, teacher: Person, ana: Person
) -> None:
    activity = await api.create(teacher, CHOICE, NUMBER, OPEN, grading="respondidas")
    state = await api.answer_all(ana, activity, "A", "", "Rascunho da prova")
    # Uma questão de 1 ponto errada e a aberta de 2: 3 dos 4 pontos, sem esperar correção.
    assert state["attempt"] | {"submitted_at": None} == {
        "number": 1,
        "status": "corrigida",
        "submitted_at": None,
        "remaining_seconds": None,
        "points": 3,
    }
    assert state["questions"][0]["feedback"]["correct"] is False
    assert await api.score(teacher, activity, ana) == 7.5


async def test_sem_nota_fica_fora_da_planilha(api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE, grading="sem_nota")
    state = await api.answer_all(ana, activity, "B")
    assert (state["activity"]["best_points"], state["activity"]["weight"]) == (1, None)
    assert (await api.gradebook(teacher))["assessments"] == []
    assert (await api.report(ana))["assessments"] == []

    # O professor mudou de ideia: a coluna nasce já com a nota de quem entregou.
    graded = await api.update(teacher, activity, grading="acertos")
    assert await api.score(teacher, graded, ana) == 10
    await api.update(teacher, graded, grading="sem_nota", expected=409)


async def test_coluna_que_ja_existia(api: Api, teacher: Person, ana: Person) -> None:
    async def column(title: str) -> str:
        body = {"title": title, "kind": "lista", "weight": 2}
        return (await api.call(teacher, "POST", f"{api.course}/assessments", body, 201))["id"]

    empty, used = await column("Lista 1"), await column("Lista 2")
    grades = {"grades": [{"student_user_id": str(ana.id), "score": 7}]}
    await api.call(teacher, "PUT", f"{API}/assessments/{used}/grades", grades)

    activity = await api.create(teacher, CHOICE, publish=False)
    # Sem escolher a coluna, a publicação criaria outra com o mesmo título.
    await api.call(teacher, "POST", f"{API}/activities/{activity['id']}/publish", expected=409)
    await api.update(teacher, activity, column_id=used, expected=409)
    activity = await api.update(teacher, activity, column_id=empty)
    assert activity["column_id"] == empty
    await api.call(teacher, "POST", f"{API}/activities/{activity['id']}/publish")
    assert len((await api.gradebook(teacher))["assessments"]) == 2

    # Apagada a atividade, a coluna do professor continua lá, solta.
    await api.call(teacher, "DELETE", f"{API}/activities/{activity['id']}", expected=204)
    columns = (await api.gradebook(teacher))["assessments"]
    assert [(c["id"], c["activity_id"]) for c in columns] == [(empty, None), (used, None)]


async def test_treino_que_passa_a_valer_nota(api: Api, teacher: Person, ana: Person) -> None:
    """As entregas já feitas viram nota, na coluna que o professor tinha criado."""
    activity = await api.create(teacher, CHOICE, grading="sem_nota")
    await api.answer_all(ana, activity, "B")
    body = {"title": "Lista 1", "kind": "lista"}
    column = await api.call(teacher, "POST", f"{api.course}/assessments", body, 201)
    await api.update(teacher, activity, grading="acertos", column_id=column["id"])
    book = await api.gradebook(teacher)
    assert [(c["id"], c["activity_id"]) for c in book["assessments"]] == [
        (column["id"], activity["id"])
    ]
    assert await api.score(teacher, activity, ana) == 10


async def test_coluna_criada_pela_atividade_sai_com_ela(
    api: Api, teacher: Person, ana: Person
) -> None:
    activity = await api.create(teacher, CHOICE)
    assert len((await api.gradebook(teacher))["assessments"]) == 1
    await api.call(teacher, "DELETE", f"{API}/activities/{activity['id']}", expected=204)
    assert (await api.gradebook(teacher))["assessments"] == []

    answered = await api.create(teacher, CHOICE)
    await api.answer_all(ana, answered, "B")
    await api.call(teacher, "DELETE", f"{API}/activities/{answered['id']}", expected=409)


async def test_nota_ajustada_a_mao_nao_muda_sozinha(
    api: Api, teacher: Person, ana: Person, bia: Person
) -> None:
    activity = await api.create(teacher, CHOICE)
    for student in (ana, bia):
        await api.answer_all(student, activity, "A")
    column = (await api.gradebook(teacher))["assessments"][0]["id"]
    # A tela manda a turma inteira ao salvar: só quem mudou de nota conta como ajustado.
    grades = [
        {"student_user_id": str(ana.id), "score": 6.5},
        {"student_user_id": str(bia.id), "score": 0},
    ]
    await api.call(teacher, "PUT", f"{API}/assessments/{column}/grades", {"grades": grades})
    adjusted = {
        s["full_name"]: s["adjusted"] for s in (await api.results(teacher, activity))["students"]
    }
    assert adjusted == {"Ana Lima": True, "Bia Reis": False}

    # O gabarito estava errado: a nota de Bia muda e a de Ana, não.
    question = activity["questions"][0]["id"]
    await api.call(
        teacher, "PUT", f"{API}/activity-questions/{question}", CHOICE | {"correct_answer": "A"}
    )
    assert await api.score(teacher, activity, ana) == 6.5
    assert await api.score(teacher, activity, bia) == 10

    restore = f"{API}/activities/{activity['id']}/students/{ana.id}/restore-grade"
    await api.call(teacher, "POST", restore, expected=204)
    assert await api.score(teacher, activity, ana) == 10


async def test_nota_de_quem_respondeu_no_papel(
    api: Api, teacher: Person, ana: Person, bia: Person, clock: Clock
) -> None:
    activity = await api.create(
        teacher, CHOICE, due_at=TOMORROW.isoformat(), missing_counts_zero=True
    )
    column = (await api.gradebook(teacher))["assessments"][0]["id"]
    grades = {"grades": [{"student_user_id": str(bia.id), "score": 7}]}
    await api.call(teacher, "PUT", f"{API}/assessments/{column}/grades", grades)
    # Nem a entrega de um colega nem o zero do fim do prazo mexem nela.
    await api.answer_all(ana, activity, "B")
    assert await api.score(teacher, activity, bia) == 7
    clock.now = TOMORROW
    assert await api.score(teacher, activity, bia) == 7


async def test_nota_importada_da_planilha_conta_como_ajuste(
    api: Api, teacher: Person, ana: Person
) -> None:
    activity = await api.create(teacher, CHOICE)
    await api.answer_all(ana, activity, "B")
    column = (await api.gradebook(teacher))["assessments"][0]["id"]
    change = {"student_user_id": str(ana.id), "assessment_id": column, "new_score": 8}
    await api.call(teacher, "POST", f"{api.course}/sheets/pull-apply", {"changes": [change]})
    await api.update(teacher, activity, max_score=5)
    assert await api.score(teacher, activity, ana) == 8
    assert (await api.results(teacher, activity))["students"][0]["adjusted"] is True


async def test_coluna_da_atividade_so_muda_pela_atividade(
    api: Api, teacher: Person, ana: Person
) -> None:
    activity = await api.create(teacher, CHOICE)
    await api.answer_all(ana, activity, "B")
    column = (await api.gradebook(teacher))["assessments"][0]["id"]
    url = f"{API}/assessments/{column}"
    await api.call(teacher, "PATCH", url, {"max_score": 5}, 409)
    await api.call(teacher, "PATCH", url, {"answer_key_released": True})
    changes = {"title": "Lista 1 (grupos)", "weight": 4, "max_score": 5}
    await api.update(teacher, activity, due_at="2027-03-21T02:30:00Z", **changes)
    [column] = (await api.gradebook(teacher))["assessments"]
    assert {name: column[name] for name in changes} == changes
    # 02h30 em UTC ainda é a noite do dia 20 em Brasília.
    assert column["due_date"] == "2027-03-20"
    assert await api.score(teacher, activity, ana) == 5

    # Publicada, a atividade não troca de coluna: as notas ficariam para trás na antiga.
    body = {"title": "Lista 2", "kind": "lista"}
    other = await api.call(teacher, "POST", f"{api.course}/assessments", body, 201)
    await api.update(teacher, activity, column_id=other["id"], expected=409)


# --- Questão aberta ---------------------------------------------------------------------


async def test_questao_aberta_espera_a_correcao(
    api: Api, teacher: Person, ana: Person, bia: Person
) -> None:
    activity = await api.create(teacher, CHOICE, OPEN)
    state = await api.answer_all(ana, activity, "B", "Tome $(12)$ e $(123)$.")
    assert (state["attempt"]["status"], state["attempt"]["points"]) == ("enviada", None)
    assert state["questions"][1]["feedback"]["points"] is None
    # Em branco não há o que corrigir: vale zero.
    blank = await api.answer_all(bia, activity, "B", "")
    assert (blank["attempt"]["status"], blank["attempt"]["points"]) == ("corrigida", 1)
    assert await api.score(teacher, activity, ana) is None
    [listed] = (await api.call(teacher, "GET", f"{api.course}/activities"))["activities"]
    assert (listed["students_delivered"], listed["waiting_review"]) == (2, 1)

    attempt = (await api.results(teacher, activity))["students"][0]["attempts"][0]["id"]
    url = f"{API}/activity-attempts/{attempt}"
    question = activity["questions"][1]["id"]

    async def review(points: float | None, expected: int = 200) -> dict:
        item = {"question_id": question, "points": points, "comment": "Faltou a conta."}
        return await api.call(teacher, "PUT", f"{url}/review", {"answers": [item]}, expected)

    await review(2.5, expected=400)
    reviewed = await review(1.25)
    assert (reviewed["student_name"], reviewed["attempt"]["points"]) == ("Ana Lima", 2.25)
    assert await api.score(teacher, activity, ana) == 7.5
    feedback = (await api.state(ana, activity))["questions"][1]["feedback"]
    assert (feedback["points"], feedback["comment"]) == (1.25, "Faltou a conta.")
    # A questão passou a valer menos do que os pontos já dados: conta o novo máximo.
    cheaper = OPEN | {"points": 1}
    await api.call(teacher, "PUT", f"{API}/activity-questions/{question}", cheaper)
    assert await api.score(teacher, activity, ana) == 10
    # Voltar atrás tira a nota até a correção terminar.
    await review(None)
    assert await api.score(teacher, activity, ana) is None


async def test_so_se_corrige_o_que_foi_entregue_e_respondido(
    api: Api, teacher: Person, ana: Person, bia: Person
) -> None:
    activity = await api.create(teacher, OPEN)
    await api.start(ana, activity)
    await api.answer_all(bia, activity, "")
    students = (await api.results(teacher, activity))["students"]
    in_progress, blank = (student["attempts"][0]["id"] for student in students)
    await api.call(teacher, "GET", f"{API}/activity-attempts/{in_progress}", expected=404)
    item = {"question_id": activity["questions"][0]["id"], "points": 1}
    url = f"{API}/activity-attempts/{blank}/review"
    await api.call(teacher, "PUT", url, {"answers": [item]}, 404)


# --- Prazo, tempo de prova e tentativas -------------------------------------------------


async def test_prazo_entrega_o_que_estava_salvo_e_da_zero_a_quem_faltou(
    api: Api, teacher: Person, ana: Person, bia: Person, clock: Clock
) -> None:
    activity = await api.create(
        teacher, CHOICE, due_at=TOMORROW.isoformat(), missing_counts_zero=True
    )
    await api.start(ana, activity)
    await api.save(ana, activity, 0, "B")
    assert await api.score(teacher, activity, bia) is None

    clock.now = TOMORROW + timedelta(hours=3)
    # Ninguém abriu a atividade: ler a planilha de notas basta para fechar o prazo.
    assert await api.score(teacher, activity, ana) == 10
    assert await api.score(teacher, activity, bia) == 0
    state = await api.state(ana, activity)
    assert ensure_utc(datetime.fromisoformat(state["attempt"]["submitted_at"])) == TOMORROW
    assert (state["activity"]["phase"], state["can_start"]) == ("encerrada", False)
    await api.start(bia, activity, expected=409)

    # Prazo adiado: o zero sai, e quem faltou ainda pode responder.
    later = (TOMORROW + timedelta(days=2)).isoformat()
    activity = await api.update(teacher, activity, due_at=later)
    assert await api.score(teacher, activity, bia) is None
    await api.start(bia, activity)
    await api.save(bia, activity, 0, "B")
    # O prazo novo também fecha sozinho.
    clock.now = TOMORROW + timedelta(days=2)
    assert await api.score(teacher, activity, bia) == 10


async def test_quem_faltou_fica_sem_nota_se_o_professor_nao_pedir_zero(
    api: Api, teacher: Person, ana: Person, clock: Clock
) -> None:
    activity = await api.create(teacher, CHOICE, due_at=TOMORROW.isoformat())
    clock.now = TOMORROW
    assert await api.score(teacher, activity, ana) is None
    assert (await api.report(ana))["weighted_average"] is None


async def test_tempo_de_prova(
    api: Api, teacher: Person, ana: Person, bia: Person, clock: Clock
) -> None:
    activity = await api.create(
        teacher, CHOICE, NUMBER, time_limit_minutes=30, due_at=TOMORROW.isoformat()
    )
    state = await api.start(ana, activity)
    assert state["attempt"]["remaining_seconds"] == 30 * 60
    await api.save(ana, activity, 0, "B")
    clock.now = START + timedelta(minutes=31)
    late = await api.save(ana, activity, 1, "7/3", expected=409)
    assert "tempo acabou" in late["detail"]
    assert (await api.state(ana, activity))["attempt"]["points"] == 1
    # O prazo da turma corta o tempo de quem começa em cima da hora.
    clock.now = TOMORROW - timedelta(minutes=10)
    assert (await api.start(bia, activity))["attempt"]["remaining_seconds"] == 10 * 60


async def test_quem_fechou_a_pagina_tambem_aparece_para_corrigir(
    api: Api, teacher: Person, ana: Person, clock: Clock
) -> None:
    activity = await api.create(teacher, OPEN, time_limit_minutes=60)
    await api.start(ana, activity)
    await api.save(ana, activity, 0, "Troque dois elementos de lugar.")
    notices = f"{API}/notices"
    assert (await api.call(teacher, "GET", notices))["reviews"] == []
    clock.now += timedelta(hours=2)
    [review] = (await api.call(teacher, "GET", notices))["reviews"]
    assert (review["activity_id"], review["waiting"]) == (activity["id"], 1)


async def test_ainda_nao_abriu(api: Api, teacher: Person, ana: Person, clock: Clock) -> None:
    activity = await api.create(teacher, CHOICE, opens_at=TOMORROW.isoformat())
    [item] = await api.call(ana, "GET", f"{API}/student-activities")
    assert (item["phase"], item["title"]) == ("em_breve", "Lista 1")
    assert (await api.state(ana, activity))["questions"] == []
    await api.start(ana, activity, expected=409)
    clock.now = TOMORROW
    await api.start(ana, activity)


async def test_vale_a_melhor_tentativa(api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE, NUMBER, max_attempts=2)
    first = await api.answer_all(ana, activity, "B", "7/3")
    # Com tentativa sobrando, o aluno vê o que acertou, mas não o gabarito.
    feedback = first["questions"][0]["feedback"]
    assert (feedback["correct"], feedback["correct_answer"]) == (True, None)
    assert feedback["explanation"] == ""
    # Enquanto ele responde, a página não diz se está certo.
    await api.start(ana, activity)
    await api.save(ana, activity, 0, "A")
    questions = (await api.state(ana, activity))["questions"]
    assert [(q["value"], q["feedback"]) for q in questions] == [("A", None), (None, None)]
    second = await api.submit(ana, activity)
    assert (second["attempt"]["points"], second["activity"]["best_points"]) == (0, 2)
    feedback = second["questions"][0]["feedback"]
    assert (feedback["correct_answer"], feedback["explanation"]) == ("B", CHOICE["explanation"])
    assert await api.score(teacher, activity, ana) == 10
    await api.start(ana, activity, expected=409)


async def test_entregar_de_novo_nao_muda_nada(api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE)
    delivered = await api.answer_all(ana, activity, "B")
    again = await api.submit(ana, activity)
    assert (again["activity"], again["questions"]) == (
        delivered["activity"],
        delivered["questions"],
    )
    await api.save(ana, activity, 0, "A", expected=409)


# --- Quando o aluno vê a correção -------------------------------------------------------


async def test_correcao_depois_do_prazo(
    api: Api, teacher: Person, ana: Person, clock: Clock
) -> None:
    activity = await api.create(teacher, CHOICE, due_at=TOMORROW.isoformat(), feedback="apos_prazo")

    async def seen() -> tuple:
        state, report = await api.state(ana, activity), await api.report(ana)
        [grade] = report["assessments"]
        return (
            state["attempt"]["points"],
            state["activity"]["best_points"],
            state["questions"][0]["feedback"] is not None,
            grade["score"],
            grade["score_withheld"],
            report["weighted_average"],
        )

    await api.answer_all(ana, activity, "B")
    assert await seen() == (None, None, False, None, True, None)
    # A equipe já vê a nota.
    assert await api.score(teacher, activity, ana) == 10
    clock.now = TOMORROW
    assert await seen() == (1, 1, True, 10, False, 10)


async def test_correcao_liberada_a_mao(api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE, feedback="quando_liberar")
    await api.answer_all(ana, activity, "B")
    url = f"{API}/activities/{activity['id']}/feedback-release"
    for released in (True, False):
        await api.call(teacher, "PUT", url, {"released": released})
        assert (await api.state(ana, activity))["feedback_visible"] is released
        assert (await api.report(ana))["assessments"][0]["score_withheld"] is not released


# --- Questões ---------------------------------------------------------------------------


async def test_depois_da_primeira_resposta_as_questoes_nao_entram_nem_saem(
    api: Api, teacher: Person, ana: Person
) -> None:
    activity = await api.create(teacher, CHOICE, NUMBER)
    base = f"{API}/activities/{activity['id']}"
    first, second = (question["id"] for question in activity["questions"])
    order = {"question_ids": [second, first]}
    activity = await api.call(teacher, "PUT", f"{base}/question-order", order)
    assert [question["id"] for question in activity["questions"]] == [second, first]
    await api.call(teacher, "PUT", f"{base}/question-order", {"question_ids": [first]}, 409)

    await api.answer_all(ana, activity, "1", "A")
    await api.call(teacher, "POST", f"{base}/questions", NUMBER, 409)
    await api.call(teacher, "DELETE", f"{API}/activity-questions/{first}", expected=409)
    await api.call(teacher, "PUT", f"{base}/question-order", order, 409)
    one_less = CHOICE | {"options": ["3", "6"]}
    await api.call(teacher, "PUT", f"{API}/activity-questions/{first}", one_less, 409)
    # Anular dá os pontos a todos.
    annulled = CHOICE | {"is_annulled": True}
    await api.call(teacher, "PUT", f"{API}/activity-questions/{first}", annulled)
    assert await api.score(teacher, activity, ana) == 5


async def test_atividade_publicada_nao_fica_sem_questao(api: Api, teacher: Person) -> None:
    draft = await api.create(teacher, publish=False)
    await api.call(teacher, "POST", f"{API}/activities/{draft['id']}/publish", expected=409)
    activity = await api.create(teacher, CHOICE)
    question = activity["questions"][0]["id"]
    await api.call(teacher, "DELETE", f"{API}/activity-questions/{question}", expected=409)


async def test_resultado_por_questao(api: Api, teacher: Person, ana: Person, bia: Person) -> None:
    activity = await api.create(teacher, CHOICE, NUMBER, OPEN)
    await api.answer_all(ana, activity, "B", "1", "Sim")
    await api.answer_all(bia, activity, "B", "", "")
    results = await api.results(teacher, activity)
    assert (results["delivered"], results["total_points"]) == (2, 4)
    assert [(q["answered"], q["correct"]) for q in results["questions"]] == [
        (2, 2),
        (1, 0),
        (1, None),
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3,5", Fraction(7, 2)),
        (" -2 ", Fraction(-2)),
        ("−1.25", Fraction(-5, 4)),
        ("7 / 3", Fraction(7, 3)),
        ("0,5/0,25", Fraction(2)),
        ("1/0", None),
        ("x = 3", None),
        ("1.000,5", None),
        ("", None),
    ],
)
def test_numero_como_se_escreve(text: str, expected: Fraction | None) -> None:
    assert parse_number(text) == expected


async def test_tolerancia_da_resposta_numerica(api: Api, teacher: Person, ana: Person) -> None:
    exact = NUMBER | {"correct_answer": "0,3"}
    rounded = NUMBER | {"correct_answer": "3,14", "tolerance": 0.01}
    activity = await api.create(teacher, exact, rounded, rounded)
    state = await api.answer_all(ana, activity, "3/10", "3,15", "3,151")
    assert [q["feedback"]["correct"] for q in state["questions"]] == [True, True, False]


async def test_resposta_que_nao_cabe_na_questao(api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE, NUMBER)
    await api.start(ana, activity)
    for index, value in ((0, "D"), (0, "AB"), (1, "dois")):
        await api.save(ana, activity, index, value, expected=400)
    await api.save(ana, activity, 0, "A")
    await api.save(ana, activity, 0, "")
    assert (await api.state(ana, activity))["questions"][0]["value"] is None
    other = await api.create(teacher, CHOICE, title="Lista 2")
    await api.save(ana, activity | {"questions": other["questions"]}, 0, "B", expected=404)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"options": ["3"], "correct_answer": "A"}, "pelo menos duas"),
        ({"correct_answer": "D"}, "alternativa correta"),
        ({"correct_answer": "AB"}, "alternativa correta"),
        ({"kind": "numerica"}, "múltipla escolha"),
        ({"kind": "numerica", "options": [], "correct_answer": "x"}, "um número"),
        ({"kind": "aberta", "options": []}, "não tem resposta certa"),
    ],
)
async def test_questao_mal_montada(api: Api, teacher: Person, change: dict, message: str) -> None:
    activity = await api.create(teacher, publish=False)
    url = f"{API}/activities/{activity['id']}/questions"
    error = await api.call(teacher, "POST", url, CHOICE | change, 422)
    assert message in error["detail"][0]["msg"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"feedback": "apos_prazo"}, "defina o prazo"),
        ({"missing_counts_zero": True}, "defina o prazo"),
        ({"opens_at": TOMORROW.isoformat(), "due_at": START.isoformat()}, "depois da abertura"),
    ],
)
async def test_configuracao_sem_sentido(
    api: Api, teacher: Person, change: dict, message: str
) -> None:
    body = {"title": "Lista 1", "kind": "lista", "grading": "acertos", **change}
    error = await api.call(teacher, "POST", f"{api.course}/activities", body, 422)
    assert message in error["detail"][0]["msg"]


# --- Quem pode o quê --------------------------------------------------------------------


async def test_cada_um_no_seu_lado(school: School, api: Api, teacher: Person, ana: Person) -> None:
    activity = await api.create(teacher, CHOICE)
    await api.answer_all(ana, activity, "B")
    attempt = (await api.results(teacher, activity))["students"][0]["attempts"][0]["id"]
    staff_routes = [
        f"{api.course}/activities",
        f"{API}/activities/{activity['id']}",
        f"{API}/activities/{activity['id']}/results",
        f"{API}/activity-attempts/{attempt}",
    ]
    student_routes = [
        f"{API}/student-activities",
        f"{API}/student-activities/{activity['id']}",
    ]
    nobody = Person(UUID(int=0), {})
    for route in staff_routes:
        await api.call(ana, "GET", route, expected=403)
        await api.call(nobody, "GET", route, expected=401)
    for route in student_routes:
        await api.call(teacher, "GET", route, expected=403)
        await api.call(nobody, "GET", route, expected=401)
    coordinator = await school.staff("Profª Coordenação", UserRole.SUPERVISOR)
    await api.call(coordinator, "GET", staff_routes[0], expected=403)

    outsider = await school.student("Caio Dias", "analise")
    assert await api.call(outsider, "GET", student_routes[0]) == []
    await api.call(outsider, "GET", student_routes[1], expected=404)
    await api.start(outsider, activity, expected=404)


async def test_quem_faz_dois_cursos_longos_responde_nos_dois(
    school: School, api: Api, teacher: Person
) -> None:
    both = await school.student("Fábio Luz", "analise", ALGEBRA)
    activity = await api.create(teacher, CHOICE)
    await api.answer_all(both, activity, "B")
    assert await api.score(teacher, activity, both) == 10
    assert (await api.report(both))["weighted_average"] == 10


async def test_auditoria(api: Api, teacher: Person, ana: Person, db_session: AsyncSession) -> None:
    activity = await api.create(teacher, CHOICE)
    await api.answer_all(ana, activity, "B")
    log = await db_session.scalars(
        select(AuditLog)
        .where(AuditLog.action.startswith("activity."))
        .order_by(AuditLog.created_at)
    )
    entries = [(entry.action, entry.actor_id) for entry in log]
    assert entries == [
        ("activity.created", teacher.id),
        ("activity.published", teacher.id),
        ("activity.submitted", ana.id),
    ]


async def test_o_login_dura_ate_o_fim_da_prova(
    client: AsyncClient,
    api: Api,
    teacher: Person,
    ana: Person,
    clock: Clock,
    test_settings: Settings,
) -> None:
    """O login dura uma hora, e uma prova pode passar disso."""
    token = ana.headers["Authorization"].removeprefix("Bearer ")
    ana.headers = {"Cookie": f"{test_settings.cookie_name}={token}"}

    def renewed() -> int | None:
        minutes = login_minutes(client, test_settings)
        client.cookies.clear()
        return minutes

    exam = await api.create(teacher, CHOICE, kind="prova", time_limit_minutes=100)
    client.cookies.clear()
    await api.start(ana, exam)
    assert renewed() == 115
    # Também para quem precisou entrar de novo no meio dela e recarregou a página.
    clock.now += timedelta(minutes=30)
    await api.state(ana, exam)
    assert renewed() == 85
    clock.now += timedelta(minutes=10)
    await api.save(ana, exam, 0, "B")
    assert renewed() == 75
    # Perto do fim, não fica menor do que um login comum.
    clock.now += timedelta(minutes=55)
    await api.save(ana, exam, 0, "C")
    assert renewed() == 60
    await api.submit(ana, exam)
    assert renewed() == 60
    await api.state(ana, exam)
    assert renewed() is None

    # Uma lista não tem hora para acabar: a contagem recomeça a cada resposta.
    clock.now = START
    homework = await api.create(teacher, CHOICE, title="Lista 2", due_at=TOMORROW.isoformat())
    await api.start(ana, homework)
    assert renewed() == 60
    await api.save(ana, homework, 0, "B")
    assert renewed() == 60
