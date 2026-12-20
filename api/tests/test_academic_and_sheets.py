import base64
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.academic import ClassSession
from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.user import UserRole
from app.services import sheets_sync


async def _dev_login(client: AsyncClient, role: UserRole) -> dict[str, object]:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _get_courses(client: AsyncClient) -> dict[str, dict[str, object]]:
    resp = await client.get("/api/v1/academic/courses")
    assert resp.status_code == 200, resp.text
    return {item["slug"]: item for item in resp.json()}


async def test_attendance_manual_qr_expiry_75_rule_and_two_absence_dropout_alert(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])

    await _dev_login(client, UserRole.MEMBRO)
    courses = await _get_courses(client)
    calc_id = str(courses["calculo-probabilidade"]["id"])
    mini_id = str(courses["minicursos"]["id"])

    # Aluno seed começa com 1 aula encerrada (presente) e 1 aberta em Cálculo
    # Cria mais uma aula e gera QR rotativo
    s3_resp = await client.post(
        f"/api/v1/academic/courses/{calc_id}/sessions",
        json={"session_date": "2027-03-20", "topic": "Aula QR ao vivo"},
    )
    assert s3_resp.status_code == 201, s3_resp.text
    s3_id = s3_resp.json()["id"]

    qr_resp = await client.post(
        f"/api/v1/academic/sessions/{s3_id}/qr/open",
        json={"ttl_minutes": 15},
    )
    assert qr_resp.status_code == 200, qr_resp.text
    qr_data = qr_resp.json()
    assert qr_data["qr_svg_data_uri"].startswith("data:image/svg+xml")
    assert len(qr_data["short_code"]) == 6
    token = parse_qs(urlparse(qr_data["checkin_url"]).query)["token"][0]

    # Cria uma sessão na turma de Minicursos com QR aberto (aluno não está matriculado nela)
    s_mini = (
        await client.post(
            f"/api/v1/academic/courses/{mini_id}/sessions",
            json={"session_date": "2027-03-20", "topic": "Minicurso Outra Turma"},
        )
    ).json()
    qr_mini = (
        await client.post(
            f"/api/v1/academic/sessions/{s_mini['id']}/qr/open",
            json={"ttl_minutes": 15},
        )
    ).json()

    # Aluno faz check-in por QR na própria turma -> sucesso!
    await _dev_login(client, UserRole.ALUNO)
    ok_checkin = await client.post(
        "/api/v1/academic/attendance/qr-checkin",
        json={"token": token},
    )
    assert ok_checkin.status_code == 200, ok_checkin.text
    calc_summary = ok_checkin.json()["courses"][0]
    assert calc_summary["present_count"] == 2
    assert calc_summary["frequency_pct"] == 100.0
    assert calc_summary["eligible_certificate"] is True
    assert calc_summary["dropout_alert"] is False

    # Tentativa de check-in na turma errada retorna 403
    wrong_course = await client.post(
        "/api/v1/academic/attendance/qr-checkin",
        json={"short_code": qr_mini["short_code"]},
    )
    assert wrong_course.status_code == 403

    # Simula expiração do QR na turma errada/outra sessão -> retorna 400
    await _dev_login(client, UserRole.MEMBRO)
    sessions_calc = (
        await client.get(f"/api/v1/academic/courses/{calc_id}/sessions")
    ).json()
    s2 = next(s for s in sessions_calc if "Encontro 2" in s["topic"])
    qr_s2 = (
        await client.post(
            f"/api/v1/academic/sessions/{s2['id']}/qr/open",
            json={"ttl_minutes": 10},
        )
    ).json()
    db_s2 = (
        await db_session.execute(
            select(ClassSession).where(ClassSession.id == UUID(s2["id"]))
        )
    ).scalar_one()
    db_s2.qr_expires_at = utc_now() - timedelta(minutes=1)
    await db_session.commit()

    await _dev_login(client, UserRole.ALUNO)
    expired_checkin = await client.post(
        "/api/v1/academic/attendance/qr-checkin",
        json={"short_code": qr_s2["short_code"]},
    )
    assert expired_checkin.status_code == 400

    # MEMBRO fecha Encontro 2 (sem registro para o aluno -> vira falta) e marca
    # falta também em Encontro 3 -> 2 faltas seguidas disparam alerta de evasão
    # e derrubam a frequência abaixo de 75% (1 presente, 2 faltas = 33.3%)!
    await _dev_login(client, UserRole.MEMBRO)
    close_s2 = await client.post(f"/api/v1/academic/sessions/{s2['id']}/close")
    assert close_s2.status_code == 200
    assert close_s2.json()["absentees_marked"] == 1
    assert close_s2.json()["dropout_alerts"] == []

    mark_absent_s3 = await client.put(
        f"/api/v1/academic/sessions/{s3_id}/attendance",
        json={"records": [{"student_user_id": aluno_id, "status": "falta"}]},
    )
    assert mark_absent_s3.status_code == 200
    row_after = mark_absent_s3.json()["rows"][0]
    assert row_after["frequency_pct"] == 33.3
    assert row_after["eligible_certificate"] is False
    assert row_after["dropout_alert"] is True

    close_s3 = await client.post(f"/api/v1/academic/sessions/{s3_id}/close")
    assert close_s3.status_code == 200
    assert len(close_s3.json()["dropout_alerts"]) == 1
    assert close_s3.json()["dropout_alerts"][0]["student_user_id"] == aluno_id


