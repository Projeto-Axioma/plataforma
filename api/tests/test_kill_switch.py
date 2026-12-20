"""Testes do script de emergência `scripts/kill_switch.py`."""

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_api_key, hash_password
from app.models import Base
from app.models.api_key import ApiKey, ApiKeyScope
from app.models.audit import AuditLog
from app.models.security import SecurityState
from app.models.user import AuthProvider, User, UserRole

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "kill_switch.py"
CONFIRM = "EU CONFIRMO"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("axioma_kill_switch", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kill_switch = _load_script()


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _new_key(client: AsyncClient) -> str:
    resp = await client.post("/api/v1/api-keys", json={"name": "Agente"})
    assert resp.status_code == 201, resp.text
    return resp.json()["plain_key"]


def _bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


async def _run(factory: async_sessionmaker[AsyncSession], *argv: str) -> tuple[int, str]:
    lines: list[str] = []
    code = await kill_switch.run(list(argv), session_factory=factory, out=lines.append)
    return code, "\n".join(lines)


async def test_without_confirmation_nothing_changes(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.MEMBRO)
    key = await _new_key(client)

    for extra in ((), ("--confirmar", "sim"), ("--confirmar", "eu confirmo")):
        code, output = await _run(db_session_factory, "--tudo", "--modo", "maintenance", *extra)
        assert code == kill_switch.EXIT_NOT_CONFIRMED
        assert "SIMULAÇÃO" in output and "Nada foi alterado" in output
        assert "revogar as chaves de API/MCP ativas de TODOS os usuários" in output

    # Sessão, chave e modo seguem intactos.
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=_bearer(key))).status_code == 200
    async with db_session_factory() as session:
        assert (await session.execute(select(SecurityState))).scalar_one_or_none() is None

    code, output = await _run(db_session_factory)
    assert code == kill_switch.EXIT_ERROR and "Nada a fazer" in output


async def test_status_is_read_only(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.MEMBRO)
    await _new_key(client)
    code, output = await _run(db_session_factory, "--status")
    assert code == kill_switch.EXIT_OK
    assert "chaves de API ativas ... 1" in output
    assert "modo da API ............ off" in output


async def test_full_kill_switch_revokes_keys_sessions_and_sets_mode(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.MEMBRO)
    member_key = await _new_key(client)
    await _login(client, UserRole.ADM)
    adm_key = await _new_key(client)
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    code, output = await _run(
        db_session_factory,
        "--tudo",
        "--modo",
        "read_only",
        "--motivo",
        "teste de incidente",
        "--confirmar",
        CONFIRM,
    )
    assert code == kill_switch.EXIT_OK, output
    assert "Chaves de API revogadas: 2" in output
    assert "Sessões invalidadas (nova época global: 1)" in output
    assert "Modo da API: 'off' -> 'read_only'" in output

    # Efeito imediato na API: sessão e chaves deixam de valer.
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    client.cookies.clear()
    for key in (member_key, adm_key):
        assert (await client.get("/api/v1/auth/me", headers=_bearer(key))).status_code == 401

    # Idempotente: rodar de novo não falha e não revoga nada a mais.
    code, output = await _run(
        db_session_factory, "--tudo", "--modo", "read_only", "--confirmar", CONFIRM
    )
    assert code == kill_switch.EXIT_OK, output
    assert "Chaves de API revogadas: 0" in output
    assert "Modo da API já era 'read_only'" in output

    async with db_session_factory() as session:
        entries = (
            (await session.execute(select(AuditLog).where(AuditLog.channel == "kill_switch")))
            .scalars()
            .all()
        )
        actions = sorted(entry.action for entry in entries)
        assert actions == [
            "api_keys.mass_revoked",
            "api_keys.mass_revoked",
            "auth.sessions_invalidated",
            "auth.sessions_invalidated",
            "security.maintenance_mode",
        ]
        assert all(entry.actor_id is None for entry in entries)
        assert entries[0].metadata_json["by"].startswith("kill_switch:")

    code, output = await _run(db_session_factory, "--modo", "off", "--confirmar", CONFIRM)
    assert code == kill_switch.EXIT_OK and "'read_only' -> 'off'" in output


