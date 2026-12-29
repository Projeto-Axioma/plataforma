"""Prova e seleção: resultado oculto, janela da prova, ranking, reingresso e corridas.

Cobre os achados EXM-01 a EXM-04, AUZ-02 e EXM-06 de docs/seguranca/auditoria.md.
"""

from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import exams as exams_module
from app.api.v1 import selection as selection_module
from app.core.config import Settings
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    CourseModality,
    ExamAttempt,
    ExamAttemptStatus,
    ExamQuestion,
    GradeLevel,
    SchoolType,
)
from app.models.user import UserRole
from app.services.seed import seed_initial_edition
from tests.application_payload import HOME_AND_SATURDAYS
from tests.session_cookie import login_minutes
from tests.sql_locks import capture_selects, locked_selects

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


async def _login(client: AsyncClient, email: str) -> None:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200, resp.text


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _apply_minicurso(
    client: AsyncClient, *, returning: bool = False
) -> dict[str, object]:
    resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": returning,
            "school_name": "Escola Estadual",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "2_em",
            "birth_date": "2006-01-12",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _edition(db: AsyncSession) -> Edition:
    edition = (
        await db.execute(select(Edition).where(Edition.code == "2027.1"))
    ).scalar_one()
    await db.refresh(edition)
    return edition


async def _update_edition(db: AsyncSession, **values: object) -> Edition:
    edition = await _edition(db)
    for key, value in values.items():
        setattr(edition, key, value)
    await db.commit()
    return edition


async def _candidate_with_application(
    client: AsyncClient, email: str, *, returning: bool = False
) -> dict[str, object]:
    await _register(client, email)
    return await _apply_minicurso(client, returning=returning)


async def _application(db: AsyncSession, app_id: str) -> Application:
    app = (
        await db.execute(select(Application).where(Application.id == UUID(app_id)))
    ).scalar_one()
    await db.refresh(app)
    return app


# --- 1. Resultado oculto até a publicação (EXM-01) -------------------------------


async def test_score_and_position_hidden_until_results_published(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, "oculto@exemplo.org")
    assert created["exam_score"] is None

    state = (await client.post("/api/v1/exams/attempts/start")).json()
    q1 = state["questions"][0]
    assert (
        await client.put(
            f"/api/v1/exams/attempts/me/answers/{q1['id']}",
            json={"selected_option": "C"},
        )
    ).status_code == 200

    submitted = (await client.post("/api/v1/exams/attempts/me/submit")).json()
    assert submitted["attempt"]["status"] == "corrigida"
    assert submitted["attempt"]["score"] is None
    assert submitted["results_published"] is False

    mine = (await client.get("/api/v1/exams/attempts/me")).json()
    assert mine["attempt"]["score"] is None
    me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert me["exam_score"] is None
    assert me["ranking_position"] is None

    # ADM: publicar com a prova aberta é recusado; fecha, ranqueia e publica.
    await _dev_login(client, UserRole.ADM)
    edition = await _edition(db_session)
    early = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/results", json={"published": True}
    )
    assert early.status_code == 409
    adm_items = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    adm_item = next(i for i in adm_items if i["user_email"] == "oculto@exemplo.org")
    assert adm_item["exam_score"] == 2.0

    assert (
        await client.patch(
            f"/api/v1/admin/selection/editions/{edition.id}", json={"exam_open": False}
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/selection/editions/{edition.id}/run-ranking",
            json={},
        )
    ).status_code == 200
    published = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/results", json={"published": True}
    )
    assert published.status_code == 200
    assert published.json()["results_published"] is True

    # Reabrir a prova com o resultado publicado é recusado.
    reopen = await client.patch(
        f"/api/v1/admin/selection/editions/{edition.id}", json={"exam_open": True}
    )
    assert reopen.status_code == 409

    await _login(client, "oculto@exemplo.org")
    me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert me["exam_score"] == 2.0
    assert me["ranking_position"] == 1
    mine = (await client.get("/api/v1/exams/attempts/me")).json()
    assert mine["attempt"]["score"] == 2.0
    assert mine["results_published"] is True
    current = (await client.get("/api/v1/selection/current")).json()
    assert current["edition"]["results_published"] is True

    # Retirar a publicação volta a esconder.
    await _dev_login(client, UserRole.ADM)
    assert (
        await client.post(
            f"/api/v1/admin/selection/editions/{edition.id}/results",
            json={"published": False},
        )
    ).status_code == 200
    await _login(client, "oculto@exemplo.org")
    me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert me["exam_score"] is None


