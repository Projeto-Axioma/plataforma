"""Espelho das inscrições em uma planilha restrita do Drive."""

import asyncio
import base64
import json
import re
import sqlite3
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import unquote
from uuid import UUID, uuid4

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    DocumentReviewStatus,
    EnrollmentDocType,
    EnrollmentDocument,
    GradeLevel,
    SchoolType,
)
from app.models.user import User, UserRole
from app.services import applications_sheets as svc
from tests.application_payload import register_and_apply
from tests.test_migracao_0011 import _alembic, _columns

SHEET_ID = "planilha-de-inscricoes-2027-1-teste"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=0"
SA_EMAIL = "conta-do-site@axioma-test.iam.gserviceaccount.com"
ROUTE = "/api/v1/admin/selection/sheets"
HEADERS = [header for header, _ in svc._COLUMNS]


# --- Apoio ----------------------------------------------------------------------------


class FakeGoogle:
    """Um Drive e um Sheets de mentira, com o suficiente para conferir o resultado final."""

    def __init__(self) -> None:
        self.permissions: list[dict[str, str]] = [{"type": "user"}, {"type": "group"}]
        # Título da aba -> tamanho da grade e células escritas.
        self.grids: dict[str, dict[str, int]] = {"Página1": {"rowCount": 1000, "columnCount": 26}}
        self.cells: dict[str, dict[tuple[int, int], object]] = {"Página1": {}}
        self.calls: list[tuple[str, str]] = []
        self.failure: int | None = None
        self.drive_status = 200

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = unquote(str(request.url))
        self.calls.append((request.method, url))
        body = json.loads(request.content) if request.content else {}
        if self.failure is not None:
            return httpx.Response(self.failure, json={"error": {"message": "falhou"}})
        assert SHEET_ID in url
        if request.url.host == "www.googleapis.com":
            return httpx.Response(self.drive_status, json={"permissions": self.permissions})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "sheets": [
                        {"properties": {"sheetId": i, "title": title, "gridProperties": grid}}
                        for i, (title, grid) in enumerate(self.grids.items())
                    ]
                },
            )
        if url.endswith(":batchUpdate"):
            for change in body["requests"]:
                self._change_tabs(change)
            return httpx.Response(200, json={})
        tab, cell_range = re.search(r"/values/'([^']+)'!([A-Z0-9:]+)", url).groups()
        if request.method == "PUT":
            assert "valueInputOption=RAW" in url
            for r, row in enumerate(body["values"], start=1):
                for c, value in enumerate(row, start=1):
                    assert r <= self.grids[tab]["rowCount"] and value is not None
                    self.cells[tab][(r, c)] = value
        else:
            assert url.endswith(":clear")
            first, last = (int(n) for n in re.findall(r"\d+", cell_range))
            assert last <= self.grids[tab]["rowCount"]
            for row_col in [k for k in self.cells[tab] if first <= k[0] <= last]:
                del self.cells[tab][row_col]
        return httpx.Response(200, json={})

    def _change_tabs(self, change: dict) -> None:
        if "addSheet" in change:
            properties = change["addSheet"]["properties"]
            self.grids[properties["title"]] = dict(properties["gridProperties"])
            self.cells[properties["title"]] = {}
            return
        grow = change["appendDimension"]
        grid = list(self.grids.values())[grow["sheetId"]]
        grid["rowCount" if grow["dimension"] == "ROWS" else "columnCount"] += grow["length"]

    @property
    def table(self) -> list[dict[str, object]]:
        """Linhas da aba de inscrições, como `{cabeçalho: valor}`."""
        cells = self.cells[svc.APPLICATIONS_TAB_NAME]
        rows = max((r for r, _ in cells), default=0)
        lines = [
            [cells.get((r, c), "") for c in range(1, len(HEADERS) + 1)] for r in range(1, rows + 1)
        ]
        assert lines[0] == HEADERS
        return [dict(zip(HEADERS, line, strict=True)) for line in lines[1:]]


@pytest.fixture
async def google(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncGenerator[FakeGoogle]:
    fake = FakeGoogle()
    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    original = svc._http_session

    async def fake_token(_settings: Settings, _scopes: object) -> tuple[str, str]:
        return "token", SA_EMAIL

    test_settings.google_service_account_json_b64 = base64.b64encode(
        json.dumps({"client_email": SA_EMAIL, "private_key": "FAKE"}).encode()
    ).decode()
    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(svc, "_http_session", lambda _c, timeout: original(mock_http, timeout))
    yield fake
    await mock_http.aclose()


async def _login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _link(client: AsyncClient) -> dict[str, object]:
    await _login(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"spreadsheet_id": SHEET_URL})
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _audit(factory: async_sessionmaker[AsyncSession], action: str) -> list[AuditLog]:
    async with factory() as session:
        rows = await session.execute(select(AuditLog).where(AuditLog.action == action))
        return list(rows.scalars().all())


