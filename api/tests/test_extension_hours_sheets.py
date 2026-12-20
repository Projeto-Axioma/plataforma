import base64
import json
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.operations import ExtensionActivityCategory, ExtensionHourLog
from app.models.user import AuthProvider, User, UserRole
from app.services.extension_hours_sheets import (
    build_extension_hours_columns_table,
    build_extension_hours_summary_table,
    col_letter,
)


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _fake_sa_b64() -> str:
    payload = {
        "type": "service_account",
        "project_id": "axioma-test",
        "private_key_id": "key-1",
        "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----\n",
        "client_email": "axioma-sheets@axioma-test.iam.gserviceaccount.com",
        "client_id": "1234567890",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    return base64.b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")


def test_col_letter_conversion() -> None:
    assert col_letter(1) == "A"
    assert col_letter(26) == "Z"
    assert col_letter(27) == "AA"
    assert col_letter(28) == "AB"
    assert col_letter(52) == "AZ"
    assert col_letter(53) == "BA"


def test_build_extension_hours_tables_layout_and_formulas() -> None:
    edition = Edition(code="2027.1", title="Ciclo 2027.1")
    user_b = User(
        id=uuid.uuid4(),
        email="bruno@impatech.edu.br",
        full_name="Bruno Lima",
        password_hash="x",
        role=UserRole.MEMBRO,
        auth_provider=AuthProvider.GOOGLE,
        is_active=False,
    )
    user_a = User(
        id=uuid.uuid4(),
        email="ana@impatech.edu.br",
        full_name="Ana Clara",
        password_hash="x",
        role=UserRole.MEMBRO,
        auth_provider=AuthProvider.GOOGLE,
        is_active=True,
    )
    entries = [
        ExtensionHourLog(
            id=uuid.uuid4(),
            edition=edition,
            edition_id=edition.id,
            member=user_b,
            member_id=user_b.id,
            task=None,
            category=ExtensionActivityCategory.AULA,
            hours=Decimal("4.00"),
            activity_date=date(2027, 4, 3),
            notes="Aula 1 de Álgebra",
            created_at=datetime(2027, 4, 3, 12, 0, tzinfo=UTC),
        ),
        ExtensionHourLog(
            id=uuid.uuid4(),
            edition=edition,
            edition_id=edition.id,
            member=user_a,
            member_id=user_a.id,
            task=None,
            category=ExtensionActivityCategory.REUNIAO,
            hours=Decimal("1.50"),
            activity_date=date(2027, 4, 1),
            notes="=Reunião inicial",
            created_at=datetime(2027, 4, 1, 10, 0, tzinfo=UTC),
        ),
        ExtensionHourLog(
            id=uuid.uuid4(),
            edition=edition,
            edition_id=edition.id,
            member=user_a,
            member_id=user_a.id,
            task=None,
            category=ExtensionActivityCategory.PREPARACAO,
            hours=Decimal("2.50"),
            activity_date=date(2027, 4, 5),
            notes="Lista 1",
            created_at=datetime(2027, 4, 5, 10, 0, tzinfo=UTC),
        ),
    ]

    columns_rows, members_count = build_extension_hours_columns_table(entries)
    assert members_count == 2
    assert columns_rows[0] == ["", "Ana Clara", "", "Bruno Lima"]
    assert columns_rows[1] == [
        "'=Reunião inicial (01/04/2027)",
        1.5,
        "Aula 1 de Álgebra (03/04/2027)",
        4.0,
    ]
    assert columns_rows[2] == ["Lista 1 (05/04/2027)", 2.5, "", ""]
    assert columns_rows[3] == ["", "", "", ""]
    assert columns_rows[4] == ["Total", "=SUM(B2:B3)", "", "=SUM(D2:D3)"]

    summary_rows = build_extension_hours_summary_table(entries)
    assert summary_rows[0][:5] == ["Integrante", "E-mail", "Status", "Total (h)", "Registros"]
    assert len(summary_rows) == 4
    # Bruno tem 4h (igual a Ana que tem 4h), desempate alfabético põe Ana antes de Bruno.
    assert summary_rows[1][0] == "Ana Clara"
    assert summary_rows[1][2] == "Ativo"
    assert summary_rows[1][3] == 4.0
    assert summary_rows[1][4] == 2
    assert summary_rows[2][0] == "Bruno Lima"
    assert summary_rows[2][2] == "Inativo"
    assert summary_rows[2][3] == 4.0
    assert summary_rows[3][0] == "TOTAL GERAL"
    assert summary_rows[3][3] == "=SUM(D2:D3)"
    assert summary_rows[3][5] == "=SUM(F2:F3)"


async def test_extension_hours_sheets_rbac_and_config(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    assert (await client.get("/api/v1/extension-hours/sheets")).status_code == 401

    for forbidden in (UserRole.PUBLICO, UserRole.ALUNO):
        await _login(client, forbidden)
        assert (await client.get("/api/v1/extension-hours/sheets")).status_code == 403
        assert (
            await client.patch(
                "/api/v1/extension-hours/sheets",
                json={"spreadsheet_id": "abc"},
            )
        ).status_code == 403
        assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code == 403

    await _login(client, UserRole.SUPERVISOR)
    assert (await client.get("/api/v1/extension-hours/sheets")).status_code == 200
    assert (
        await client.patch(
            "/api/v1/extension-hours/sheets",
            json={"spreadsheet_id": "abc"},
        )
    ).status_code == 403
    assert (await client.post("/api/v1/extension-hours/sheets/push")).status_code == 403

    await _login(client, UserRole.MEMBRO)
    assert (await client.get("/api/v1/extension-hours/sheets")).status_code == 200
    assert (
        await client.patch(
            "/api/v1/extension-hours/sheets",
            json={"spreadsheet_id": "abc"},
        )
    ).status_code == 403

    test_settings.google_service_account_json_b64 = _fake_sa_b64()
    await _login(client, UserRole.ADM)
    patch_resp = await client.patch(
        "/api/v1/extension-hours/sheets",
        json={
            "spreadsheet_id": "https://docs.google.com/spreadsheets/d/1ABCdef_9876_planilhaHoras2027/edit#gid=0",
            "tab_name": "Equipe 2027",
        },
    )
    assert patch_resp.status_code == 200, patch_resp.text
    data = patch_resp.json()
    assert data["configured"] is True
    assert (
        data["service_account_email"]
        == "axioma-sheets@axioma-test.iam.gserviceaccount.com"
    )
    assert data["spreadsheet_id"] == "1ABCdef_9876_planilhaHoras2027"
    assert (
        data["spreadsheet_url"]
        == "https://docs.google.com/spreadsheets/d/1ABCdef_9876_planilhaHoras2027/edit"
    )
    assert data["tab_name"] == "Equipe 2027"
    assert data["summary_tab_name"] == "Resumo"

    async with db_session_factory() as session:
        actions = [
            row.action
            for row in (
                await session.execute(select(AuditLog).order_by(AuditLog.created_at))
            ).scalars()
        ]
    assert "extension_hours.sheets_configured" in actions


async def test_extension_hours_sheets_push_and_auto_sync_resilience(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch,
) -> None:
    recorded_calls: list[tuple[str, str, dict | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        recorded_calls.append((request.method, str(request.url), body))
        if request.method == "GET" and "fields=sheets.properties.title" in str(request.url):
            return httpx.Response(
                200,
                json={"sheets": [{"properties": {"title": "Página1"}}]},
            )
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handler)
    mock_http = httpx.AsyncClient(transport=transport)

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        return "fake-token", "axioma-sheets@axioma-test.iam.gserviceaccount.com"

    from app.services import extension_hours_sheets as svc

    monkeypatch.setattr(svc, "get_sheets_access_token", fake_token)
    original_http_session = svc._http_session

    def fake_session(_client, timeout):
        return original_http_session(mock_http, timeout)

    monkeypatch.setattr(svc, "_http_session", fake_session)

    test_settings.google_service_account_json_b64 = _fake_sa_b64()
    adm = await _login(client, UserRole.ADM)
    patch_resp = await client.patch(
        "/api/v1/extension-hours/sheets",
        json={"spreadsheet_id": "sheet-horas-2027-abcdefghij"},
    )
    assert patch_resp.status_code == 200

    # Auto-sync saudável ao lançar horas via POST /api/v1/extension-hours
    create_resp = await client.post(
        "/api/v1/extension-hours",
        json={
            "member_id": adm["id"],
            "category": "aula",
            "hours": 2.0,
            "activity_date": "2027-04-10",
            "notes": "Aula de abertura",
        },
    )
    assert create_resp.status_code == 201, create_resp.text

    # Verifica criação da aba faltante ("Resumo") + clear/put das 2 abas
    methods_urls = [(m, u) for m, u, _ in recorded_calls]
    assert any(
        m == "POST"
        and ":batchUpdate" in u
        and body == {"requests": [{"addSheet": {"properties": {"title": "Resumo"}}}]}
        for m, u, body in recorded_calls
    )
    assert any(m == "POST" and ":clear" in u and "Resumo" in u for m, u in methods_urls)
    assert any(m == "PUT" and "P%C3%A1gina1" in u for m, u in methods_urls)
    assert any(m == "PUT" and "Resumo" in u for m, u in methods_urls)

    # Push manual retorna resumo completo e registra canal sync
    recorded_calls.clear()
    push_resp = await client.post("/api/v1/extension-hours/sheets/push")
    assert push_resp.status_code == 200, push_resp.text
    pushed = push_resp.json()
    assert pushed["members_count"] == 1
    assert pushed["entries_count"] == 1
    assert pushed["main_tab_name"] == "Página1"
    assert pushed["summary_tab_name"] == "Resumo"

    # Auto-sync falhando não impede lançamento no PostgreSQL
    def broken_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": {"message": "Forbidden"}})

    broken_http = httpx.AsyncClient(transport=httpx.MockTransport(broken_handler))
    monkeypatch.setattr(
        svc,
        "_http_session",
        lambda _client, timeout: original_http_session(broken_http, timeout),
    )
    create_resilient = await client.post(
        "/api/v1/extension-hours",
        json={
            "member_id": adm["id"],
            "category": "reuniao",
            "hours": 1.0,
            "activity_date": "2027-04-11",
            "notes": "Reunião mesmo com Drive offline",
        },
    )
    assert create_resilient.status_code == 201, create_resilient.text
    await broken_http.aclose()

    await mock_http.aclose()

    async with db_session_factory() as session:
        logs = (
            await session.execute(select(AuditLog).order_by(AuditLog.created_at))
        ).scalars().all()
        sync_actions = [(row.action, row.channel) for row in logs]
    assert ("extension_hours.sheets_auto_pushed", "sync") in sync_actions
    assert ("extension_hours.sheets_pushed", "sync") in sync_actions
