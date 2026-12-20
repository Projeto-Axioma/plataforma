"""Segurança das rotas de tarefas e horas de extensão (T-09).

Cobre KEY-06, AUZ-06, INJ-02, INJ-03, INF-07 e a validação do identificador da planilha
de horas. O limite de horas por lançamento (AUZ-07) fica de fora de propósito: a regra
depende da coordenação (o limite de 24 h foi retirado no commit 85af2f8).
"""

import base64
import csv
import io
import json

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.user import UserRole
from app.services import extension_hours_sheets as svc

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


async def _post_hours(client: AsyncClient, **overrides: object) -> dict:
    payload: dict = {
        "category": "aula",
        "hours": 1,
        "activity_date": "2027-03-10",
        "notes": "",
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/extension-hours", json=payload)
    assert resp.status_code == 201, resp.text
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


# --- INJ-02: CSV com todas as células entre aspas -----------------------------------


async def test_hours_csv_quotes_every_field(client: AsyncClient) -> None:
    await _login(client, UserRole.ADM)
    await _post_hours(client, notes="x;=1+1")
    await _post_hours(client, notes='diz "olá"; ok', activity_date="2027-03-11")
    await _post_hours(client, notes="=cmd|' /C calc'!A0", activity_date="2027-03-12")

    resp = await client.get("/api/v1/extension-hours/export.csv")
    assert resp.status_code == 200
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