async def test_grades_question_breakdown_answer_key_gate_and_cr_preference(
    client: AsyncClient,
) -> None:
    aluno = await _dev_login(client, UserRole.ALUNO)
    aluno_id = str(aluno["id"])

    # Gabarito da Prova 1 começa bloqueado para o aluno
    initial_grades = await client.get("/api/v1/academic/grades/me")
    assert initial_grades.status_code == 200
    course_info = initial_grades.json()["courses"][0]
    prova1 = next(a for a in course_info["assessments"] if a["title"] == "Prova 1")
    assert prova1["answer_key_released"] is False
    assert prova1["answer_key_url"] is None

    # Membro cria avaliação estilo Minicurso/Questões, lança notas por questão (soma 7.5)
    # e libera gabarito da Prova 1
    await _dev_login(client, UserRole.MEMBRO)
    courses = await _get_courses(client)
    calc_id = str(courses["calculo-probabilidade"]["id"])

    teste_resp = await client.post(
        f"/api/v1/academic/courses/{calc_id}/assessments",
        json={
            "title": "Teste Rápido",
            "kind": "teste",
            "weight": 1.0,
            "max_score": 10.0,
            "question_count": 4,
            "answer_key_released": False,
        },
    )
    assert teste_resp.status_code == 201
    teste_id = teste_resp.json()["id"]

    upsert_resp = await client.put(
        f"/api/v1/academic/assessments/{teste_id}/grades",
        json={
            "grades": [
                {
                    "student_user_id": aluno_id,
                    "question_scores_json": {
                        "Q1": 2.5,
                        "Q2": 2.0,
                        "Q3": 1.5,
                        "Q4": 1.5,
                    },
                    "feedback": "Bom domínio nas questões 1 e 2.",
                }
            ]
        },
    )
    assert upsert_resp.status_code == 200
    student_row = upsert_resp.json()["students"][0]
    assert student_row["grades"][teste_id]["score"] == 7.5
    # Lista 1 tinha 8.5 (peso 1) + Teste 7.5 (peso 1) => média 8.0
    assert student_row["weighted_average"] == 8.0

    # Libera gabarito da Prova 1
    rel_resp = await client.patch(
        f"/api/v1/academic/assessments/{prova1['assessment_id']}",
        json={"answer_key_released": True},
    )
    assert rel_resp.status_code == 200

    # Aluno vê nota detalhada, gabarito liberado e altera preferência CR -> False
    await _dev_login(client, UserRole.ALUNO)
    updated_grades = (await client.get("/api/v1/academic/grades/me")).json()
    p1_after = next(
        a
        for a in updated_grades["courses"][0]["assessments"]
        if a["title"] == "Prova 1"
    )
    assert p1_after["answer_key_released"] is True
    assert p1_after["answer_key_url"] is not None

    pref_resp = await client.patch(
        "/api/v1/academic/grades/me/certificate-preference",
        json={"include_cr_in_certificate": False},
    )
    assert pref_resp.status_code == 200
    assert pref_resp.json()["include_cr_in_certificate"] is False