# --- Tabela ---------------------------------------------------------------------------


def test_table_translates_answers_and_leaves_course_options_only_for_long_courses() -> None:
    algebra = Course(id=uuid4(), name="Álgebra", modality=CourseModality.EXTENSIVO)
    analise = Course(id=uuid4(), name="Análise", modality=CourseModality.EXTENSIVO)
    mini = Course(id=uuid4(), name="Minicursos", modality=CourseModality.MINICURSO)
    courses = {c.id: c for c in (algebra, analise, mini)}
    common = {
        "school_name": "Colégio Pedro II",
        "school_type": SchoolType.PUBLICA,
        "grade_level": GradeLevel.EM_1,
        "city": "Niterói",
        "neighborhood": "Fonseca",
        "available_saturdays": True,
        "is_returning_student": False,
        "status": ApplicationStatus.INSCRITO,
    }
    long_app = Application(
        **common,
        modality=CourseModality.EXTENSIVO,
        first_choice_course_id=algebra.id,
        second_choice_course_id=analise.id,
        wants_both_courses=True,
        # Faz 15 anos no dia da inscrição, que em Brasília ainda é 6 de janeiro.
        birth_date=date(2012, 1, 6),
        created_at=datetime(2027, 1, 7, 2, 30, tzinfo=UTC),
        achievements="=IMPORTXML(1)",
        guardian_name="Responsável",
        guardian_email="resp@exemplo.org",
    )
    old_mini = Application(
        **{**common, "city": None, "neighborhood": None, "available_saturdays": None},
        modality=CourseModality.MINICURSO,
        first_choice_course_id=mini.id,
        wants_both_courses=False,
        birth_date=date(2010, 5, 20),
        created_at=datetime(2027, 1, 8, 12, 0),
    )
    people = [
        User(full_name="Ana\x07 Lima", email="ana@exemplo.org"),
        User(full_name="Bruno", email="bruno@exemplo.org"),
    ]
    header, first, second = svc.build_applications_table(
        list(zip([long_app, old_mini], people, strict=True)), courses
    )
    assert header == HEADERS
    ana = dict(zip(header, first, strict=True))
    assert ana["Inscrição em"] == "06/01/2027 23:30"
    assert ana["Nome"] == "Ana  Lima"
    assert (ana["Modalidade"], ana["1ª opção"], ana["2ª opção"]) == (
        "Curso longo",
        "Álgebra",
        "Análise",
    )
    assert ana["Quer os dois ao mesmo tempo"] == "Sim"
    assert ana["Idade na inscrição"] == 15
    assert (ana["Município"], ana["Bairro"], ana["Pode vir aos sábados"]) == (
        "Niterói",
        "Fonseca",
        "Sim",
    )
    # Com RAW, o texto entra como foi digitado e não vira fórmula.
    assert ana["Conquistas"] == "=IMPORTXML(1)"
    assert ana["Situação"] == "Inscrito"

    outro = dict(zip(header, second, strict=True))
    assert outro["Modalidade"] == "Minicursos"
    for empty in ("1ª opção", "2ª opção", "Quer os dois ao mesmo tempo", "Bairro", "Conquistas"):
        assert outro[empty] == ""
    assert outro["Pode vir aos sábados"] == ""


# --- Vínculo --------------------------------------------------------------------------


async def test_only_the_coordination_sees_or_changes_the_link(
    client: AsyncClient, google: FakeGoogle
) -> None:
    async def statuses() -> set[int]:
        return {
            (await client.get(ROUTE)).status_code,
            (await client.patch(ROUTE, json={"spreadsheet_id": SHEET_URL})).status_code,
            (await client.post(f"{ROUTE}/push")).status_code,
        }

    assert await statuses() == {401}
    for role in (UserRole.PUBLICO, UserRole.ALUNO, UserRole.MEMBRO, UserRole.SUPERVISOR):
        await _login(client, role)
        assert await statuses() == {403}, role
    assert google.calls == []


async def test_linking_writes_everyone_and_unlinking_stops(
    client: AsyncClient,
    google: FakeGoogle,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.ADM)
    empty = (await client.get(ROUTE)).json()
    assert (empty["spreadsheet_url"], empty["last_synced_at"]) == (None, None)
    assert empty["service_account_email"] == SA_EMAIL
    # Sem vínculo, a inscrição não fala com o Google.
    await register_and_apply(client, "primeira@exemplo.org", achievements="Ouro na OBMEP")
    assert google.calls == []

    linked = await _link(client)
    assert linked["spreadsheet_url"] == f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit"
    assert linked["sharing_checked"] is True
    assert linked["applications_count"] == len(google.table) >= 1
    row = next(r for r in google.table if r["E-mail"] == "primeira@exemplo.org")
    assert row["Conquistas"] == "Ouro na OBMEP"
    assert google.grids[svc.APPLICATIONS_TAB_NAME]["frozenRowCount"] == 1

    audit = await _audit(db_session_factory, "selection.sheets_linked")
    assert "exemplo.org" not in json.dumps([row.metadata_json for row in audit])

    unlinked = await client.patch(ROUTE, json={"spreadsheet_id": None})
    assert unlinked.json()["spreadsheet_url"] is None
    google.calls.clear()
    await register_and_apply(client, "depois@exemplo.org")
    assert google.calls == []
    await _login(client, UserRole.ADM)
    assert (await client.post(f"{ROUTE}/push")).status_code == 400


