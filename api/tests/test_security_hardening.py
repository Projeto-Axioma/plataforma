"""Testes das correções da auditoria de segurança (docs/seguranca/auditoria.md)."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.requests import Request

from app.core.client_info import get_client_ip, network_prefix
from app.core.config import _DEV_FALLBACK_SECRET, Settings
from app.core.emergency import is_write_allowed_in_read_only, strictest_mode
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import (
    API_KEY_PATTERN,
    LEGACY_API_KEY_PATTERN,
    generate_api_key,
    hash_api_key,
    is_well_formed_api_key,
)
from app.db.session import get_db
from app.main import create_app
from app.models.api_key import ApiKey, ApiKeyUsage
from app.models.audit import AuditLog
from app.models.user import User, UserRole
from app.services.incident import (
    invalidate_sessions,
    read_security_status,
    revoke_api_keys,
    set_maintenance_mode,
)
from app.services.seed import ensure_initial_data

JWT_SECRET = "test-secret-key-with-at-least-32-characters-long"


def _settings(tmp_path: Path, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "app_env": "development",
        "database_url": "sqlite+aiosqlite:///:memory:",
        "jwt_secret_key": JWT_SECRET,
        "dev_auth_bypass": True,
        "allowed_origins": "http://localhost:5000",
        "frontend_url": "http://localhost:5000",
        "upload_dir": str(tmp_path / "uploads"),
        # Sem cache: o modo de emergência gravado no banco vale na requisição seguinte.
        "security_state_cache_seconds": 0,
    }
    values.update(overrides)
    return Settings(**values)


@asynccontextmanager
async def _client_for(
    factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> AsyncGenerator[AsyncClient]:
    app = create_app(settings_override=settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with factory() as session:
        await ensure_initial_data(session, settings)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as async_client:
        yield async_client


async def _dev_login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _new_key(client: AsyncClient, *, scope: str = "read_only") -> tuple[str, str]:
    resp = await client.post("/api/v1/api-keys", json={"name": "Agente de teste", "scope": scope})
    assert resp.status_code == 201, resp.text
    return resp.json()["plain_key"], resp.json()["api_key"]["id"]


def _bearer(key: str, ip: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {key}", "User-Agent": "axioma-mcp-teste/1.0"}
    if ip is not None:
        headers["X-Forwarded-For"] = ip
    return headers


# ----------------------------------------------------------------------------
# Formato e armazenamento das chaves
# ----------------------------------------------------------------------------


def test_api_key_format_has_identifiable_prefix_and_checksum() -> None:
    raw_key, prefix, key_hash = generate_api_key()
    assert API_KEY_PATTERN.fullmatch(raw_key)
    assert raw_key.startswith("axm_") and len(raw_key) == 46
    assert prefix == raw_key[:12]
    assert key_hash == hash_api_key(raw_key) and len(key_hash) == 64
    assert is_well_formed_api_key(raw_key)

    tampered = raw_key[:-1] + ("0" if raw_key[-1] != "0" else "1")
    assert not is_well_formed_api_key(tampered)
    assert not is_well_formed_api_key("axm_curta")
    # Chaves antigas (token_urlsafe) têm padrão próprio para os varredores.
    assert LEGACY_API_KEY_PATTERN.fullmatch("axm_" + "a-_" * 14 + "b")


async def test_new_key_defaults_to_short_expiry_and_stores_only_hash(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    resp = await client.post("/api/v1/api-keys", json={"name": "Padrão"})
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["api_key"]["scope"] == "read_only"
    expires_at = datetime.fromisoformat(body["api_key"]["expires_at"])
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    remaining = expires_at - datetime.now(UTC)
    assert timedelta(days=29) < remaining <= timedelta(days=30)

    async with db_session_factory() as session:
        stored = (await session.execute(select(ApiKey))).scalar_one()
        assert stored.key_hash == hash_api_key(body["plain_key"])
        assert body["plain_key"] not in (stored.key_hash, stored.key_prefix, stored.name)


# ----------------------------------------------------------------------------
# Revogação: individual imediata, em massa e por aviso de vazamento
# ----------------------------------------------------------------------------


async def test_individual_revocation_is_immediate(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    key, key_id = await _new_key(client)

    assert (await client.get("/api/v1/auth/me", headers=_bearer(key))).status_code == 200
    assert (await client.post(f"/api/v1/api-keys/{key_id}/revoke")).status_code == 200

    client.cookies.clear()
    # Sem cache entre a revogação e a requisição seguinte.
    for _ in range(3):
        denied = await client.get("/api/v1/auth/me", headers=_bearer(key))
        assert denied.status_code == 401


async def test_mass_revocation_rbac_and_effect(client: AsyncClient) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    member_key, _ = await _new_key(client)
    member_key_2, _ = await _new_key(client)
    member_id = (await client.get("/api/v1/auth/me")).json()["user"]["id"]

    await _dev_login(client, UserRole.SUPERVISOR)
    supervisor_key, _ = await _new_key(client)
    # Quem não é ADM só revoga as próprias chaves.
    assert (
        await client.post("/api/v1/api-keys/revoke-all", json={"all_users": True})
    ).status_code == 403
    assert (
        await client.post("/api/v1/api-keys/revoke-all", json={"user_id": member_id})
    ).status_code == 403

    await _dev_login(client, UserRole.ADM)
    adm_key, _ = await _new_key(client)
    assert (
        await client.post(
            "/api/v1/api-keys/revoke-all", json={"all_users": True, "user_id": member_id}
        )
    ).status_code == 400

    # ADM revoga as chaves de uma pessoa: as demais seguem válidas.
    one_user = await client.post("/api/v1/api-keys/revoke-all", json={"user_id": member_id})
    assert one_user.status_code == 200 and one_user.json()["revoked_count"] == 2
    client.cookies.clear()
    for revoked in (member_key, member_key_2):
        assert (await client.get("/api/v1/auth/me", headers=_bearer(revoked))).status_code == 401
    for alive in (supervisor_key, adm_key):
        assert (await client.get("/api/v1/auth/me", headers=_bearer(alive))).status_code == 200

    # Uma chave de API não pode revogar nada (rota fora da allowlist).
    assert (
        await client.post(
            "/api/v1/api-keys/revoke-all", json={"all_users": True}, headers=_bearer(adm_key)
        )
    ).status_code == 403

    # ADM revoga tudo; repetir é inofensivo (idempotente).
    await _dev_login(client, UserRole.ADM)
    everything = await client.post("/api/v1/api-keys/revoke-all", json={"all_users": True})
    assert everything.status_code == 200 and everything.json()["revoked_count"] == 2
    again = await client.post("/api/v1/api-keys/revoke-all", json={"all_users": True})
    assert again.status_code == 200 and again.json()["revoked_count"] == 0
    client.cookies.clear()
    for revoked in (supervisor_key, adm_key):
        assert (await client.get("/api/v1/auth/me", headers=_bearer(revoked))).status_code == 401


async def test_leak_report_revokes_without_login_and_does_not_reveal_validity(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    key, key_id = await _new_key(client)
    client.cookies.clear()

    unknown = await client.post("/api/v1/api-keys/report-leak", json={"key": generate_api_key()[0]})
    not_a_key = await client.post("/api/v1/api-keys/report-leak", json={"key": "qualquer-coisa"})
    valid = await client.post("/api/v1/api-keys/report-leak", json={"key": key})
    repeated = await client.post("/api/v1/api-keys/report-leak", json={"key": key})
    for resp in (unknown, not_a_key, valid, repeated):
        assert resp.status_code == 200
        assert resp.json() == {"status": "recebido"}

    assert (await client.get("/api/v1/auth/me", headers=_bearer(key))).status_code == 401
    async with db_session_factory() as session:
        stored = (
            await session.execute(select(ApiKey).where(ApiKey.key_prefix == key[:12]))
        ).scalar_one()
        assert stored.is_revoked and stored.revoked_reason == "vazamento_reportado"
        assert str(stored.id) == key_id
        reported = (
            (
                await session.execute(
                    select(AuditLog).where(AuditLog.action == "api_keys.leak_reported")
                )
            )
            .scalars()
            .all()
        )
        assert len(reported) == 1


# ----------------------------------------------------------------------------
# Registro de uso, visão do ADM e detecção de anomalia
# ----------------------------------------------------------------------------


async def test_usage_is_recorded_and_visible_to_owner_and_adm(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, trusted_proxy_hops=1)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.MEMBRO)
        key, key_id = await _new_key(client)
        client.cookies.clear()

        for _ in range(3):
            ok = await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.7"))
            assert ok.status_code == 200
        # A entrada mais à esquerda do X-Forwarded-For é forjável e precisa ser ignorada.
        spoofed = await client.get(
            "/api/v1/auth/me", headers=_bearer(key, "198.51.100.99, 203.0.113.7")
        )
        assert spoofed.status_code == 200

        await _dev_login(client, UserRole.MEMBRO)
        listed = (await client.get("/api/v1/api-keys")).json()["items"][0]
        assert listed["use_count"] == 4
        assert listed["last_used_ip"] == "203.0.113.7"
        assert listed["last_used_user_agent"] == "axioma-mcp-teste/1.0"
        assert listed["origin_count"] == 1
        assert listed["anomaly_count"] == 0

        usage = await client.get(f"/api/v1/api-keys/{key_id}/usage")
        assert usage.status_code == 200
        origins = usage.json()["origins"]
        assert [(o["ip"], o["request_count"]) for o in origins] == [("203.0.113.7", 4)]
        assert origins[0]["network"] == "203.0.0.0/16"

        # Outro integrante não vê o uso; o ADM vê.
        await _dev_login(client, UserRole.SUPERVISOR)
        assert (await client.get(f"/api/v1/api-keys/{key_id}/usage")).status_code == 403
        await _dev_login(client, UserRole.ADM)
        assert (await client.get(f"/api/v1/api-keys/{key_id}/usage")).status_code == 200
        assert (
            await client.get("/api/v1/api-keys/00000000-0000-0000-0000-000000000000/usage")
        ).status_code == 404


async def test_new_network_and_dormant_use_raise_alerts(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, trusted_proxy_hops=1)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.MEMBRO)
        key, key_id = await _new_key(client)
        client.cookies.clear()

        # A primeira origem é a referência: nenhum alerta.
        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.7"))
        ).status_code == 200
        # Mesmo /16: IP novo. Outra rede: rede nova. Os dois seguem funcionando (só alerta).
        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.250.1"))
        ).status_code == 200
        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "198.51.100.20"))
        ).status_code == 200

        # Simula a chave parada há 40 dias.
        async with db_session_factory() as session:
            await session.execute(
                update(ApiKey).values(last_used_at=datetime.now(UTC) - timedelta(days=40))
            )
            await session.commit()
        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.7"))
        ).status_code == 200

        async with db_session_factory() as session:
            alerts = (
                (
                    await session.execute(
                        select(AuditLog)
                        .where(AuditLog.action == "api_keys.anomaly")
                        .order_by(AuditLog.created_at.asc())
                    )
                )
                .scalars()
                .all()
            )
            kinds = [entry.metadata_json["kinds"] for entry in alerts]
            assert kinds == [["ip_novo"], ["rede_nova"], ["uso_apos_inatividade"]]
            assert all(entry.channel == "mcp" for entry in alerts)
            assert all(entry.metadata_json["action_taken"] == "alerta" for entry in alerts)
            stored = (await session.execute(select(ApiKey))).scalar_one()
            assert stored.anomaly_count == 3 and not stored.is_revoked

        await _dev_login(client, UserRole.ADM)
        detail = (await client.get(f"/api/v1/api-keys/{key_id}/usage")).json()
        assert {origin["ip"] for origin in detail["origins"]} == {
            "203.0.113.7",
            "203.0.250.1",
            "198.51.100.20",
        }
        assert len(detail["alerts"]) == 3
        assert detail["api_key"]["last_anomaly_kind"] == "uso_apos_inatividade"


async def test_anomaly_can_revoke_automatically_when_configured(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, trusted_proxy_hops=1, api_key_anomaly_action="revoke")
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.MEMBRO)
        key, _ = await _new_key(client)
        client.cookies.clear()

        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.7"))
        ).status_code == 200
        # IP novo na mesma rede não revoga.
        assert (
            await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.8"))
        ).status_code == 200
        # Rede nova: a própria requisição suspeita já é negada e a chave fica revogada.
        suspicious = await client.get("/api/v1/auth/me", headers=_bearer(key, "198.51.100.20"))
        assert suspicious.status_code == 401
        assert "revogada automaticamente" in suspicious.json()["detail"]
        back_home = await client.get("/api/v1/auth/me", headers=_bearer(key, "203.0.113.7"))
        assert back_home.status_code == 401

        async with db_session_factory() as session:
            stored = (await session.execute(select(ApiKey))).scalar_one()
            assert stored.is_revoked and stored.revoked_reason == "anomalia_detectada"
            kinds = [
                entry.metadata_json["kinds"]
                for entry in (
                    await session.execute(
                        select(AuditLog)
                        .where(AuditLog.action == "api_keys.anomaly")
                        .order_by(AuditLog.created_at.asc())
                    )
                ).scalars()
            ]
            # O uso da chave já revogada também fica registrado.
            assert kinds == [["ip_novo"], ["rede_nova"], ["chave_revogada_em_uso"]]


async def test_origin_tracking_is_bounded(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, trusted_proxy_hops=1, api_key_max_tracked_origins=3)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.MEMBRO)
        key, _ = await _new_key(client)
        client.cookies.clear()
        for last_octet in range(1, 9):
            resp = await client.get(
                "/api/v1/auth/me", headers=_bearer(key, f"203.0.113.{last_octet}")
            )
            assert resp.status_code == 200

        async with db_session_factory() as session:
            rows = (await session.execute(select(ApiKeyUsage))).scalars().all()
            assert len(rows) == 4  # 3 origens + a linha agregada
            overflow = next(row for row in rows if row.ip == "outras-origens")
            assert overflow.request_count == 5


async def test_rate_limit_per_key(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, api_key_rate_limit_per_minute=3)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.MEMBRO)
        key, _ = await _new_key(client)
        other_key, _ = await _new_key(client)
        client.cookies.clear()

        for _ in range(3):
            assert (await client.get("/api/v1/auth/me", headers=_bearer(key))).status_code == 200
        limited = await client.get("/api/v1/auth/me", headers=_bearer(key))
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) >= 1
        # O limite é por chave: a outra chave do mesmo usuário não é afetada.
        assert (await client.get("/api/v1/auth/me", headers=_bearer(other_key))).status_code == 200

        async with db_session_factory() as session:
            alerts = (
                (
                    await session.execute(
                        select(AuditLog).where(AuditLog.action == "api_keys.anomaly")
                    )
                )
                .scalars()
                .all()
            )
            assert [entry.metadata_json["kinds"] for entry in alerts] == [["pico_de_chamadas"]]


# ----------------------------------------------------------------------------
# Sessões: invalidação global, por usuário e compatibilidade com tokens antigos
# ----------------------------------------------------------------------------


async def test_global_session_invalidation_and_relogin(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _dev_login(client, UserRole.ADM)
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    async with db_session_factory() as session:
        assert await invalidate_sessions(session, reason="teste") == 1
        await session.commit()

    denied = await client.get("/api/v1/auth/me")
    assert denied.status_code == 401
    assert (await client.get("/api/v1/auth/session")).json()["authenticated"] is False

    # Quem entra de novo recebe uma sessão da época nova.
    await _dev_login(client, UserRole.ADM)
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_per_user_invalidation_does_not_affect_others(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    async with (
        _client_for(db_session_factory, settings) as member_client,
        _client_for(db_session_factory, settings) as adm_client,
    ):
        member = await _dev_login(member_client, UserRole.MEMBRO)
        await _dev_login(adm_client, UserRole.ADM)

        async with db_session_factory() as session:
            user = (
                await session.execute(select(User).where(User.email == member["email"]))
            ).scalar_one()
            assert await invalidate_sessions(session, user_id=user.id, reason="teste") == 1
            await session.commit()

        assert (await member_client.get("/api/v1/auth/me")).status_code == 401
        assert (await adm_client.get("/api/v1/auth/me")).status_code == 200


async def test_password_reset_ends_existing_sessions(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    credentials = {"email": "candidata@exemplo.org", "password": "senha-inicial-123"}
    async with (
        _client_for(db_session_factory, settings) as stolen_session,
        _client_for(db_session_factory, settings) as owner,
    ):
        assert (
            await stolen_session.post(
                "/api/v1/auth/register", json={**credentials, "full_name": "Candidata Fictícia"}
            )
        ).status_code == 201
        assert (await stolen_session.get("/api/v1/auth/me")).status_code == 200

        token = (
            await owner.post(
                "/api/v1/auth/password-reset/request", json={"email": credentials["email"]}
            )
        ).json()["dev_reset_token"]
        assert (
            await owner.post(
                "/api/v1/auth/password-reset/confirm",
                json={"token": token, "new_password": "senha-nova-segura-456"},
            )
        ).status_code == 200

        assert (await stolen_session.get("/api/v1/auth/me")).status_code == 401
        relogin = await owner.post(
            "/api/v1/auth/login",
            json={"email": credentials["email"], "password": "senha-nova-segura-456"},
        )
        assert relogin.status_code == 200
        assert (await owner.get("/api/v1/auth/me")).status_code == 200


async def test_tokens_issued_before_this_change_remain_valid(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Um JWT sem `sv`/`se` (emitido antes do deploy) segue válido até expirar."""
    user = await _dev_login(client, UserRole.MEMBRO)
    client.cookies.clear()
    now = datetime.now(UTC)
    legacy_token = jwt.encode(
        {
            "sub": user["id"],
            "role": user["role"],
            "type": "session",
            "iss": "axioma-api",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=30)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    headers = {"Authorization": f"Bearer {legacy_token}"}
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200

    async with db_session_factory() as session:
        await invalidate_sessions(session, reason="teste")
        await session.commit()
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401


# ----------------------------------------------------------------------------
# Login: limite de tentativas e enumeração de contas
# ----------------------------------------------------------------------------


async def test_login_is_rate_limited_per_email(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, login_max_failures=3)
    credentials = {"email": "aluno.limite@exemplo.org", "password": "senha-correta-123"}
    async with _client_for(db_session_factory, settings) as client:
        await client.post(
            "/api/v1/auth/register", json={**credentials, "full_name": "Aluno Limite"}
        )
        await client.post("/api/v1/auth/logout")

        for _ in range(3):
            wrong = await client.post(
                "/api/v1/auth/login", json={**credentials, "password": "errada"}
            )
            assert wrong.status_code == 401
        blocked = await client.post("/api/v1/auth/login", json=credentials)
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1

        # Outra conta não é afetada pelo bloqueio desta.
        other = await client.post(
            "/api/v1/auth/login",
            json={"email": "outra.pessoa@exemplo.org", "password": "qualquer-uma"},
        )
        assert other.status_code == 401


async def test_successful_login_clears_failure_count(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, login_max_failures=3)
    credentials = {"email": "aluna.ok@exemplo.org", "password": "senha-correta-123"}
    async with _client_for(db_session_factory, settings) as client:
        await client.post("/api/v1/auth/register", json={**credentials, "full_name": "Aluna Ok"})
        for _ in range(4):
            for _ in range(2):
                assert (
                    await client.post(
                        "/api/v1/auth/login", json={**credentials, "password": "errada"}
                    )
                ).status_code == 401
            assert (await client.post("/api/v1/auth/login", json=credentials)).status_code == 200


async def test_login_does_not_reveal_inactive_account_without_password(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    credentials = {"email": "desativada@exemplo.org", "password": "senha-correta-123"}
    await client.post(
        "/api/v1/auth/register", json={**credentials, "full_name": "Conta Desativada"}
    )
    async with db_session_factory() as session:
        await session.execute(
            update(User).where(User.email == credentials["email"]).values(is_active=False)
        )
        await session.commit()

    wrong = await client.post("/api/v1/auth/login", json={**credentials, "password": "errada"})
    unknown = await client.post(
        "/api/v1/auth/login", json={"email": "inexistente@exemplo.org", "password": "errada"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    # Só quem sabe a senha descobre que a conta foi desativada.
    assert (await client.post("/api/v1/auth/login", json=credentials)).status_code == 403


async def test_password_reset_requests_are_rate_limited(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, password_reset_max_requests=2)
    async with _client_for(db_session_factory, settings) as client:
        payload = {"email": "alguem@exemplo.org"}
        for _ in range(2):
            assert (
                await client.post("/api/v1/auth/password-reset/request", json=payload)
            ).status_code == 200
        assert (
            await client.post("/api/v1/auth/password-reset/request", json=payload)
        ).status_code == 429


# ----------------------------------------------------------------------------
# Modo de emergência
# ----------------------------------------------------------------------------


async def test_read_only_mode_blocks_writes_but_keeps_containment_actions(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.ADM)
        key, key_id = await _new_key(client, scope="read_write")

        async with db_session_factory() as session:
            assert await set_maintenance_mode(session, "read_only", reason="teste") == (
                "off",
                "read_only",
            )
            await session.commit()

        assert (await client.get("/api/v1/auth/me")).status_code == 200
        assert (await client.get("/api/v1/tasks")).status_code == 200
        blocked = await client.post(
            "/api/v1/tasks", json={"title": "Não deve criar", "category": "outros"}
        )
        assert blocked.status_code == 503
        assert blocked.json()["maintenance_mode"] == "read_only"
        assert blocked.headers["Retry-After"]
        assert (await client.post("/api/v1/api-keys", json={"name": "Nova"})).status_code == 503
        # Escrita por chave de API também é barrada.
        assert (
            await client.post(
                "/api/v1/tasks",
                json={"title": "Via agente", "category": "outros"},
                headers=_bearer(key),
            )
        ).status_code == 503

        # Conter o dano continua possível: revogar chaves, sair e entrar.
        assert (await client.post(f"/api/v1/api-keys/{key_id}/revoke")).status_code == 200
        assert (
            await client.post("/api/v1/api-keys/revoke-all", json={"all_users": True})
        ).status_code == 200
        # Revisão externa: encerrar as sessões em todos os aparelhos também é contenção.
        logout_all = await client.post("/api/v1/auth/logout-all")
        assert logout_all.status_code == 200
        assert (await client.get("/api/v1/auth/me")).status_code == 401
        assert (await client.post("/api/v1/auth/logout")).status_code == 200
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "ninguem@exemplo.org", "password": "senha-qualquer"},
        )
        assert login.status_code == 401  # passou pelo modo de emergência e chegou à rota

        async with db_session_factory() as session:
            await set_maintenance_mode(session, "off", reason="fim do teste")
            await session.commit()
        await _dev_login(client, UserRole.ADM)
        assert (await client.post("/api/v1/api-keys", json={"name": "Nova"})).status_code == 201


async def test_maintenance_mode_blocks_everything_except_health(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    async with _client_for(db_session_factory, settings) as client:
        await _dev_login(client, UserRole.ADM)
        async with db_session_factory() as session:
            await set_maintenance_mode(session, "maintenance", reason="teste")
            await session.commit()

        for path in ("/api/v1/auth/me", "/api/v1/editions", "/api/v1/equipe", "/"):
            assert (await client.get(path)).status_code == 503
        assert (
            await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
        ).status_code == 503
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/api/v1/health")).status_code == 200


async def test_maintenance_mode_from_environment_wins(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, maintenance_mode="maintenance")
    async with _client_for(db_session_factory, settings) as client:
        assert (await client.get("/api/v1/editions")).status_code == 503
        assert (await client.get("/health")).status_code == 200
    assert strictest_mode("off", "read_only") == "read_only"
    assert strictest_mode("maintenance", "read_only") == "maintenance"


def test_read_only_write_allowlist_is_narrow() -> None:
    key_id = "0b0e6f0e-1111-2222-3333-444455556666"
    assert is_write_allowed_in_read_only("/api/v1/auth/login")
    assert is_write_allowed_in_read_only("/api/v1/auth/logout-all")
    assert is_write_allowed_in_read_only(f"/api/v1/api-keys/{key_id}/revoke")
    assert is_write_allowed_in_read_only("/api/v1/api-keys/revoke-all/")
    assert not is_write_allowed_in_read_only("/api/v1/api-keys")
    assert not is_write_allowed_in_read_only(f"/api/v1/api-keys/{key_id}/x/revoke")
    assert not is_write_allowed_in_read_only("/api/v1/auth/register")
    assert not is_write_allowed_in_read_only("/api/v1/tasks")


# ----------------------------------------------------------------------------
# Serviço de incidente (o que o kill switch chama)
# ----------------------------------------------------------------------------


async def test_incident_service_is_idempotent_and_audited(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _dev_login(client, UserRole.MEMBRO)
    await _new_key(client)
    await _new_key(client)

    async with db_session_factory() as session:
        before = await read_security_status(session)
        assert (before.active_api_keys, before.maintenance_mode, before.session_epoch) == (
            2,
            "off",
            0,
        )
        assert await revoke_api_keys(session, reason="incidente") == 2
        assert await revoke_api_keys(session, reason="incidente") == 0
        assert await set_maintenance_mode(session, "read_only", reason="incidente") == (
            "off",
            "read_only",
        )
        assert await set_maintenance_mode(session, "read_only", reason="incidente") == (
            "read_only",
            "read_only",
        )
        await session.commit()

        after = await read_security_status(session)
        assert (after.active_api_keys, after.revoked_api_keys) == (0, 2)
        assert after.maintenance_mode == "read_only"

        with pytest.raises(ValueError):
            await set_maintenance_mode(session, "desligado", reason="inválido")

        actions = [
            entry.action
            for entry in (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.action.in_(["api_keys.mass_revoked", "security.maintenance_mode"])
                    )
                )
            ).scalars()
        ]
        # Duas revogações registradas; a mudança de modo, só quando muda de fato.
        assert sorted(actions) == [
            "api_keys.mass_revoked",
            "api_keys.mass_revoked",
            "security.maintenance_mode",
        ]


# ----------------------------------------------------------------------------
# Configuração: login de desenvolvimento, documentação e cabeçalhos
# ----------------------------------------------------------------------------


def test_dev_bypass_cannot_be_enabled_on_hosted_platform(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = {
        "database_url": "sqlite+aiosqlite:///:memory:",
        "jwt_secret_key": JWT_SECRET,
        "owner_emails": "dono.plataforma@impatech.edu.br",
        "dev_auth_bypass": True,
    }
    monkeypatch.delenv("RENDER", raising=False)
    assert Settings(app_env="development", **base).dev_bypass_enabled is True
    assert Settings(app_env="production", **base).dev_bypass_enabled is False
    assert Settings(app_env="staging", **base).dev_bypass_enabled is False

    # APP_ENV esquecido em um serviço do Render: o login de desenvolvimento fica desligado.
    monkeypatch.setenv("RENDER", "true")
    hosted = Settings(app_env="development", **base)
    assert hosted.running_on_managed_host is True
    assert hosted.dev_bypass_enabled is False
    # E o segredo público do repositório é recusado na inicialização.
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            app_env="development",
            database_url="sqlite+aiosqlite:///:memory:",
            jwt_secret_key=_DEV_FALLBACK_SECRET,
        )


_HOST_MARKERS = ("RENDER", "RENDER_SERVICE_ID", "RAILWAY_ENVIRONMENT", "FLY_APP_NAME")


@pytest.mark.parametrize("marker", _HOST_MARKERS)
def test_hosted_platform_with_development_env_gets_production_checks(
    monkeypatch: pytest.MonkeyPatch, marker: str
) -> None:
    """Revisão externa: APP_ENV=development por engano no host não afrouxa as travas."""
    for name in _HOST_MARKERS:
        monkeypatch.delenv(name, raising=False)
    base = {"app_env": "development", "database_url": "sqlite+aiosqlite:///:memory:"}
    owner = "dono.plataforma@impatech.edu.br"

    # Na máquina local, development segue aceitando segredo curto e sem proprietário.
    assert Settings(**base, jwt_secret_key="curto").app_env == "development"

    monkeypatch.setenv(marker, "1")
    with pytest.raises(ValueError, match="JWT_SECRET_KEY.*ambiente hospedado"):
        Settings(**base, jwt_secret_key="curto-demais", owner_emails=owner)
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(**base, jwt_secret_key=_DEV_FALLBACK_SECRET, owner_emails=owner)
    with pytest.raises(ValueError, match="OWNER_EMAILS.*ambiente hospedado"):
        Settings(**base, jwt_secret_key=JWT_SECRET)
    hosted = Settings(**base, jwt_secret_key=JWT_SECRET, owner_emails=owner)
    assert hosted.running_on_managed_host is True


async def test_hosted_platform_disables_dev_login_route(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RENDER", "true")
    # Hospedado, mesmo em development, OWNER_EMAILS é obrigatório (revisão externa).
    settings = _settings(tmp_path, owner_emails="dono.plataforma@impatech.edu.br")
    async with _client_for(db_session_factory, settings) as client:
        assert (
            await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
        ).status_code == 404
        assert (await client.get("/api/v1/auth/config")).json()["dev_auth_bypass"] is False
        # O seed de desenvolvimento também não roda: nenhuma conta de teste é criada.
        async with db_session_factory() as session:
            assert (await session.execute(select(User))).scalars().all() == []


async def test_api_docs_are_hidden_outside_development(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    production = _settings(
        tmp_path,
        app_env="production",
        jwt_secret_key="production-secret-key-at-least-32-chars-ok",
        owner_emails="dono.plataforma@impatech.edu.br",
        dev_auth_bypass=False,
    )
    async with _client_for(db_session_factory, production) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await client.get(path)).status_code == 404
        root = (await client.get("/")).json()
        assert "docs" not in root
        health = await client.get("/health")
        assert health.status_code == 200
        assert health.headers["Strict-Transport-Security"].startswith("max-age=")

    async with _client_for(db_session_factory, _settings(tmp_path)) as client:
        assert (await client.get("/openapi.json")).status_code == 200
        assert (await client.get("/")).json()["docs"] == "/docs"

    opted_in = _settings(
        tmp_path,
        app_env="production",
        jwt_secret_key="production-secret-key-at-least-32-chars-ok",
        owner_emails="dono.plataforma@impatech.edu.br",
        enable_api_docs=True,
    )
    async with _client_for(db_session_factory, opted_in) as client:
        assert (await client.get("/openapi.json")).status_code == 200


async def test_security_headers(client: AsyncClient) -> None:
    anonymous = await client.get("/api/v1/editions")
    assert anonymous.headers["X-Content-Type-Options"] == "nosniff"
    assert anonymous.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Cache-Control" not in anonymous.headers
    assert "Strict-Transport-Security" not in anonymous.headers  # development

    # Nenhuma resposta da API pode executar script nem ser emoldurada na origem do site.
    policy = anonymous.headers["Content-Security-Policy"]
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy
    # A documentação (só em development) carrega scripts e fica fora dessa política.
    docs = await client.get("/docs")
    assert docs.status_code == 200 and "Content-Security-Policy" not in docs.headers

    await _dev_login(client, UserRole.ADM)
    authenticated = await client.get("/api/v1/auth/me")
    assert authenticated.headers["Cache-Control"] == "no-store"


# ----------------------------------------------------------------------------
# Planilhas e documentos: texto de usuário não vira fórmula nem troca a extensão
# ----------------------------------------------------------------------------


def test_user_text_is_neutralized_before_reaching_spreadsheets() -> None:
    from app.services.sheets_sync import export_course_csv, neutralize_formula_text

    for payload in (
        '=HYPERLINK("https://exemplo.invalid/?"&B3,"clique")',
        "+55 21 99999-0000",
        "-2+3",
        "@SUM(A1:A9)",
        "  =1+1",
        "\t=1+1",
    ):
        neutralized = neutralize_formula_text(payload)
        assert neutralized.startswith("'"), payload
        assert neutralized[1] in "=+-@"
    # Texto comum, inclusive com hífen e sinais no meio, sai igual.
    for harmless in ("Maria-Clara de Souza", "aluna@exemplo.org", "P1 - Álgebra", "Nota = 7"):
        assert neutralize_formula_text(harmless) == harmless

    csv_text = export_course_csv(
        [["email", "aluno"], ["a@exemplo.org", neutralize_formula_text("=1+1")]]
    )
    assert "'=1+1" in csv_text


def test_download_filename_always_uses_detected_extension() -> None:
    from app.services.storage import download_filename

    # Extensão coerente com o conteúdo: o nome original é preservado.
    assert download_filename("rg.pdf", "application/pdf") == "rg.pdf"
    assert download_filename("Foto 3x4.JPEG", "image/jpeg") == "Foto 3x4.JPEG"
    assert download_filename("historico.png", "image/png") == "historico.png"
    # Extensão enganosa: prevalece a do tipo detectado pelo conteúdo.
    assert download_filename("RG.html", "application/pdf") == "RG.pdf"
    assert download_filename("instalar.bat", "application/pdf") == "instalar.pdf"
    assert download_filename("foto.pdf.exe", "image/jpeg") == "foto.pdf.jpg"
    assert download_filename("../../etc/passwd", "image/png") == "passwd.png"
    assert download_filename(None, "application/pdf") == "documento.pdf"
    assert download_filename(".html", "application/pdf") == "html.pdf"
    assert download_filename("...", "application/pdf") == "documento.pdf"
    assert download_filename("x.pdf", "text/html") == "documento"


# ----------------------------------------------------------------------------
# Limite de tamanho do corpo (antes da autenticação)
# ----------------------------------------------------------------------------


async def test_oversized_body_is_rejected_before_authentication(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path, max_upload_bytes=4096)
    assert settings.effective_max_request_body_bytes == 4096 + 1024 * 1024
    too_big = b"x" * (settings.effective_max_request_body_bytes + 1)

    async with _client_for(db_session_factory, settings) as client:
        # Visitante sem login: antes, o arquivo inteiro era processado e só então vinha o 401.
        declared = await client.post(
            "/api/v1/enrollments/me/documents",
            data={"doc_type": "identidade"},
            files={"file": ("grande.pdf", too_big, "application/pdf")},
        )
        assert declared.status_code == 413

        # Sem Content-Length (envio em pedaços): cortado quando passa do limite.
        async def chunks() -> AsyncGenerator[bytes]:
            for _ in range(len(too_big) // 65536 + 2):
                yield b"x" * 65536

        streamed = await client.post(
            "/api/v1/auth/login",
            content=chunks(),
            headers={"Content-Type": "application/json"},
        )
        assert streamed.status_code == 413

        # Requisições normais não são afetadas.
        small = await client.post(
            "/api/v1/enrollments/me/documents",
            data={"doc_type": "identidade"},
            files={"file": ("pequeno.pdf", b"%PDF-1.4 pequeno", "application/pdf")},
        )
        assert small.status_code == 401
        assert (await client.get("/health")).status_code == 200

    unlimited = _settings(tmp_path, max_request_body_bytes=0)
    async with _client_for(db_session_factory, unlimited) as client:
        resp = await client.post(
            "/api/v1/enrollments/me/documents",
            data={"doc_type": "identidade"},
            files={"file": ("grande.pdf", too_big, "application/pdf")},
        )
        assert resp.status_code == 401


# ----------------------------------------------------------------------------
# Utilitários
# ----------------------------------------------------------------------------


def _request(headers: dict[str, str], peer: str = "10.0.0.5") -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": (peer, 44321),
        }
    )


def test_client_ip_trusts_forwarded_header_only_up_to_configured_hops(tmp_path: Path) -> None:
    forwarded = {"X-Forwarded-For": "1.2.3.4, 198.51.100.7, 203.0.113.9"}
    assert get_client_ip(_request(forwarded), _settings(tmp_path)) == "10.0.0.5"
    assert get_client_ip(_request(forwarded), _settings(tmp_path, trusted_proxy_hops=1)) == (
        "203.0.113.9"
    )
    assert get_client_ip(_request(forwarded), _settings(tmp_path, trusted_proxy_hops=2)) == (
        "198.51.100.7"
    )
    # Cabeçalho ausente, curto demais ou inválido: volta para o IP da conexão.
    for headers in ({}, {"X-Forwarded-For": "203.0.113.9"}, {"X-Forwarded-For": "a, b, c"}):
        assert get_client_ip(_request(headers), _settings(tmp_path, trusted_proxy_hops=2)) == (
            "10.0.0.5"
        )
    with_port = {"X-Forwarded-For": "203.0.113.9:51234"}
    assert get_client_ip(_request(with_port), _settings(tmp_path, trusted_proxy_hops=1)) == (
        "203.0.113.9"
    )
    assert network_prefix("203.0.113.9") == "203.0.0.0/16"
    assert network_prefix("2001:db8:abcd::1") == "2001:db8::/32"
    assert network_prefix("desconhecido") == "desconhecido"


def test_sliding_window_limiter() -> None:
    limiter = SlidingWindowLimiter(max_keys=2)
    for moment in (0.0, 1.0, 2.0):
        assert limiter.hit("a", limit=3, window_seconds=10, now=moment).allowed
    denied = limiter.hit("a", limit=3, window_seconds=10, now=3.0)
    assert not denied.allowed and denied.retry_after_seconds == 8
    # Tentativas negadas não prolongam o bloqueio.
    assert not limiter.hit("a", limit=3, window_seconds=10, now=9.0).allowed
    assert limiter.hit("a", limit=3, window_seconds=10, now=10.5).allowed

    assert not limiter.peek("a", limit=3, window_seconds=10, now=10.6).allowed
    assert limiter.peek("ausente", limit=3, window_seconds=10, now=10.6).allowed
    # Limite 0 desliga a contagem.
    assert limiter.hit("b", limit=0, window_seconds=10, now=0.0).allowed
    assert limiter.peek("b", limit=0, window_seconds=10, now=0.0).allowed

    # Memória limitada: a chave mais antiga é descartada.
    limiter.hit("c", limit=1, window_seconds=10, now=11.0)
    limiter.hit("d", limit=1, window_seconds=10, now=11.0)
    assert limiter.peek("a", limit=3, window_seconds=10, now=11.0).count == 0
    limiter.reset("c")
    assert limiter.hit("c", limit=1, window_seconds=10, now=11.0).allowed


def test_reset_all_limiters_covers_every_limiter() -> None:
    """Revisão externa: os limitadores das rotas ficam em rate_limit e zeram juntos."""
    from app.api.v1 import exams, selection
    from app.core import rate_limit
    from app.services import attendance

    route_limiters = (
        rate_limit.register_limiter,
        rate_limit.exam_start_limiter,
        rate_limit.application_create_limiter,
        rate_limit.qr_checkin_failure_limiter,
    )
    # As rotas usam as mesmas instâncias registradas em rate_limit.
    assert exams.exam_start_limiter is rate_limit.exam_start_limiter
    assert selection.application_create_limiter is rate_limit.application_create_limiter
    assert attendance.qr_checkin_failure_limiter is rate_limit.qr_checkin_failure_limiter
    for limiter in route_limiters:
        assert limiter.hit("chave", limit=1, window_seconds=60, now=0.0).count == 1
    rate_limit.reset_all_limiters()
    for limiter in route_limiters:
        assert limiter.peek("chave", limit=1, window_seconds=60, now=0.0).count == 0