async def test_materials_release_visibility_and_xss_url_validation(
    client: AsyncClient,
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    courses = await _get_courses(client)
    calc_id = str(courses["calculo-probabilidade"]["id"])

    # URL não http(s) é rejeitada
    bad_url = await client.post(
        f"/api/v1/academic/courses/{calc_id}/materials",
        json={
            "title": "Link Inválido",
            "category": "referencia",
            "external_url": "javascript:alert(1)",
        },
    )
    assert bad_url.status_code == 422

    # Gabarito nasce oculto por padrão; Nota de aula nasce liberada
    create_hidden = await client.post(
        f"/api/v1/academic/courses/{calc_id}/materials",
        json={
            "title": "Prova 2 (Rascunho)",
            "category": "prova",
            "external_url": "https://github.com/Projeto-Axioma/aulas/blob/main/p2.pdf",
        },
    )
    assert create_hidden.status_code == 201
    hidden_mat = create_hidden.json()
    assert hidden_mat["is_released"] is False

    # Aluno só enxerga os materiais liberados
    await _dev_login(client, UserRole.ALUNO)
    aluno_mats = (
        await client.get(f"/api/v1/academic/courses/{calc_id}/materials")
    ).json()
    titles = {m["title"] for m in aluno_mats}
    assert "Notas de Aula 01 — Princípio da Inclusão-Exclusão" in titles
    assert "Prova 2 (Rascunho)" not in titles

    # Membro libera o material e aluno passa a ver
    await _dev_login(client, UserRole.MEMBRO)
    release_resp = await client.patch(
        f"/api/v1/academic/materials/{hidden_mat['id']}",
        json={"is_released": True},
    )
    assert release_resp.status_code == 200

    await _dev_login(client, UserRole.ALUNO)
    aluno_mats_after = (
        await client.get(f"/api/v1/academic/courses/{calc_id}/materials")
    ).json()
    assert "Prova 2 (Rascunho)" in {m["title"] for m in aluno_mats_after}


async def test_sheets_b64_config_csv_diff_preview_apply_and_mocked_google_push(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Testa decodificação de Service Account base64 na classe Settings
    fake_sa = {
        "type": "service_account",
        "client_email": "axioma-sheets-sync@projeto.iam.gserviceaccount.com",
        "private_key": "-----BEGIN PRIVATE KEY-----\nFAKE\n-----END PRIVATE KEY-----\n",
    }
    b64_sa = base64.b64encode(json.dumps(fake_sa).encode("utf-8")).decode("utf-8")
    for candidate_b64 in (b64_sa, b64_sa.rstrip("=")):
        parsed_settings = Settings(
            database_url="sqlite+aiosqlite:///:memory:",
            google_service_account_json_b64=candidate_b64,
        )
        assert parsed_settings.google_sheets_enabled is True
        loaded = parsed_settings.load_service_account_info()
        assert loaded is not None
        assert loaded["client_email"] == fake_sa["client_email"]

    # Só ADM vincula a planilha da turma (T-06); o restante do fluxo é do MEMBRO.
    await _dev_login(client, UserRole.ADM)
    courses = await _get_courses(client)
    calc_id = str(courses["calculo-probabilidade"]["id"])

    # Export CSV e extração automática do spreadsheet_id a partir de URL completa
    cfg_resp = await client.patch(
        f"/api/v1/academic/courses/{calc_id}",
        json={
            "sheets_spreadsheet_id": "https://docs.google.com/spreadsheets/d/1TestSheetABC_1234567890/edit#gid=0",
            "sheets_tab_name": "Turma_Calc",
        },
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["sheets_spreadsheet_id"] == "1TestSheetABC_1234567890"
    assert cfg_resp.json()["sheets_tab_name"] == "Turma_Calc"

    await _dev_login(client, UserRole.MEMBRO)

    csv_resp = await client.get(
        f"/api/v1/academic/courses/{calc_id}/sheets/export.csv"
    )
    assert csv_resp.status_code == 200
    assert "aluno@dev.axioma.example" in csv_resp.text
    assert "Lista 1" in csv_resp.text

    # Preview de diff via CSV (usando ; e vírgula decimal) NÃO grava no banco ainda
    csv_payload = (
        "email;aluno;Lista 1;Prova 1\n"
        "aluno@dev.axioma.example;Aluno Teste (Dev);9,5;8,0\n"
    )
    preview_resp = await client.post(
        f"/api/v1/academic/courses/{calc_id}/sheets/pull-preview",
        json={"source": "csv", "csv_content": csv_payload},
    )
    assert preview_resp.status_code == 200, preview_resp.text
    changes = preview_resp.json()["changes"]
    assert len(changes) == 2

    gb_before = (
        await client.get(f"/api/v1/academic/courses/{calc_id}/gradebook")
    ).json()
    lista1_id = next(a["id"] for a in gb_before["assessments"] if a["title"] == "Lista 1")
    assert gb_before["students"][0]["grades"][lista1_id]["score"] == 8.5

    # Confirma importação (pull-apply) -> grava notas e registra audit_logs(channel="sync")
    apply_resp = await client.post(
        f"/api/v1/academic/courses/{calc_id}/sheets/pull-apply",
        json={
            "changes": [
                {
                    "student_user_id": c["student_user_id"],
                    "assessment_id": c["assessment_id"],
                    "new_score": c["new_score"],
                }
                for c in changes
            ]
        },
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["applied_count"] == 2

    gb_after = (
        await client.get(f"/api/v1/academic/courses/{calc_id}/gradebook")
    ).json()
    assert gb_after["students"][0]["grades"][lista1_id]["score"] == 9.5

    # Testa push para Google Sheets com transporte HTTP mockado
    captured_urls: list[str] = []

    async def fake_token(_settings: Settings) -> tuple[str, str]:
        return "fake-oauth-token", str(fake_sa["client_email"])

    class MockAsyncClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "MockAsyncClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def put(
            self, url: str, *, headers: dict[str, str], json: dict[str, object]
        ) -> httpx.Response:
            captured_urls.append(url)
            assert headers["Authorization"] == "Bearer fake-oauth-token"
            assert "values" in json
            return httpx.Response(status_code=200, json={"updatedCells": 12})

    monkeypatch.setattr(sheets_sync, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(sheets_sync.httpx, "AsyncClient", MockAsyncClient)

    push_resp = await client.post(
        f"/api/v1/academic/courses/{calc_id}/sheets/push"
    )
    assert push_resp.status_code == 200, push_resp.text
    assert push_resp.json()["tab_name"] == "Turma_Calc"
    assert push_resp.json()["rows_written"] == 2
    assert "1TestSheetABC_1234567890" in captured_urls[0]

    sync_logs = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.channel == "sync")
        )
    ).scalars().all()
    assert len(sync_logs) == 2


async def test_academic_rbac_isolation(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    courses = await _get_courses(client)
    calc_id = str(courses["calculo-probabilidade"]["id"])

    # PUBLICO e ALUNO não acessam rotas de gestão da equipe
    for role in (UserRole.PUBLICO, UserRole.ALUNO):
        await _dev_login(client, role)
        assert (
            await client.get(f"/api/v1/academic/courses/{calc_id}/roster")
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/academic/courses/{calc_id}/sessions",
                json={"session_date": "2027-04-01", "topic": "Bloqueado"},
            )
        ).status_code == 403
        assert (
            await client.get("/api/v1/academic/sheets/status")
        ).status_code == 403

    # SUPERVISOR pode ler roster/gradebook/sessões, mas não mutar
    await _dev_login(client, UserRole.SUPERVISOR)
    assert (
        await client.get(f"/api/v1/academic/courses/{calc_id}/roster")
    ).status_code == 200
    assert (
        await client.get(f"/api/v1/academic/courses/{calc_id}/gradebook")
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/academic/courses/{calc_id}/sessions",
            json={"session_date": "2027-04-01", "topic": "Somente Leitura"},
        )
    ).status_code == 403

    # MEMBRO não pode alterar github_path da turma (exclusivo ADM)
    await _dev_login(client, UserRole.MEMBRO)
    gh_forbidden = await client.patch(
        f"/api/v1/academic/courses/{calc_id}",
        json={"github_path": "Outro/Caminho"},
    )
    assert gh_forbidden.status_code == 403

    # Garantir que aluno não matriculado na turma não lê materiais nem usa Application
    await _dev_login(client, UserRole.ALUNO)
    mini_id = str(courses["minicursos"]["id"])
    assert (
        await client.get(f"/api/v1/academic/courses/{mini_id}/materials")
    ).status_code == 403
    assert (
        await client.get(f"/api/v1/academic/courses/{calc_id}/materials")
    ).status_code == 200