async def test_only_adm_publishes_results(client: AsyncClient, db_session: AsyncSession) -> None:
    edition = await _edition(db_session)
    for role in (UserRole.PUBLICO, UserRole.SUPERVISOR, UserRole.MEMBRO):
        await _dev_login(client, role)
        resp = await client.post(
            f"/api/v1/admin/selection/editions/{edition.id}/results", json={"published": True}
        )
        assert resp.status_code == 403
    assert (await _edition(db_session)).results_published is False


# --- 2. Anotação interna fora da resposta do candidato (AUZ-02) ------------------


async def test_admin_notes_never_returned_to_candidate(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = await _candidate_with_application(client, "notas@exemplo.org")
    assert "admin_notes" not in created

    await _dev_login(client, UserRole.ADM)
    patched = await client.patch(
        f"/api/v1/admin/selection/applications/{created['id']}",
        json={"admin_notes": "NOTA INTERNA: suspeita de fraude"},
    )
    assert patched.status_code == 200
    assert patched.json()["admin_notes"] == "NOTA INTERNA: suspeita de fraude"
    listed = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    assert any(i.get("admin_notes") == "NOTA INTERNA: suspeita de fraude" for i in listed)

    await _login(client, "notas@exemplo.org")
    me = await client.get("/api/v1/selection/applications/me")
    assert me.status_code == 200
    assert "admin_notes" not in me.json()["application"]
    assert "NOTA INTERNA" not in me.text
    assert "returning_verified" not in me.json()["application"]


# --- 3. Janela absoluta da prova (EXM-01, EXM-02) --------------------------------


async def test_exam_window_blocks_start_before_and_after(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    await _update_edition(
        db_session,
        exam_open=True,
        exam_starts_at=now + timedelta(hours=1),
        exam_ends_at=now + timedelta(hours=4),
    )
    await _candidate_with_application(client, "janela@exemplo.org")
    before = await client.post("/api/v1/exams/attempts/start")
    assert before.status_code == 403
    assert "ainda não começou" in before.json()["detail"]

    await _update_edition(
        db_session,
        exam_starts_at=now - timedelta(hours=4),
        exam_ends_at=now - timedelta(minutes=1),
    )
    after = await client.post("/api/v1/exams/attempts/start")
    assert after.status_code == 403
    assert "já terminou" in after.json()["detail"]


async def test_attempt_never_outlives_window_end(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    ends_at = now + timedelta(minutes=30)
    await _update_edition(
        db_session,
        exam_open=True,
        exam_starts_at=now - timedelta(minutes=5),
        exam_ends_at=ends_at,
    )
    await _candidate_with_application(client, "fimjanela@exemplo.org")
    started = await client.post("/api/v1/exams/attempts/start")
    assert started.status_code == 200, started.text
    state = started.json()
    # Duração da edição é de 180 minutos, mas a janela termina em 30.
    assert state["remaining_seconds"] <= 30 * 60
    expires_at = datetime.fromisoformat(state["attempt"]["expires_at"])
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    assert expires_at <= ends_at + timedelta(seconds=1)

    # O ADM antecipa o fim da janela: a tentativa é encerrada e não aceita resposta.
    await _update_edition(db_session, exam_ends_at=now - timedelta(seconds=1))
    q1 = state["questions"][0]
    late = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "C"}
    )
    assert late.status_code == 409
    mine = (await client.get("/api/v1/exams/attempts/me")).json()
    assert mine["attempt"]["status"] == "corrigida"


async def test_closing_exam_finalizes_attempts_in_progress(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _update_edition(db_session, exam_open=True)
    await _candidate_with_application(client, "fechar@exemplo.org")
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    q1 = state["questions"][0]
    assert (
        await client.put(
            f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "C"}
        )
    ).status_code == 200
    attempt_id = UUID(state["attempt"]["id"])

    await _dev_login(client, UserRole.ADM)
    edition = await _edition(db_session)
    closed = await client.patch(
        f"/api/v1/admin/selection/editions/{edition.id}", json={"exam_open": False}
    )
    assert closed.status_code == 200

    attempt = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.id == attempt_id))
    ).scalar_one()
    await db_session.refresh(attempt)
    assert attempt.status == ExamAttemptStatus.CORRIGIDA
    assert attempt.score == 2.0

    await _login(client, "fechar@exemplo.org")
    late = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "A"}
    )
    assert late.status_code == 409