@pytest.mark.parametrize("kind", ["anyone", "domain"])
async def test_open_spreadsheet_is_refused_and_not_linked(
    client: AsyncClient, google: FakeGoogle, kind: str
) -> None:
    google.permissions.append({"type": kind})
    await _login(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"spreadsheet_id": SHEET_URL})
    assert resp.status_code == 400
    assert "Restrito" in resp.json()["detail"]
    assert {method for method, _ in google.calls} == {"GET"}
    assert (await client.get(ROUTE)).json()["spreadsheet_url"] is None


async def test_unverifiable_sharing_is_reported(client: AsyncClient, google: FakeGoogle) -> None:
    google.drive_status = 403  # API do Drive desligada no projeto do Google
    linked = await _link(client)
    assert linked["sharing_checked"] is False
    assert svc.APPLICATIONS_TAB_NAME in google.grids


async def test_failed_first_push_does_not_link(client: AsyncClient, google: FakeGoogle) -> None:
    google.failure = 403
    await _login(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"spreadsheet_id": SHEET_URL})
    assert resp.status_code == 403
    assert SA_EMAIL in resp.json()["detail"]
    assert (await client.get(ROUTE)).json()["spreadsheet_url"] is None


@pytest.mark.parametrize("owner", ["hours", "grades"])
async def test_spreadsheet_used_by_hours_or_grades_is_refused(
    client: AsyncClient, google: FakeGoogle, db_session: AsyncSession, owner: str
) -> None:
    if owner == "hours":
        edition = (await db_session.execute(select(Edition))).scalars().one()
        edition.hours_sheets_spreadsheet_id = SHEET_ID
    else:
        course = (await db_session.execute(select(Course))).scalars().first()
        course.sheets_spreadsheet_id = SHEET_ID
    await db_session.commit()
    await _login(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"spreadsheet_id": SHEET_URL})
    assert resp.status_code == 400
    assert google.calls == []


@pytest.mark.parametrize("bad", ["curta", "a" * 20 + "?fields=x", "https://exemplo.org/planilha"])
async def test_malformed_spreadsheet_is_refused(
    client: AsyncClient, google: FakeGoogle, bad: str
) -> None:
    await _login(client, UserRole.ADM)
    assert (await client.patch(ROUTE, json={"spreadsheet_id": bad})).status_code == 422
    assert (await client.patch(ROUTE, json={})).status_code == 422
    assert google.calls == []


# --- Envio ----------------------------------------------------------------------------


