"""Segurança das rotas de tarefas e horas de extensão (T-09).

Cobre KEY-06, AUZ-06, AUZ-07 (só o limite de horas por dia), INJ-02, INJ-03, INF-07 e a
validação do identificador da planilha de horas.
"""

import asyncio
import base64
import csv
import io
import json
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.user import UserRole
from app.services import extension_hours_sheets as svc
from app.services.seed import ensure_initial_data
from tests.sql_locks import capture_selects

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789_-aBcD"  # 44 caracteres, como os reais
SA_EMAIL = "axioma-sheets@axioma-test.iam.gserviceaccount.com"


async def _login(client: AsyncClient, role: UserRole) -> dict:
    client.cookies.clear()
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _api_key(client: AsyncClient, role: UserRole) -> str:
    """Cria uma chave de leitura e escrita para o perfil e devolve o valor em claro."""
    await _login(client, role)
    resp = await client.post(
        "/api/v1/api-keys",
        json={"name": f"Chave {role.value}", "scope": "read_write", "expires_in_days": 30},
    )
    assert resp.status_code == 201, resp.text
    client.cookies.clear()
    return resp.json()["plain_key"]


def _fake_sa_b64() -> str:
    payload = {
        "type": "service_account",
        "project_id": "axioma-test",
        "private_key_id": "key-1",
        "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----\n",
        "client_email": SA_EMAIL,
        "client_id": "1234567890",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    return base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")


async def _post_hours(client: AsyncClient, expected: int = 201, **overrides: object) -> dict:
    payload: dict = {
        "category": "aula",
        "hours": 1,
        "activity_date": "2027-03-10",
        "notes": "",
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/extension-hours", json=payload)
    assert resp.status_code == expected, resp.text
    return resp.json()


async def _audit(
    factory: async_sessionmaker[AsyncSession], action: str
) -> list[AuditLog]:
    async with factory() as session:
        rows = await session.execute(
            select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.created_at)
        )
        return list(rows.scalars().all())


# --- KEY-06: MEMBRO vê só as próprias horas ---------------------------------------


async def test_member_sees_only_own_hours_in_list_and_summary(client: AsyncClient) -> None:
    membro = await _login(client, UserRole.MEMBRO)
    adm = await _login(client, UserRole.ADM)
    await _post_hours(client, hours=2, notes="horas do ADM")
    await _post_hours(client, hours=3, notes="mais horas do ADM")
    await _post_hours(client, member_id=membro["id"], hours=0.5, notes="horas do membro")

    # ADM e SUPERVISOR continuam vendo a equipe inteira
    for role in (UserRole.ADM, UserRole.SUPERVISOR):
        await _login(client, role)
        listing = (await client.get("/api/v1/extension-hours")).json()
        assert listing["total"] == 3
        assert listing["total_hours"] == 5.5
        summary = (await client.get("/api/v1/extension-hours/summary")).json()
        assert summary["entries_count"] == 3
        assert {item["member_id"] for item in summary["by_member"]} == {
            adm["id"],
            membro["id"],
        }

    await _login(client, UserRole.MEMBRO)
    listing = (await client.get("/api/v1/extension-hours")).json()
    assert listing["total"] == 1
    assert listing["total_hours"] == 0.5
    assert [item["member_id"] for item in listing["items"]] == [membro["id"]]
    assert "horas do ADM" not in json.dumps(listing)

    # Pedir o filtro de outra pessoa não amplia a visão (mesma regra do CSV)
    other = (await client.get("/api/v1/extension-hours", params={"member_id": adm["id"]})).json()
    assert other["total"] == 1
    assert other["items"][0]["member_id"] == membro["id"]

    summary = (await client.get("/api/v1/extension-hours/summary")).json()
    assert summary["total_hours"] == 0.5
    assert summary["entries_count"] == 1
    assert [item["member_id"] for item in summary["by_member"]] == [membro["id"]]
    assert adm["full_name"] not in json.dumps(summary)

    all_editions = (
        await client.get("/api/v1/extension-hours/summary", params={"all_editions": "true"})
    ).json()
    assert all_editions["entries_count"] == 1
    assert [item["member_id"] for item in all_editions["by_member"]] == [membro["id"]]


# --- KEY-06: sem e-mail no canal MCP ------------------------------------------------


async def test_mcp_channel_hides_emails_but_web_keeps_them(client: AsyncClient) -> None:
    membro = await _login(client, UserRole.MEMBRO)
    adm = await _login(client, UserRole.ADM)
    member_key = await _api_key(client, UserRole.MEMBRO)
    adm_key = await _api_key(client, UserRole.ADM)
    member_headers = {"X-API-Key": member_key}
    adm_headers = {"X-API-Key": adm_key}

    created_task = await client.post(
        "/api/v1/tasks",
        headers=member_headers,
        json={
            "title": "Tarefa pelo agente",
            "category": "acompanhamento",
            "assignee_ids": [membro["id"], adm["id"]],
        },
    )
    assert created_task.status_code == 201, created_task.text
    task_id = created_task.json()["id"]
    created_hour = await client.post(
        "/api/v1/extension-hours",
        headers=member_headers,
        json={"category": "aula", "hours": 1.5, "activity_date": "2027-03-10"},
    )
    assert created_hour.status_code == 201, created_hour.text

    responses = {
        "POST /tasks": created_task,
        "PATCH /tasks": await client.patch(
            f"/api/v1/tasks/{task_id}", headers=member_headers, json={"priority": "alta"}
        ),
        "GET /tasks": await client.get("/api/v1/tasks", headers=member_headers),
        "POST /extension-hours": created_hour,
        "GET /extension-hours": await client.get(
            "/api/v1/extension-hours", headers=member_headers
        ),
        "GET /summary (membro)": await client.get(
            "/api/v1/extension-hours/summary", headers=member_headers
        ),
        "GET /summary (adm)": await client.get(
            "/api/v1/extension-hours/summary", headers=adm_headers
        ),
    }
    for label, response in responses.items():
        assert response.status_code == 200 or response.status_code == 201, (label, response.text)
        assert membro["email"] not in response.text, label
        assert adm["email"] not in response.text, label
        assert '"email"' not in response.text, label
        assert '"member_email"' not in response.text, label

    # O nome continua nas respostas (a regra só retira o e-mail)
    task_item = responses["GET /tasks"].json()["items"][0]
    assert {member["full_name"] for member in task_item["assignees"]} == {
        membro["full_name"],
        adm["full_name"],
    }
    assert responses["GET /extension-hours"].json()["items"][0]["member_name"] == (
        membro["full_name"]
    )

    # Pelo site (sessão), os e-mails continuam chegando como antes
    await _login(client, UserRole.ADM)
    web_tasks = (await client.get("/api/v1/tasks")).json()
    assert {member["email"] for member in web_tasks["items"][0]["assignees"]} == {
        membro["email"],
        adm["email"],
    }
    web_hours = (await client.get("/api/v1/extension-hours")).json()
    assert web_hours["items"][0]["member_email"] == membro["email"]
    web_summary = (await client.get("/api/v1/extension-hours/summary")).json()
    assert web_summary["by_member"][0]["email"] == membro["email"]
    created_web = await client.post(
        "/api/v1/tasks",
        json={"title": "Tarefa pelo site", "category": "acompanhamento"},
    )
    assert created_web.status_code == 201
    web_members = (await client.get("/api/v1/tasks/members")).json()
    assert all("email" in member for member in web_members)


# --- AUZ-06: auditoria da edição de tarefa com o valor anterior --------------------


async def test_task_edit_audit_records_previous_values_truncated(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    membro = await _login(client, UserRole.MEMBRO)
    adm = await _login(client, UserRole.ADM)
    original_description = "Descrição longa. " * 60
    created = (
        await client.post(
            "/api/v1/tasks",
            json={
                "title": "Título original",
                "description": original_description,
                "category": "aulas_ementas",
                "assignee_ids": [adm["id"]],
                "due_date": "2027-05-01",
            },
        )
    ).json()

    # Outro integrante edita a tarefa: continua permitido, mas agora deixa rastro
    await _login(client, UserRole.MEMBRO)
    edited = await client.patch(
        f"/api/v1/tasks/{created['id']}",
        json={
            "title": "Título novo",
            "description": "Descrição nova",
            "status": "em_andamento",
            "due_date": "2027-06-01",
            "assignee_ids": [membro["id"]],
        },
    )
    assert edited.status_code == 200, edited.text

    entries = await _audit(db_session_factory, "tarefas.atualizada")
    assert len(entries) == 1
    meta = entries[0].metadata_json
    assert entries[0].actor_id is not None
    assert set(meta["campos"]) == {"title", "description", "status", "due_date", "assignees"}
    previous = meta["anteriores"]
    assert previous["title"] == "Título original"
    assert previous["status"] == "a_fazer"
    assert previous["due_date"] == "2027-05-01"
    assert previous["assignees"] == [adm["id"]]
    # O texto longo é truncado: a trilha não vira cópia da descrição
    assert previous["description"].startswith("Descrição longa.")
    assert len(previous["description"]) < len(original_description)
    assert len(previous["description"]) <= 121
    assert previous["description"].endswith("…")

    # Sem mudança real, não há registro novo
    await client.patch(f"/api/v1/tasks/{created['id']}", json={"title": "Título novo"})
    assert len(await _audit(db_session_factory, "tarefas.atualizada")) == 1


async def test_task_edit_audit_truncates_long_titles_and_urls(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.ADM)
    long_title = "T" * 170
    long_url = "https://exemplo.org/" + "a" * 400
    created = (
        await client.post(
            "/api/v1/tasks",
            json={"title": long_title, "category": "tech_plataforma", "external_url": long_url},
        )
    ).json()
    resp = await client.patch(
        f"/api/v1/tasks/{created['id']}",
        json={"title": "Curto", "external_url": "https://exemplo.org/novo"},
    )
    assert resp.status_code == 200, resp.text
    previous = (await _audit(db_session_factory, "tarefas.atualizada"))[0].metadata_json[
        "anteriores"
    ]
    assert len(previous["title"]) <= 121
    assert len(previous["external_url"]) <= 121


# --- AUZ-07: no máximo 12 horas por pessoa por dia ----------------------------------


async def test_daily_limit_adds_up_everything_logged_on_the_date(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    membro = await _login(client, UserRole.MEMBRO)
    refused = await _post_hours(client, 400, hours=250)
    assert refused["detail"] == (
        "O limite é de 12 horas de extensão por dia. "
        "Se o trabalho tomou vários dias, registre cada um na sua data."
    )
    first = await _post_hours(client, hours=10.5)

    # O dia é um só, mesmo que o registro vá para outra edição.
    other_edition = Edition(code="2027.2", title="Ciclo 2027.2", status="planejamento")
    db_session.add(other_edition)
    await db_session.commit()
    refused = await _post_hours(client, 400, hours=1.75, edition_id=str(other_edition.id))
    assert refused["detail"] == (
        "O limite é de 12 horas de extensão por dia. "
        "Em 10/03/2027 já há 10,5 h registradas (espaço para mais 1,5 h)."
    )
    await _post_hours(client, hours=1.5, edition_id=str(other_edition.id))
    refused = await _post_hours(client, 400, hours=0.25)
    assert refused["detail"].endswith("Em 10/03/2027 já há 12 h registradas.")

    # Outra data e outra pessoa têm o próprio limite.
    await _post_hours(client, hours=12, activity_date="2027-03-11")
    await _login(client, UserRole.ADM)
    await _post_hours(client, hours=12)
    # O ADM que registra por alguém segue o limite dessa pessoa.
    await _post_hours(client, 400, hours=1, member_id=membro["id"])
    assert (await client.delete(f"/api/v1/extension-hours/{first['id']}")).status_code == 204
    await _post_hours(client, hours=10.5, member_id=membro["id"])


async def test_daily_limit_locks_the_member_before_adding_up(client: AsyncClient) -> None:
    """Sem a trava, dois registros enviados juntos passariam os dois do limite."""
    await _login(client, UserRole.MEMBRO)
    with capture_selects() as captured:
        await _post_hours(client)
    lock = next(sql for sql in captured if "FROM users" in sql and "FOR NO KEY UPDATE" in sql)
    total = next(sql for sql in captured if "sum(extension_hours.hours)" in sql)
    assert captured.index(lock) < captured.index(total)


async def test_daily_limit_applies_to_the_mcp_key(client: AsyncClient) -> None:
    headers = {"Authorization": f"Bearer {await _api_key(client, UserRole.MEMBRO)}"}
    entry = {"category": "aula", "activity_date": "2027-03-10"}
    url = "/api/v1/extension-hours"
    refused = await client.post(url, json={**entry, "hours": 250}, headers=headers)
    assert refused.status_code == 400
    accepted = await client.post(url, json={**entry, "hours": 10}, headers=headers)
    assert accepted.status_code == 201
    refused = await client.post(url, json={**entry, "hours": 2.5}, headers=headers)
    assert refused.json()["detail"].endswith("já há 10 h registradas (espaço para mais 2 h).")


# --- INJ-02: CSV com todas as células entre aspas -----------------------------------


async def test_hours_csv_quotes_every_field(client: AsyncClient) -> None:
    await _login(client, UserRole.ADM)
    await _post_hours(client, notes="x;=1+1")
    await _post_hours(client, notes='diz "olá"; ok', activity_date="2027-03-11")
    await _post_hours(client, notes="=cmd|' /C calc'!A0", activity_date="2027-03-12")

    resp = await client.get("/api/v1/extension-hours/export.csv")
    assert resp.status_code == 200
    # Nomes e e-mails da equipe: o navegador e proxies não guardam o arquivo.
    assert resp.headers["cache-control"] == "private, no-store"
    raw = resp.content.decode("utf-8-sig")
    lines = [line for line in raw.splitlines() if line]
    assert len(lines) == 4
    for line in lines:
        assert line.startswith('"') and line.endswith('"'), line
    # O ponto e vírgula fica dentro de um campo entre aspas: o Excel em português não o parte
    assert '"x;=1+1"' in raw
    rows = list(csv.reader(io.StringIO(raw)))
    assert all(len(row) == 9 for row in rows)
    notes = {row[8] for row in rows[1:]}
    assert "x;=1+1" in notes
    assert 'diz "olá"; ok' in notes
    # A neutralização de fórmulas continua valendo
    assert "'=cmd|' /C calc'!A0" in notes


# --- Identificador da planilha de horas ---------------------------------------------


@pytest.mark.parametrize(
    "bad_value",
    [
        "abc",
        "a" * 19,
        "a" * 101,
        "id com espaco " + "a" * 20,
        "../../" + "a" * 20,
        "a" * 20 + "/../b",
        "a" * 20 + "?fields=x",
        "a" * 20 + "#gid=0",
        "https://docs.google.com/spreadsheets/d/curta/edit",
        "https://exemplo.org/planilha",
    ],
)
async def test_hours_sheet_id_rejects_malformed_values(
    client: AsyncClient, bad_value: str
) -> None:
    await _login(client, UserRole.ADM)
    resp = await client.patch(
        "/api/v1/extension-hours/sheets", json={"spreadsheet_id": bad_value}
    )
    assert resp.status_code == 422, resp.text
    status_resp = await client.get("/api/v1/extension-hours/sheets")
    assert status_resp.json()["spreadsheet_id"] is None


async def test_hours_sheet_id_accepts_real_ids_urls_and_clearing(
    client: AsyncClient,
) -> None:
    await _login(client, UserRole.ADM)
    plain = await client.patch("/api/v1/extension-hours/sheets", json={"spreadsheet_id": SHEET_ID})
    assert plain.status_code == 200, plain.text
    assert plain.json()["spreadsheet_id"] == SHEET_ID

    from_url = await client.patch(
        "/api/v1/extension-hours/sheets",
        json={"spreadsheet_id": f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=0"},
    )
    assert from_url.status_code == 200, from_url.text
    assert from_url.json()["spreadsheet_id"] == SHEET_ID

    # Enviar só a aba não mexe no identificador; vazio ou nulo desvincula a planilha
    tab_only = await client.patch("/api/v1/extension-hours/sheets", json={"tab_name": "Equipe"})
    assert tab_only.json()["spreadsheet_id"] == SHEET_ID
    for empty in (None, "", "   "):
        cleared = await client.patch(
            "/api/v1/extension-hours/sheets", json={"spreadsheet_id": empty}
        )
        assert cleared.status_code == 200, cleared.text
        assert cleared.json()["spreadsheet_id"] is None
        await client.patch("/api/v1/extension-hours/sheets", json={"spreadsheet_id": SHEET_ID})


async def test_push_refuses_legacy_invalid_sheet_id_without_calling_google(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_settings.google_service_account_json_b64 = _fake_sa_b64()
    calls: list[str] = []

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        calls.append("token")
        return "token", SA_EMAIL

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    await _login(client, UserRole.ADM)
    async with db_session_factory() as session:
        edition = (await session.execute(select(Edition))).scalars().first()
        assert edition is not None
        # Valor salvo antes da validação existir
        edition.hours_sheets_spreadsheet_id = "abc/../../outra-coisa"
        await session.commit()

    resp = await client.post("/api/v1/extension-hours/sheets/push")
    assert resp.status_code == 400, resp.text
    assert "planilha" in resp.json()["detail"].lower()
    assert calls == []


# --- INJ-03: paginação nas listagens --------------------------------------------------


async def test_task_listing_keeps_order_and_paginates(client: AsyncClient) -> None:
    adm = await _login(client, UserRole.ADM)

    async def add(title: str, **extra: object) -> str:
        resp = await client.post(
            "/api/v1/tasks", json={"title": title, "category": "aulas_ementas", **extra}
        )
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    await add("Tarefa A", due_date="2027-05-01", priority="media", assignee_ids=[adm["id"]])
    await add("Tarefa B", due_date="2027-04-01", priority="baixa")
    await add("Tarefa C", due_date="2027-04-01", priority="alta", assignee_ids=[adm["id"]])
    await add("Tarefa D", due_date="2027-01-01", priority="alta", status="concluido")
    await add("Tarefa E", priority="alta")
    await add("Tarefa F", priority="media", status="em_andamento")

    everything = (await client.get("/api/v1/tasks")).json()
    # Abertas por prazo (sem prazo por último) e prioridade; concluídas no fim
    expected = [f"Tarefa {letter}" for letter in "CBAEFD"]
    assert [item["title"] for item in everything["items"]] == expected
    assert everything["total"] == 6

    collected: list[str] = []
    for offset in range(0, 6, 4):
        page = (await client.get("/api/v1/tasks", params={"limit": 4, "offset": offset})).json()
        assert page["total"] == 6
        collected.extend(item["title"] for item in page["items"])
    assert collected == expected

    first = (await client.get("/api/v1/tasks", params={"limit": 2})).json()
    assert first["total"] == 6
    assert [item["title"] for item in first["items"]] == ["Tarefa C", "Tarefa B"]
    beyond = (await client.get("/api/v1/tasks", params={"offset": 50})).json()
    assert beyond == {"total": 6, "items": []}

    # Os filtros valem antes da paginação
    mine = (
        await client.get("/api/v1/tasks", params={"only_mine": "true", "limit": 1, "offset": 1})
    ).json()
    assert mine["total"] == 2
    assert [item["title"] for item in mine["items"]] == ["Tarefa A"]
    open_only = (
        await client.get("/api/v1/tasks", params={"include_completed": "false"})
    ).json()
    assert open_only["total"] == 5

    for bad in ({"limit": 0}, {"limit": 1001}, {"offset": -1}):
        assert (await client.get("/api/v1/tasks", params=bad)).status_code == 422


async def test_hours_listing_paginates_with_full_totals(client: AsyncClient) -> None:
    await _login(client, UserRole.ADM)
    for day in range(1, 6):
        await _post_hours(client, hours=day, activity_date=f"2027-03-{day:02d}", notes=f"d{day}")

    full = (await client.get("/api/v1/extension-hours")).json()
    assert full["total"] == 5
    assert full["total_hours"] == 15.0
    assert [item["notes"] for item in full["items"]] == ["d5", "d4", "d3", "d2", "d1"]

    page = (await client.get("/api/v1/extension-hours", params={"limit": 2, "offset": 1})).json()
    assert page["total"] == 5
    # O total de horas cobre o filtro inteiro, não só a página
    assert page["total_hours"] == 15.0
    assert [item["notes"] for item in page["items"]] == ["d4", "d3"]

    filtered = (
        await client.get(
            "/api/v1/extension-hours",
            params={"date_from": "2027-03-03", "limit": 1},
        )
    ).json()
    assert filtered["total"] == 3
    assert filtered["total_hours"] == 12.0
    assert [item["notes"] for item in filtered["items"]] == ["d5"]

    for bad in ({"limit": 0}, {"limit": 1001}, {"offset": -1}):
        assert (await client.get("/api/v1/extension-hours", params=bad)).status_code == 422


@pytest.fixture(autouse=True)
def _reset_sheets_state() -> None:
    svc.reset_sheets_runtime_state()


# --- INF-07: espelhamento no Sheets fora da requisição -----------------------------


class _Recorder:
    """Envolve o app ASGI e anota o momento em que a resposta termina de ser enviada."""

    def __init__(self, app: Callable, events: list[str]) -> None:
        self.app = app
        self.events = events

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        async def send_wrapper(message: dict) -> None:
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                self.events.append("response_sent")

        await self.app(scope, receive, send_wrapper)


@pytest.fixture
async def mirror_client(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncGenerator[tuple[AsyncClient, list[str]]]:
    events: list[str] = []
    test_settings.google_service_account_json_b64 = _fake_sa_b64()

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        events.append("token")
        return "fake-token", SA_EMAIL

    def handler(request: httpx.Request) -> httpx.Response:
        events.append(f"google {request.method}")
        if request.method == "GET":
            return httpx.Response(
                200, json={"sheets": [{"properties": {"title": "Página1"}}, {"properties": {
                    "title": "Resumo"}}]}
            )
        return httpx.Response(200, json={})

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    original = svc._http_session
    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(svc, "_http_session", lambda _c, timeout: original(mock_http, timeout))

    app = create_app(settings_override=test_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with db_session_factory() as session:
        await ensure_initial_data(session, test_settings)

    transport = ASGITransport(app=_Recorder(app, events))
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client, events
    await mock_http.aclose()


@pytest.mark.parametrize("operation", ["create", "delete"])
async def test_mirror_runs_after_the_response_is_sent(
    mirror_client: tuple[AsyncClient, list[str]],
    db_session_factory: async_sessionmaker[AsyncSession],
    operation: str,
) -> None:
    client, events = mirror_client
    await _login(client, UserRole.ADM)
    configured = await client.patch(
        "/api/v1/extension-hours/sheets", json={"spreadsheet_id": SHEET_ID}
    )
    assert configured.status_code == 200, configured.text
    entry = await _post_hours(client, notes="primeira")
    events.clear()

    if operation == "create":
        resp = await client.post(
            "/api/v1/extension-hours",
            json={"category": "aula", "hours": 2, "activity_date": "2027-04-10"},
        )
        assert resp.status_code == 201, resp.text
    else:
        resp = await client.delete(f"/api/v1/extension-hours/{entry['id']}")
        assert resp.status_code == 204, resp.text

    assert "response_sent" in events
    google_events = [index for index, name in enumerate(events) if name.startswith("google")]
    assert google_events, events
    # Nenhuma chamada ao Google acontece antes de a resposta terminar
    assert events.index("response_sent") < google_events[0], events

    audit = await _audit(db_session_factory, "extension_hours.sheets_auto_pushed")
    assert len(audit) >= 1
    assert audit[-1].channel == "sync"


async def test_mirror_is_skipped_when_sheet_is_not_linked(
    mirror_client: tuple[AsyncClient, list[str]],
) -> None:
    client, events = mirror_client
    await _login(client, UserRole.ADM)
    await _post_hours(client)
    assert not [name for name in events if name.startswith("google") or name == "token"]


async def _seed_entries(
    factory: async_sessionmaker[AsyncSession], client: AsyncClient, count: int
) -> Edition:
    await _login(client, UserRole.ADM)
    for index in range(count):
        await _post_hours(client, notes=f"lançamento {index}", activity_date="2027-03-10")
    async with factory() as session:
        edition = (await session.execute(select(Edition))).scalars().first()
        assert edition is not None
        edition.hours_sheets_spreadsheet_id = SHEET_ID
        await session.commit()
        return edition


async def test_burst_of_writes_collapses_into_few_syncs(
    mirror_client: tuple[AsyncClient, list[str]],
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    client, events = mirror_client
    edition = await _seed_entries(db_session_factory, client, 6)
    events.clear()

    await asyncio.gather(
        *(
            svc.run_auto_sync_in_background(
                db_session_factory, edition.id, test_settings, actor_id=None
            )
            for _ in range(6)
        )
    )

    # Cada espelhamento limpa e reescreve duas abas (4 chamadas POST/PUT de valores)
    pushes = events.count("google PUT") // 2
    assert 1 <= pushes <= 2, events
    audit = await _audit(db_session_factory, "extension_hours.sheets_auto_pushed")
    assert len(audit) == pushes
    # A última passada enxergou os seis lançamentos
    assert audit[-1].metadata_json["entries_count"] == 6

    # Depois de terminar, a trava é liberada: uma nova rodada funciona
    events.clear()
    await svc.run_auto_sync_in_background(
        db_session_factory, edition.id, test_settings, actor_id=None
    )
    assert events.count("google PUT") == 2


async def test_background_sync_never_raises(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import uuid

    # Edição inexistente: não levanta nem deixa a trava presa
    await svc.run_auto_sync_in_background(
        db_session_factory, uuid.uuid4(), test_settings, actor_id=None
    )

    def broken_factory() -> None:
        raise RuntimeError("banco indisponível")

    edition_id = uuid.uuid4()
    await svc.run_auto_sync_in_background(
        broken_factory,  # type: ignore[arg-type]
        edition_id,
        test_settings,
        actor_id=None,
    )
    # A trava foi liberada mesmo com falha: a próxima chamada executa de novo
    seen: list[int] = []

    def counting_factory() -> None:
        seen.append(1)
        raise RuntimeError("ainda indisponível")

    await svc.run_auto_sync_in_background(
        counting_factory,  # type: ignore[arg-type]
        edition_id,
        test_settings,
        actor_id=None,
    )
    assert seen == [1]


async def test_token_is_reused_and_dropped_after_a_google_failure(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_settings.google_service_account_json_b64 = _fake_sa_b64()
    token_calls: list[str] = []
    failing = {"on": False}

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        token_calls.append("token")
        return f"token-{len(token_calls)}", SA_EMAIL

    def handler(request: httpx.Request) -> httpx.Response:
        if failing["on"]:
            return httpx.Response(401, json={"error": {"message": "expirado"}})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "sheets": [
                        {"properties": {"title": "Página1"}},
                        {"properties": {"title": "Resumo"}},
                    ]
                },
            )
        return httpx.Response(200, json={})

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    original = svc._http_session
    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(svc, "_http_session", lambda _c, timeout: original(mock_http, timeout))

    await _seed_entries(db_session_factory, client, 1)
    await _login(client, UserRole.ADM)

    for _ in range(3):
        assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code == 200
    # Três envios, uma só autenticação na conta de serviço
    assert token_calls == ["token"]

    # 401 do Google: o token guardado é descartado e o envio é refeito uma vez com um token
    # novo (segunda autenticação); como o Google segue recusando, o envio falha e o token
    # novo também é descartado, então o próximo envio pede outro (terceira autenticação).
    failing["on"] = True
    assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code >= 400
    assert token_calls == ["token", "token"]
    failing["on"] = False
    assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code == 200
    assert token_calls == ["token", "token", "token"]

    # Trocar a credencial invalida o token guardado
    test_settings.google_service_account_json_b64 = base64.b64encode(
        json.dumps(
            {
                "type": "service_account",
                "client_email": "outra@axioma-test.iam.gserviceaccount.com",
                "private_key": "x",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        ).encode()
    ).decode()
    assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code == 200
    assert len(token_calls) == 4
    await mock_http.aclose()


async def test_pushes_for_the_same_edition_do_not_overlap(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_settings.google_service_account_json_b64 = _fake_sa_b64()
    state = {"active": 0, "max_active": 0}

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        return "token", SA_EMAIL

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "sheets": [
                        {"properties": {"title": "Página1"}},
                        {"properties": {"title": "Resumo"}},
                    ]
                },
            )
        return httpx.Response(200, json={})

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    @asynccontextmanager
    async def slow_session(_client: object, _timeout: float) -> AsyncGenerator[httpx.AsyncClient]:
        state["active"] += 1
        state["max_active"] = max(state["max_active"], state["active"])
        try:
            await asyncio.sleep(0.05)
            yield mock_http
        finally:
            state["active"] -= 1

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(svc, "_http_session", slow_session)

    edition = await _seed_entries(db_session_factory, client, 2)

    async def one_push() -> None:
        async with db_session_factory() as session:
            fresh = await session.get(Edition, edition.id)
            assert fresh is not None
            await svc.push_extension_hours_to_google_sheets(session, fresh, test_settings)

    await asyncio.gather(one_push(), one_push(), one_push())
    assert state["max_active"] == 1
    await mock_http.aclose()



# --- Token do Google: 401 refaz o envio uma vez; outros erros não descartam o token ----


def _sheets_handler(
    seen: list[str], respond: Callable[[str, httpx.Request], httpx.Response | None]
) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers["authorization"]
        seen.append(auth)
        custom = respond(auth, request)
        if custom is not None:
            return custom
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "sheets": [
                        {"properties": {"title": "Página1"}},
                        {"properties": {"title": "Resumo"}},
                    ]
                },
            )
        return httpx.Response(200, json={})

    return handler


async def _push_with(
    factory: async_sessionmaker[AsyncSession],
    edition: Edition,
    settings: Settings,
    handler: Callable[[httpx.Request], httpx.Response],
) -> object:
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as mock_http:
        async with factory() as session:
            fresh = await session.get(Edition, edition.id)
            assert fresh is not None
            return await svc.push_extension_hours_to_google_sheets(
                session, fresh, settings, client=mock_http
            )


async def test_push_retries_once_with_a_new_token_after_a_google_401(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issued: list[str] = []
    tokens = iter(["token-vencido", "token-novo"])

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        token = next(tokens)
        issued.append(token)
        return token, SA_EMAIL

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    edition = await _seed_entries(db_session_factory, client, 1)
    seen: list[str] = []

    def respond(auth: str, _request: httpx.Request) -> httpx.Response | None:
        if auth == "Bearer token-vencido":
            return httpx.Response(401, json={"error": {"message": "Invalid Credentials"}})
        return None

    result = await _push_with(
        db_session_factory, edition, test_settings, _sheets_handler(seen, respond)
    )

    assert result.entries_count == 1  # type: ignore[attr-defined]
    assert issued == ["token-vencido", "token-novo"]
    assert seen[0] == "Bearer token-vencido"
    assert seen[1:] and set(seen[1:]) == {"Bearer token-novo"}
    # O token novo fica no cache para os próximos envios.
    assert [cached.token for cached in svc._token_cache.values()] == ["token-novo"]


async def test_push_gives_up_after_a_second_google_401(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issued: list[str] = []

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        issued.append("token")
        return f"token-{len(issued)}", SA_EMAIL

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    edition = await _seed_entries(db_session_factory, client, 1)

    def respond(_auth: str, _request: httpx.Request) -> httpx.Response | None:
        return httpx.Response(401, json={})

    with pytest.raises(HTTPException) as caught:
        await _push_with(
            db_session_factory, edition, test_settings, _sheets_handler([], respond)
        )
    assert caught.value.status_code == 502
    # Uma tentativa a mais com token novo e nada além disso.
    assert len(issued) == 2
    assert svc._token_cache == {}


@pytest.mark.parametrize("google_status", [400, 403, 404, 500])
async def test_push_keeps_the_cached_token_on_non_auth_errors(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    google_status: int,
) -> None:
    issued: list[str] = []

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        issued.append("token")
        return "token-valido", SA_EMAIL

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    edition = await _seed_entries(db_session_factory, client, 1)

    def refuse(_auth: str, _request: httpx.Request) -> httpx.Response | None:
        return httpx.Response(google_status, json={"error": {"message": "x"}})

    with pytest.raises(HTTPException) as caught:
        await _push_with(
            db_session_factory, edition, test_settings, _sheets_handler([], refuse)
        )
    assert caught.value.status_code != 401
    assert len(issued) == 1
    assert [cached.token for cached in svc._token_cache.values()] == ["token-valido"]

    # Uma edição com erro de permissão não faz as outras pedirem token de novo.
    await _push_with(
        db_session_factory,
        edition,
        test_settings,
        _sheets_handler([], lambda _a, _r: None),
    )
    assert len(issued) == 1