async def test_attempt_left_running_with_exam_closed_is_finalized_on_read(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Tentativas que ficaram abertas antes desta correção são encerradas ao serem lidas."""
    await _update_edition(db_session, exam_open=True)
    await _candidate_with_application(client, "legado@exemplo.org")
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    q1 = state["questions"][0]
    await _update_edition(db_session, exam_open=False)

    save = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "C"}
    )
    assert save.status_code == 409
    mine = (await client.get("/api/v1/exams/attempts/me")).json()
    assert mine["attempt"]["status"] == "corrigida"


async def test_login_lasts_until_the_exam_ends(
    client: AsyncClient, db_session: AsyncSession, test_settings: Settings
) -> None:
    """A prova dura três horas, e o login, uma: sem isto ele acabava no meio dela."""
    await _update_edition(db_session, exam_open=True)
    email = "login.prova@exemplo.org"
    await _candidate_with_application(client, email)
    assert login_minutes(client, test_settings) == 60
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    assert login_minutes(client, test_settings) == 195

    # Quem entra de novo no meio da prova volta à página, que lê a tentativa.
    await _login(client, email)
    assert login_minutes(client, test_settings) == 60
    await client.get("/api/v1/exams/attempts/me")
    assert login_minutes(client, test_settings) == 195
    await _login(client, email)
    answer = f"/api/v1/exams/attempts/me/answers/{state['questions'][0]['id']}"
    assert (await client.put(answer, json={"selected_option": "C"})).status_code == 200
    assert login_minutes(client, test_settings) == 195

    # Entregue a prova, o login volta a durar uma hora, e ler o resultado não o estica.
    await client.post("/api/v1/exams/attempts/me/submit")
    assert login_minutes(client, test_settings) == 60
    await client.get("/api/v1/exams/attempts/me")
    assert login_minutes(client, test_settings) == 60


async def test_edition_window_validation(client: AsyncClient, db_session: AsyncSession) -> None:
    edition = await _edition(db_session)
    await _dev_login(client, UserRole.ADM)
    url = f"/api/v1/admin/selection/editions/{edition.id}"

    naive = await client.patch(url, json={"exam_starts_at": "2027-03-10T14:00:00"})
    assert naive.status_code == 422

    inverted = await client.patch(
        url,
        json={
            "exam_starts_at": "2027-03-10T18:00:00-03:00",
            "exam_ends_at": "2027-03-10T14:00:00-03:00",
        },
    )
    assert inverted.status_code == 422

    ok = await client.patch(
        url,
        json={
            "exam_starts_at": "2027-03-10T14:00:00-03:00",
            "exam_ends_at": "2027-03-10T18:00:00-03:00",
        },
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert datetime.fromisoformat(body["exam_starts_at"]).astimezone(UTC).hour == 17
    assert datetime.fromisoformat(body["exam_ends_at"]).astimezone(UTC).hour == 21

    cleared = await client.patch(url, json={"exam_ends_at": None})
    assert cleared.status_code == 200
    assert cleared.json()["exam_ends_at"] is None
    assert cleared.json()["exam_starts_at"] is not None


# --- 4. Padrões seguros (EXM-02) -------------------------------------------------


async def test_seed_creates_exam_closed(db_session: AsyncSession) -> None:
    edition = await seed_initial_edition(db_session)
    assert edition.exam_open is False
    assert edition.results_published is False
    assert Edition().exam_open is not True


async def test_exam_closed_by_default_blocks_start(client: AsyncClient) -> None:
    await _candidate_with_application(client, "padrao@exemplo.org")
    resp = await client.post("/api/v1/exams/attempts/start")
    assert resp.status_code == 403


async def test_new_question_is_draft_by_default(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "rascunho@exemplo.org")
    before = (await client.get("/api/v1/selection/current")).json()["published_questions_count"]

    await _dev_login(client, UserRole.ADM)
    created = await client.post(
        "/api/v1/admin/selection/questions",
        json={
            "order_index": 9,
            "statement": "Questão em rascunho",
            "options_json": {"A": "1", "B": "2", "C": "3", "D": "4", "E": "5"},
            "correct_option": "B",
            "points": 1.0,
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["is_published"] is False

    after = (await client.get("/api/v1/selection/current")).json()["published_questions_count"]
    assert after == before

    # Quem pede explicitamente continua podendo publicar na criação.
    explicit = await client.post(
        "/api/v1/admin/selection/questions",
        json={
            "order_index": 10,
            "statement": "Questão publicada",
            "options_json": {"A": "1", "B": "2", "C": "3", "D": "4", "E": "5"},
            "correct_option": "B",
            "points": 1.0,
            "is_published": True,
        },
    )
    assert explicit.json()["is_published"] is True


# --- 5. Situação da inscrição ao iniciar (EXM-02) ---------------------------------


@pytest.mark.parametrize(
    "blocked_status", [ApplicationStatus.DESISTENTE, ApplicationStatus.NAO_SELECIONADO]
)
async def test_withdrawn_or_disqualified_candidate_cannot_start(
    client: AsyncClient, db_session: AsyncSession, blocked_status: ApplicationStatus
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, f"{blocked_status.value}@exemplo.org")
    app = await _application(db_session, str(created["id"]))
    app.status = blocked_status
    await db_session.commit()

    resp = await client.post("/api/v1/exams/attempts/start")
    assert resp.status_code == 403
    count = (
        await db_session.execute(
            select(ExamAttempt).where(ExamAttempt.application_id == app.id)
        )
    ).scalar_one_or_none()
    assert count is None


async def test_withdrawn_candidate_cannot_keep_answering(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, "desistiu.meio@exemplo.org")
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    app = await _application(db_session, str(created["id"]))
    app.status = ApplicationStatus.DESISTENTE
    await db_session.commit()

    q1 = state["questions"][0]
    resp = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "C"}
    )
    assert resp.status_code == 403


# --- 6. Ranking (EXM-03) ---------------------------------------------------------


async def _make_app(
    db: AsyncSession,
    client: AsyncClient,
    edition: Edition,
    email: str,
    *,
    score: float | None,
    status: ApplicationStatus = ApplicationStatus.INSCRITO,
) -> Application:
    user = await _register(client, email)
    app = Application(
        edition_id=edition.id,
        user_id=UUID(user["id"]),
        modality=CourseModality.MINICURSO,
        is_returning_student=False,
        school_name="Escola Teste",
        school_type=SchoolType.PUBLICA,
        grade_level=GradeLevel.EM_2,
        birth_date=date(2006, 4, 10),
        status=status,
        exam_score=score,
    )
    db.add(app)
    await db.commit()
    await db.refresh(app)
    return app


async def test_ranking_refused_while_exam_open(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    edition = await _update_edition(db_session, exam_open=True)
    await _dev_login(client, UserRole.ADM)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/run-ranking",
        json={},
    )
    assert resp.status_code == 409


async def test_ranking_keeps_disqualified_and_grades_expired_attempts(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    edition = await _edition(db_session)
    disqualified = await _make_app(
        db_session, client, edition, "desclassificado@exemplo.org",
        score=10.0, status=ApplicationStatus.NAO_SELECIONADO,
    )
    withdrawn = await _make_app(
        db_session, client, edition, "desistente@exemplo.org",
        score=9.0, status=ApplicationStatus.DESISTENTE,
    )
    regular = await _make_app(db_session, client, edition, "regular@exemplo.org", score=5.0)

    # Candidato que deixou o cronômetro acabar sem voltar ao site (sem nota ainda).
    sleeper = await _make_app(db_session, client, edition, "dorminhoco@exemplo.org", score=None)
    question = (
        await db_session.execute(
            select(ExamQuestion)
            .where(ExamQuestion.edition_id == edition.id, ExamQuestion.is_published.is_(True))
            .order_by(ExamQuestion.order_index.asc())
        )
    ).scalars().first()
    assert question is not None
    started = datetime.now(UTC) - timedelta(hours=4)
    attempt = ExamAttempt(
        application_id=sleeper.id,
        edition_id=edition.id,
        started_at=started,
        expires_at=started + timedelta(hours=3),
        status=ExamAttemptStatus.EM_ANDAMENTO,
    )
    db_session.add(attempt)
    await db_session.flush()
    from app.models.selection import ExamAnswer

    db_session.add(
        ExamAnswer(
            attempt_id=attempt.id,
            question_id=question.id,
            selected_option=question.correct_option,
        )
    )
    await db_session.commit()

    await _dev_login(client, UserRole.ADM)
    resp = await client.post(
        f"/api/v1/admin/selection/editions/{edition.id}/run-ranking",
        json={},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["attempts_finalized"] == 1

    assert (await _application(db_session, str(disqualified.id))).status == (
        ApplicationStatus.NAO_SELECIONADO
    )
    assert (await _application(db_session, str(withdrawn.id))).status == (
        ApplicationStatus.DESISTENTE
    )
    sleeper_after = await _application(db_session, str(sleeper.id))
    assert sleeper_after.exam_score == question.points
    assert sleeper_after.status == ApplicationStatus.CONVOCADO
    assert sleeper_after.ranking_position is not None
    regular_after = await _application(db_session, str(regular.id))
    assert regular_after.status == ApplicationStatus.CONVOCADO
    await db_session.refresh(attempt)
    assert attempt.status == ExamAttemptStatus.CORRIGIDA


# --- 7. Reingresso conferido (EXM-04) --------------------------------------------


async def test_returning_without_previous_enrollment_is_flagged(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = await _candidate_with_application(
        client, "falso.egresso@exemplo.org", returning=True
    )
    app = await _application(db_session, str(created["id"]))
    assert app.returning_verified is False

    await _dev_login(client, UserRole.ADM)
    items = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    item = next(i for i in items if i["user_email"] == "falso.egresso@exemplo.org")
    assert item["is_returning_student"] is True
    assert item["returning_verified"] is False


async def test_returning_with_previous_enrollment_is_verified(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await _register(client, "egresso@exemplo.org")
    past = Edition(code="2026.2", title="Ciclo 2026.2", status="encerrada")
    db_session.add(past)
    await db_session.flush()
    db_session.add(
        Application(
            edition_id=past.id,
            user_id=UUID(user["id"]),
            modality=CourseModality.MINICURSO,
            is_returning_student=False,
            school_name="Escola Antiga",
            school_type=SchoolType.PUBLICA,
            grade_level=GradeLevel.EM_1,
            birth_date=date(2007, 2, 2),
            status=ApplicationStatus.MATRICULADO,
        )
    )
    await db_session.commit()

    created = await _apply_minicurso(client, returning=True)
    app = await _application(db_session, str(created["id"]))
    assert app.returning_verified is True

    # Quem não pede reingresso fica sem marcação.
    await _register(client, "novato@exemplo.org")
    novato = await _apply_minicurso(client)
    assert (await _application(db_session, str(novato["id"]))).returning_verified is None


async def test_returning_application_created_before_the_check_is_flagged_unverified(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Inscrição de reingresso anterior à migration (returning_verified NULL) não passa
    por verificada: a resposta administrativa a marca como não verificada."""
    created = await _candidate_with_application(
        client, "anterior.migration@exemplo.org", returning=True
    )
    app = await _application(db_session, str(created["id"]))
    app.returning_verified = None
    await db_session.commit()

    await _dev_login(client, UserRole.ADM)
    items = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    item = next(i for i in items if i["user_email"] == "anterior.migration@exemplo.org")
    assert item["is_returning_student"] is True
    assert item["returning_verified"] is False


# --- 8. Corridas (EXM-06) --------------------------------------------------------


def test_attempt_is_locked_when_saving_and_submitting() -> None:
    captured: list[object] = []

    class _FakeResult:
        def scalar_one_or_none(self) -> None:
            return None

    class _FakeDb:
        async def execute(self, query: object) -> _FakeResult:
            captured.append(query)
            return _FakeResult()

    import asyncio

    asyncio.run(exams_module._get_attempt(_FakeDb(), UUID(int=1), lock=True))  # type: ignore[arg-type]
    asyncio.run(exams_module._get_attempt(_FakeDb(), UUID(int=1)))  # type: ignore[arg-type]
    locked_sql = str(captured[0].compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]
    plain_sql = str(captured[1].compile(dialect=postgresql.dialect()))  # type: ignore[attr-defined]
    assert "FOR UPDATE" in locked_sql
    assert "FOR UPDATE" not in plain_sql


async def test_save_and_submit_routes_lock_the_attempt(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As duas rotas pedem a tentativa com trava; o teste acima só prova a consulta."""
    await _update_edition(db_session, exam_open=True)
    await _candidate_with_application(client, "trava.rotas@exemplo.org")
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    q1 = state["questions"][0]

    calls: list[bool] = []
    original = exams_module._get_attempt

    async def _spy(
        db: AsyncSession, application_id: UUID, *, lock: bool = False
    ) -> ExamAttempt | None:
        calls.append(lock)
        return await original(db, application_id, lock=lock)

    monkeypatch.setattr(exams_module, "_get_attempt", _spy)
    saved = await client.put(
        f"/api/v1/exams/attempts/me/answers/{q1['id']}", json={"selected_option": "C"}
    )
    assert saved.status_code == 200, saved.text
    submitted = await client.post("/api/v1/exams/attempts/me/submit")
    assert submitted.status_code == 200, submitted.text
    assert calls == [True, True]


@pytest.fixture
async def other_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    async with db_session_factory() as session:
        yield session


async def test_concurrent_exam_start_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    other_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, "corrida.prova@exemplo.org")
    edition = await _edition(db_session)
    original = exams_module._load_published_questions

    async def _racing_load(db: AsyncSession, edition_id: UUID) -> list[ExamQuestion]:
        # Outra requisição cria a tentativa entre a checagem e a gravação.
        now = datetime.now(UTC)
        other_session.add(
            ExamAttempt(
                application_id=UUID(str(created["id"])),
                edition_id=edition.id,
                started_at=now,
                expires_at=now + timedelta(hours=3),
                status=ExamAttemptStatus.EM_ANDAMENTO,
            )
        )
        await other_session.commit()
        return await original(db, edition_id)

    monkeypatch.setattr(exams_module, "_load_published_questions", _racing_load)
    resp = await client.post("/api/v1/exams/attempts/start")
    assert resp.status_code == 409


async def test_concurrent_application_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    other_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await _register(client, "corrida.inscricao@exemplo.org")
    edition = await _edition(db_session)
    original = selection_module.get_courses_map

    async def _racing_courses(db: AsyncSession, edition_id: UUID) -> object:
        other_session.add(
            Application(
                edition_id=edition.id,
                user_id=UUID(user["id"]),
                modality=CourseModality.MINICURSO,
                is_returning_student=False,
                school_name="Escola Paralela",
                school_type=SchoolType.PUBLICA,
                grade_level=GradeLevel.EM_2,
                birth_date=date(2006, 1, 1),
                status=ApplicationStatus.INSCRITO,
            )
        )
        await other_session.commit()
        return await original(db, edition_id)

    monkeypatch.setattr(selection_module, "get_courses_map", _racing_courses)
    resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": False,
            "school_name": "Escola Estadual",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "2_em",
            "birth_date": "2006-01-12",
            "accepts_regulation": True,
            "guardian_consent": True,
        },
    )
    assert resp.status_code == 409


# --- 9. Limite de taxa -----------------------------------------------------------


async def test_exam_start_is_rate_limited(client: AsyncClient) -> None:
    await _candidate_with_application(client, "taxa.prova@exemplo.org")
    statuses = [
        (await client.post("/api/v1/exams/attempts/start")).status_code
        for _ in range(exams_module.EXAM_START_LIMIT + 1)
    ]
    assert 429 not in statuses[:-1]
    assert statuses[-1] == 429


async def test_application_create_is_rate_limited(client: AsyncClient) -> None:
    await _register(client, "taxa.inscricao@exemplo.org")
    statuses = []
    for _ in range(selection_module.APPLICATION_CREATE_LIMIT + 1):
        resp = await client.post(
            "/api/v1/selection/applications",
            json={
                "modality": "minicurso",
                "is_returning_student": False,
                "school_name": "Escola Estadual",
                **HOME_AND_SATURDAYS,
                "school_type": "publica",
                "grade_level": "2_em",
                "birth_date": "2006-01-12",
                "accepts_regulation": True,
                "guardian_consent": True,
            },
        )
        statuses.append(resp.status_code)
    assert statuses[0] == 201
    assert set(statuses[1:-1]) == {409}
    assert statuses[-1] == 429


# --- 10. Revisão externa: finalização sob trava e desistentes ----------------------


async def test_closing_the_exam_locks_attempts_before_grading(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _update_edition(db_session, exam_open=True)
    await _candidate_with_application(client, "trava.fechar@exemplo.org")
    assert (await client.post("/api/v1/exams/attempts/start")).status_code == 200

    await _dev_login(client, UserRole.ADM)
    edition = await _edition(db_session)
    with capture_selects() as captured:
        closed = await client.patch(
            f"/api/v1/admin/selection/editions/{edition.id}", json={"exam_open": False}
        )
    assert closed.status_code == 200, closed.text
    locked = locked_selects(captured, "exam_attempts")
    assert locked, "as tentativas em andamento devem ser lidas com FOR UPDATE"
    assert "ORDER BY exam_attempts.id" in locked[0]
    # A trava vem antes da leitura das respostas usadas na nota.
    first_lock = captured.index(locked[0])
    answers_reads = [i for i, sql in enumerate(captured) if "FROM exam_answers" in sql]
    assert answers_reads and min(answers_reads) > first_lock


async def test_reading_an_expired_attempt_locks_it_before_grading(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _update_edition(db_session, exam_open=True)
    await _candidate_with_application(client, "trava.ler@exemplo.org")
    assert (await client.post("/api/v1/exams/attempts/start")).status_code == 200
    await _update_edition(db_session, exam_open=False)

    with capture_selects() as captured:
        mine = await client.get("/api/v1/exams/attempts/me")
    assert mine.json()["attempt"]["status"] == "corrigida"
    locked = locked_selects(captured, "exam_attempts")
    assert locked
    answers_reads = [i for i, sql in enumerate(captured) if "FROM exam_answers" in sql]
    assert min(answers_reads) > captured.index(locked[0])


async def test_attempt_finalized_by_another_request_is_not_graded_again(
    client: AsyncClient,
    db_session: AsyncSession,
    other_session: AsyncSession,
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, "trava.dupla@exemplo.org")
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    attempt_id = UUID(state["attempt"]["id"])
    edition = await _update_edition(db_session, exam_open=False)

    # Esta requisição leu a tentativa ainda "em andamento"...
    stale = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.id == attempt_id))
    ).scalar_one()
    assert stale.status == ExamAttemptStatus.EM_ANDAMENTO
    # ...e outra a corrigiu antes de ela conseguir a trava.
    other = (
        await other_session.execute(select(ExamAttempt).where(ExamAttempt.id == attempt_id))
    ).scalar_one()
    other.status = ExamAttemptStatus.CORRIGIDA
    other.score = 7.0
    await other_session.commit()

    assert await exams_module._finalize_if_expired(db_session, stale, edition) is False
    await db_session.commit()
    stored = (
        await other_session.execute(
            select(ExamAttempt)
            .where(ExamAttempt.id == attempt_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    assert stored.score == 7.0
    app = await _application(db_session, str(created["id"]))
    assert app.exam_score is None


@pytest.mark.parametrize(
    "blocked_status", [ApplicationStatus.DESISTENTE, ApplicationStatus.NAO_SELECIONADO]
)
async def test_blocked_candidate_cannot_resume_or_submit_open_attempt(
    client: AsyncClient, db_session: AsyncSession, blocked_status: ApplicationStatus
) -> None:
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(
        client, f"retoma.{blocked_status.value}@exemplo.org"
    )
    state = (await client.post("/api/v1/exams/attempts/start")).json()
    attempt_id = UUID(state["attempt"]["id"])
    app = await _application(db_session, str(created["id"]))
    app.status = blocked_status
    await db_session.commit()

    resumed = await client.post("/api/v1/exams/attempts/start")
    assert resumed.status_code == 403, resumed.text
    submitted = await client.post("/api/v1/exams/attempts/me/submit")
    assert submitted.status_code == 403, submitted.text

    attempt = (
        await db_session.execute(select(ExamAttempt).where(ExamAttempt.id == attempt_id))
    ).scalar_one()
    await db_session.refresh(attempt)
    assert attempt.status == ExamAttemptStatus.EM_ANDAMENTO
    assert attempt.score is None


async def test_blocked_candidate_still_sees_a_finished_attempt(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """A trava vale para prova em andamento; quem já enviou continua vendo o comprovante."""
    await _update_edition(db_session, exam_open=True)
    created = await _candidate_with_application(client, "enviou.depois@exemplo.org")
    await client.post("/api/v1/exams/attempts/start")
    assert (await client.post("/api/v1/exams/attempts/me/submit")).status_code == 200
    app = await _application(db_session, str(created["id"]))
    app.status = ApplicationStatus.NAO_SELECIONADO
    await db_session.commit()

    again = await client.post("/api/v1/exams/attempts/start")
    assert again.status_code == 200
    assert again.json()["attempt"]["status"] == "corrigida"


async def test_edition_transitions_lock_the_edition(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Abrir a prova, publicar o resultado e classificar não correm em paralelo."""
    edition = await _edition(db_session)
    await _dev_login(client, UserRole.ADM)
    base = f"/api/v1/admin/selection/editions/{edition.id}"
    calls = [
        ("patch", base, {"exam_open": True}),
        ("patch", base, {"exam_open": False}),
        ("post", f"{base}/results", {"published": True}),
        ("post", f"{base}/run-ranking", {}),
    ]
    for method, url, body in calls:
        with capture_selects() as captured:
            resp = await getattr(client, method)(url, json=body)
        assert resp.status_code == 200, (url, resp.text)
        assert locked_selects(captured, "editions"), url


async def test_question_created_outside_the_api_is_draft_by_default(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """Revisão externa: o padrão do modelo (e do banco) também é rascunho."""
    edition = await _edition(db_session)
    question = ExamQuestion(
        edition_id=edition.id,
        order_index=99,
        statement="Criada por script",
        options_json={"A": "1", "B": "2"},
        correct_option="A",
    )
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    assert question.is_published is False

    server_default = ExamQuestion.__table__.c.is_published.server_default
    assert server_default is not None
    assert str(server_default.arg.compile(dialect=postgresql.dialect())) == "false"


# --- Convocação oculta até a publicação do resultado ------------------------------


async def test_ranking_outcome_hidden_from_candidate_until_published(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    created = await _candidate_with_application(client, "espera@exemplo.org")
    edition = await _edition(db_session)
    results_url = f"/api/v1/admin/selection/editions/{edition.id}/results"

    for ranked_status in (ApplicationStatus.CONVOCADO, ApplicationStatus.LISTA_ESPERA):
        app = await _application(db_session, str(created["id"]))
        app.status = ranked_status
        await db_session.commit()

        await _login(client, "espera@exemplo.org")
        me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
        assert me["status"] == "inscrito"
        assert me["assigned_course_id"] is None and me["assigned_course_name"] is None

        # A equipe continua vendo a situação real.
        await _dev_login(client, UserRole.ADM)
        items = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
        item = next(i for i in items if i["user_email"] == "espera@exemplo.org")
        assert item["status"] == ranked_status.value

        assert (await client.post(results_url, json={"published": True})).status_code == 200
        await _login(client, "espera@exemplo.org")
        me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
        assert me["status"] == ranked_status.value

        await _dev_login(client, UserRole.ADM)
        assert (await client.post(results_url, json={"published": False})).status_code == 200


async def test_returning_student_sees_manual_convocation_without_publication(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """O reingresso não é ranqueado: a convocação manual não espera a publicação."""
    created = await _candidate_with_application(
        client, "egresso.convocado@exemplo.org", returning=True
    )
    app = await _application(db_session, str(created["id"]))
    app.status = ApplicationStatus.CONVOCADO
    await db_session.commit()
    assert (await _edition(db_session)).results_published is False

    me = (await client.get("/api/v1/selection/applications/me")).json()["application"]
    assert me["status"] == "convocado"