async def test_scoped_to_one_user(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    member = await _login(client, UserRole.MEMBRO)
    member_key = await _new_key(client)
    member_session = {"Authorization": f"Bearer {client.cookies['axioma_session']}"}
    await _login(client, UserRole.ADM)
    adm_key = await _new_key(client)

    code, output = await _run(
        db_session_factory,
        "--revogar-chaves",
        "--invalidar-sessoes",
        "--usuario",
        "ninguem@exemplo.org",
        "--confirmar",
        CONFIRM,
    )
    assert code == kill_switch.EXIT_ERROR and "Usuário não encontrado" in output

    code, output = await _run(
        db_session_factory,
        "--revogar-chaves",
        "--invalidar-sessoes",
        "--usuario",
        member["email"].upper(),
        "--confirmar",
        CONFIRM,
    )
    assert code == kill_switch.EXIT_OK, output
    assert "Chaves de API revogadas: 1" in output
    assert "versão de sessão do usuário: 1" in output

    # O ADM não é afetado; o integrante perde sessão e chave.
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=_bearer(adm_key))).status_code == 200
    client.cookies.clear()
    assert (await client.get("/api/v1/auth/me", headers=_bearer(member_key))).status_code == 401
    assert (await client.get("/api/v1/auth/me", headers=member_session)).status_code == 401


async def test_interactive_confirmation_prompt(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.MEMBRO)
    await _new_key(client)
    lines: list[str] = []
    refused = await kill_switch.run(
        ["--revogar-chaves"],
        session_factory=db_session_factory,
        out=lines.append,
        ask=lambda _prompt: "não",
    )
    assert refused == kill_switch.EXIT_NOT_CONFIRMED
    accepted = await kill_switch.run(
        ["--revogar-chaves"],
        session_factory=db_session_factory,
        out=lines.append,
        ask=lambda _prompt: CONFIRM,
    )
    assert accepted == kill_switch.EXIT_OK
    assert "Chaves de API revogadas: 1" in "\n".join(lines)


def test_database_url_is_normalized_and_never_printed_with_credentials() -> None:
    # Montada em partes para não parecer uma credencial real aos varredores de segredo.
    url = "postgres://" + "usuario" + ":" + "segredo" + "@ep-exemplo.neon.tech/axioma"
    normalized = kill_switch.normalize_database_url(url)
    assert normalized.startswith("postgresql+psycopg://")
    described = kill_switch.describe_database(normalized)
    assert described == "postgresql://ep-exemplo.neon.tech/axioma"
    assert "segredo" not in described and "usuario" not in described


@pytest.fixture
async def sqlite_database(tmp_path: Path) -> str:
    """Banco SQLite em arquivo com um usuário e duas chaves ativas."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'incidente.db'}"
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        user = User(
            email="integrante@impatech.example",
            full_name="Integrante Fictício",
            password_hash=hash_password("senha-de-teste-123"),
            role=UserRole.MEMBRO,
            auth_provider=AuthProvider.GOOGLE,
        )
        session.add(user)
        await session.flush()
        for index in range(2):
            raw = f"axm_chave_de_teste_{index}"
            session.add(
                ApiKey(
                    user_id=user.id,
                    name=f"Chave {index}",
                    key_prefix=raw[:12],
                    key_hash=hash_api_key(raw),
                    scope=ApiKeyScope.READ_ONLY,
                )
            )
        await session.commit()
    await engine.dispose()
    return url


def _cli(*args: str, env_url: str | None = None) -> subprocess.CompletedProcess[str]:
    env = {"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8"}
    if env_url is not None:
        env["DATABASE_URL"] = env_url
    return subprocess.run(  # noqa: S603 - executa o próprio script do repositório
        [sys.executable, str(SCRIPT_PATH), *args],
        capture_output=True,
        text=True,
        env=env,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )


async def test_command_line_end_to_end(sqlite_database: str) -> None:
    """O script roda de verdade, como um operador rodaria, contra um banco local."""
    missing = _cli("--status")
    assert missing.returncode == 1 and "DATABASE_URL" in missing.stdout

    status = _cli("--status", env_url=sqlite_database)
    assert status.returncode == 0, status.stderr
    assert "chaves de API ativas ... 2" in status.stdout

    # Sem terminal e sem --confirmar: simulação.
    dry = _cli("--tudo", "--modo", "maintenance", "--database-url", sqlite_database)
    assert dry.returncode == 2 and "SIMULAÇÃO" in dry.stdout

    done = _cli("--tudo", "--modo", "maintenance", "--confirmar", CONFIRM, env_url=sqlite_database)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Chaves de API revogadas: 2" in done.stdout
    assert "chaves de API ativas ... 0" in done.stdout
    assert "modo da API ............ maintenance" in done.stdout

    again = _cli("--tudo", "--modo", "maintenance", "--confirmar", CONFIRM, env_url=sqlite_database)
    assert again.returncode == 0 and "Chaves de API revogadas: 0" in again.stdout

    engine = create_async_engine(sqlite_database)
    async with engine.connect() as conn:
        state = (await conn.execute(select(SecurityState))).one()
        assert state.maintenance_mode == "maintenance" and state.session_epoch == 2
        assert (await conn.execute(select(ApiKey).where(ApiKey.is_revoked.is_(False)))).all() == []
    await engine.dispose()
