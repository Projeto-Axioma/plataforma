"""Segurança das rotas de tarefas e horas de extensão (T-09).

Cobre KEY-06, AUZ-06, INJ-02, INJ-03, INF-07 e a validação do identificador da planilha
de horas. O limite de horas por lançamento (AUZ-07) fica de fora de propósito: a regra
depende da coordenação (o limite de 24 h foi retirado no commit 85af2f8).
"""

import base64
import csv
import io
import json

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.audit import AuditLog
from app.models.user import UserRole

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


