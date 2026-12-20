import json
from typing import Any

import httpx
import pytest

from axioma_mcp import server
from axioma_mcp.client import AxiomaApiClient


class _Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []


def _make_mock_client(recorder: _Recorder, status_code: int = 200) -> AxiomaApiClient:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("Authorization") == "Bearer axm_test_key_123"
        body = json.loads(request.content.decode("utf-8")) if request.content else {}
        recorder.calls.append(
            (request.method, str(request.url.raw_path.decode("utf-8")), body)
        )
        if status_code >= 400:
            return httpx.Response(status_code, json={"detail": "Acesso negado"})
        return httpx.Response(200, json={"ok": True, "path": request.url.path, "body": body})

    return AxiomaApiClient(
        base_url="https://api.local:5001",
        api_key="axm_test_key_123",
        transport=httpx.MockTransport(handler),
    )


async def test_client_missing_api_key_raises() -> None:
    with pytest.raises(RuntimeError, match="AXIOMA_API_KEY"):
        AxiomaApiClient(base_url="http://localhost:5001", api_key="")


async def test_client_propagates_http_errors() -> None:
    rec = _Recorder()
    client = _make_mock_client(rec, status_code=403)
    with pytest.raises(RuntimeError, match="403"):
        await client.get("/api/v1/mcp/dropout-alerts")


async def test_all_11_mcp_tools() -> None:
    rec = _Recorder()
    server.set_client_factory(lambda: _make_mock_client(rec))

    assert (await server.quem_sou_eu())["path"] == "/api/v1/auth/me"
    assert (await server.listar_edicoes_e_turmas(modality="minicurso"))["path"] == (
        "/api/v1/mcp/courses"
    )
    assert (await server.resumo_dashboard_edicao(edition_id="ed-1"))["path"] == (
        "/api/v1/analytics/dashboard"
    )
    assert (await server.listar_alertas_evasao(edition_id="ed-1"))["path"] == (
        "/api/v1/mcp/dropout-alerts"
    )
    assert (await server.resumo_frequencia_turma("c-1"))["path"] == (
        "/api/v1/mcp/courses/c-1/attendance-summary"
    )
    assert (await server.resumo_notas_turma("c-1"))["path"] == (
        "/api/v1/mcp/courses/c-1/grades-summary"
    )
    assert (await server.listar_elegiveis_certificado(edition_id="ed-1"))["path"] == (
        "/api/v1/mcp/certificate-eligibility"
    )
    assert (await server.listar_tarefas_equipe(only_mine=True))["path"] == "/api/v1/tasks"

    created = await server.criar_ou_atualizar_tarefa(
        title="Nova tarefa",
        category="aulas_ementas",
        priority="alta",
    )
    assert created["path"] == "/api/v1/tasks"
    # O servidor simulado devolve o corpo recebido; o título volta embrulhado como texto
    # não confiável, o que confirma ao mesmo tempo o que foi enviado e a marcação.
    assert created["body"]["title"] == {"texto_nao_confiavel": "Nova tarefa"}

    updated = await server.criar_ou_atualizar_tarefa(
        task_id="task-99",
        status="concluido",
    )
    assert updated["path"] == "/api/v1/tasks/task-99"
    assert updated["body"]["status"] == "concluido"

    logged = await server.registrar_horas_extensao(
        category="aula",
        hours=2.5,
        activity_date="2027-04-10",
        notes="Sábado letivo",
    )
    assert logged["path"] == "/api/v1/extension-hours"
    assert logged["body"]["hours"] == 2.5

    assert (await server.resumo_horas_extensao())["path"] == "/api/v1/extension-hours/summary"
    assert len(rec.calls) == 12


async def test_criar_ou_atualizar_tarefa_validates_inputs() -> None:
    rec = _Recorder()
    server.set_client_factory(lambda: _make_mock_client(rec))
    with pytest.raises(ValueError, match="title"):
        await server.criar_ou_atualizar_tarefa()
    with pytest.raises(ValueError, match="campo"):
        await server.criar_ou_atualizar_tarefa(task_id="t-1")
