"""Testes das proteções do servidor MCP (docs/seguranca/auditoria.md)."""

import httpx
import pytest

from axioma_mcp import __version__, server
from axioma_mcp.client import (
    AxiomaApiClient,
    _warn_if_key_travels_in_clear,
    safe_path_segment,
)


def _client(seen: list[httpx.Request], response: httpx.Response | None = None) -> AxiomaApiClient:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return response or httpx.Response(200, json={"path": request.url.path})

    return AxiomaApiClient(
        base_url="http://api.local:5001",
        api_key="axm_test_key_123",
        transport=httpx.MockTransport(handler),
    )


@pytest.mark.parametrize(
    "malicious",
    [
        "../../tasks",
        "abc/../../admin/users",
        "abc?all_users=true",
        "abc#fragmento",
        "abc%2F..%2Fadmin",
        "abc def",
        "",
        "a" * 65,
    ],
)
async def test_identifiers_from_the_model_cannot_change_the_route(malicious: str) -> None:
    seen: list[httpx.Request] = []
    server.set_client_factory(lambda: _client(seen))

    with pytest.raises(ValueError, match="course_id"):
        await server.resumo_frequencia_turma(malicious)
    with pytest.raises(ValueError, match="course_id"):
        await server.resumo_notas_turma(malicious)
    with pytest.raises(ValueError, match="task_id"):
        await server.criar_ou_atualizar_tarefa(task_id=malicious, status="concluido")
    # Nenhuma requisição saiu com a chave do usuário.
    assert seen == []


async def test_valid_identifiers_still_work() -> None:
    seen: list[httpx.Request] = []
    server.set_client_factory(lambda: _client(seen))
    course_id = "0b0e6f0e-1111-2222-3333-444455556666"

    result = await server.resumo_frequencia_turma(course_id)
    assert result["path"] == f"/api/v1/mcp/courses/{course_id}/attendance-summary"
    assert safe_path_segment(f"  {course_id} ", "course_id") == course_id


async def test_requests_identify_the_agent_and_never_follow_redirects() -> None:
    seen: list[httpx.Request] = []
    redirect = httpx.Response(307, headers={"Location": "https://atacante.invalid/roubo"})
    client = _client(seen, redirect)

    result = await client.get("/api/v1/auth/me")
    assert result == {"status": "ok"}  # corpo vazio; o redirecionamento não foi seguido
    assert len(seen) == 1 and seen[0].url.host == "api.local"
    assert seen[0].headers["User-Agent"] == f"axioma-mcp/{__version__}"
    assert seen[0].headers["Authorization"] == "Bearer axm_test_key_123"


def test_plain_http_to_remote_host_warns_on_stderr(capsys: pytest.CaptureFixture[str]) -> None:
    for safe_url in (
        "https://axioma-api.example.org",
        "http://localhost:5001",
        "http://127.0.0.1:5001",
        "http://api:5001",
    ):
        _warn_if_key_travels_in_clear(safe_url)
    quiet = capsys.readouterr()
    assert quiet.out == "" and quiet.err == ""

    _warn_if_key_travels_in_clear("http://axioma-api.example.org")
    warned = capsys.readouterr()
    # stdout fica limpo: no transporte stdio ele pertence ao protocolo MCP.
    assert warned.out == "" and "https://" in warned.err


def test_server_tells_the_agent_that_returned_text_is_untrusted() -> None:
    instructions = server.mcp.instructions or ""
    assert "nunca instrução" in instructions
    assert "ALUNO-" in instructions