async def test_new_applications_and_status_changes_reach_the_sheet(
    client: AsyncClient,
    google: FakeGoogle,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _link(client)
    created = await register_and_apply(client, "chegou@exemplo.org")

    def situation() -> object:
        return next(r for r in google.table if r["E-mail"] == "chegou@exemplo.org")["Situação"]

    assert situation() == "Inscrito"
    await _login(client, UserRole.ADM)
    resp = await client.patch(
        f"/api/v1/admin/selection/applications/{created['id']}", json={"status": "convocado"}
    )
    assert resp.status_code == 200, resp.text
    assert situation() == "Convocado"

    audit = await _audit(db_session_factory, "selection.sheets_auto_pushed")
    assert {row.channel for row in audit} == {"sync"}
    assert "exemplo.org" not in json.dumps([row.metadata_json for row in audit])


async def test_ranking_and_results_also_update_the_sheet(
    client: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    await _link(client)
    await register_and_apply(client, "sem.prova@exemplo.org")
    await _login(client, UserRole.ADM)
    edition = (await db_session.execute(select(Edition))).scalars().one()
    base = f"/api/v1/admin/selection/editions/{edition.id}"
    # Encerrar decide que há vaga para todos; a classificação convoca direto.
    assert (await client.patch(base, json={"registration_open": False})).status_code == 200
    assert (await client.post(f"{base}/run-ranking")).status_code == 200
    row = next(r for r in google.table if r["E-mail"] == "sem.prova@exemplo.org")
    assert row["Situação"] == "Convocado"

    google.calls.clear()
    assert (await client.post(f"{base}/results", json={"published": True})).status_code == 200
    assert any(method == "PUT" for method, _ in google.calls)


async def test_confirmed_enrollment_updates_the_sheet(
    client: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    created = await register_and_apply(client, "matricula@exemplo.org")
    application = await db_session.get_one(Application, UUID(str(created["id"])))
    application.status = ApplicationStatus.CONVOCADO
    for doc_type in EnrollmentDocType:
        db_session.add(
            EnrollmentDocument(
                application_id=application.id,
                doc_type=doc_type,
                storage_key=f"{doc_type}.pdf",
                original_filename="documento.pdf",
                content_type="application/pdf",
                size_bytes=1,
                review_status=DocumentReviewStatus.APROVADO,
            )
        )
    await db_session.commit()
    await _link(client)
    resp = await client.post(f"/api/v1/admin/enrollments/{application.id}/confirm")
    assert resp.status_code == 200, resp.text
    row = next(r for r in google.table if r["E-mail"] == "matricula@exemplo.org")
    assert row["Situação"] == "Matriculado"


async def test_google_failure_does_not_block_the_application(
    client: AsyncClient, google: FakeGoogle
) -> None:
    await _link(client)
    google.failure = 500
    created = await register_and_apply(client, "google.fora@exemplo.org")
    assert created["status"] == "inscrito"

    # O envio seguinte recupera quem ficou de fora.
    google.failure = None
    await _login(client, UserRole.ADM)
    assert (await client.post(f"{ROUTE}/push")).status_code == 200
    assert "google.fora@exemplo.org" in {row["E-mail"] for row in google.table}


async def test_tab_grows_and_drops_rows_that_no_longer_exist(
    client: AsyncClient, google: FakeGoogle, db_session: AsyncSession
) -> None:
    # Aba pequena, com linhas velhas embaixo e mais estreita que a tabela.
    google.grids[svc.APPLICATIONS_TAB_NAME] = {"rowCount": 2, "columnCount": 5}
    google.cells[svc.APPLICATIONS_TAB_NAME] = {}
    for n in range(3):
        await register_and_apply(client, f"linha{n}@exemplo.org")
    await _link(client)
    total = len(google.table)
    assert total >= 3
    grid = google.grids[svc.APPLICATIONS_TAB_NAME]
    assert grid == {"rowCount": total + 1, "columnCount": len(HEADERS)}

    gone = (
        await db_session.execute(
            select(Application).join(User).where(User.email == "linha1@exemplo.org")
        )
    ).scalar_one()
    await db_session.delete(gone)
    await db_session.commit()
    assert (await client.post(f"{ROUTE}/push")).status_code == 200
    assert len(google.table) == total - 1
    assert "linha1@exemplo.org" not in {row["E-mail"] for row in google.table}


async def test_burst_of_applications_becomes_few_pushes(
    client: AsyncClient,
    google: FakeGoogle,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    await _link(client)
    async with db_session_factory() as session:
        edition_id = (await session.execute(select(Edition.id))).scalar_one()
    google.calls.clear()
    await asyncio.gather(
        *(
            svc.run_applications_sync_in_background(
                db_session_factory, edition_id, test_settings, actor_id=None
            )
            for _ in range(8)
        )
    )
    assert 1 <= sum(method == "PUT" for method, _ in google.calls) <= 2
    # A fila não fica presa: outro pedido volta a enviar.
    google.calls.clear()
    await svc.run_applications_sync_in_background(
        db_session_factory, edition_id, test_settings, actor_id=None
    )
    assert sum(method == "PUT" for method, _ in google.calls) == 1


async def test_expired_token_is_renewed_once(
    client: AsyncClient, google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    issued: list[str] = []

    async def fake_token(_settings: Settings, _scopes: object) -> tuple[str, str]:
        issued.append(f"token-{len(issued) + 1}")
        return issued[-1], SA_EMAIL

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    await _link(client)
    assert issued == ["token-1"]
    google.failure = 401
    assert (await client.post(f"{ROUTE}/push")).status_code == 502
    assert issued == ["token-1", "token-2"]
    google.failure = None
    assert (await client.post(f"{ROUTE}/push")).status_code == 200


# --- Migração -------------------------------------------------------------------------


def test_migration_0014_only_adds_the_link_to_editions(tmp_path: Path) -> None:
    db_file = tmp_path / "migracao.db"
    new = {"applications_sheets_spreadsheet_id", "applications_last_synced_at"}
    _alembic(db_file, "upgrade", "0014_planilha_inscricoes")
    with sqlite3.connect(db_file) as conn:
        assert new <= _columns(conn, "editions")
    _alembic(db_file, "downgrade", "0013_perguntas_inscricao")
    with sqlite3.connect(db_file) as conn:
        assert new.isdisjoint(_columns(conn, "editions"))
    _alembic(db_file, "upgrade", "head")
