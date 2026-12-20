"""Testes de segurança da autenticação (T-12): AUT-03, AUT-02 (registro), AUT-04, AUT-06."""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import auth as auth_module
from app.core.config import Settings
from app.core.rate_limit import SlidingWindowLimiter, register_limiter
from app.core.security import (
    UsedTicketRegistry,
    create_access_token,
    create_oauth_exchange_ticket,
    create_oauth_state,
    generate_oauth_browser_binding,
    hash_oauth_browser_binding,
    verify_oauth_state,
)
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.user import AuthProvider, User, UserRole

BINDING_COOKIE = "axioma_oauth_binding"
EXCHANGE_PREFIX = "http://localhost:5000/api/backend/api/v1/auth/google/exchange?ticket="
TEAM_EMAIL = "integrante@impatech.edu.br"


def _oauth_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "production",
        "database_url": "sqlite+aiosqlite:///:memory:",
        "jwt_secret_key": "production-secret-key-at-least-32-chars-ok",
        "google_oauth_client_id": "client-id",
        "google_oauth_client_secret": "client-secret",
        "adm_emails": TEAM_EMAIL,
        # Fora de development a T-13 exige OWNER_EMAILS; um endereço à parte
        # evita mudar o papel de TEAM_EMAIL nos fluxos testados.
        "owner_emails": "dono@impatech.edu.br",
        "frontend_url": "http://localhost:5000",
    }
    values.update(overrides)
    return Settings(**values)


def _jwt_claims(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer="axioma-api",
    )


class _GoogleStub:
    """Simula o Google: troca o `code` por um token e devolve o `userinfo` configurado."""

    def __init__(self) -> None:
        self.token_response: dict[str, object] = {"access_token": "fake-token"}
        self.userinfo: dict[str, object] = {
            "email": TEAM_EMAIL,
            "email_verified": True,
            "hd": "impatech.edu.br",
            "sub": "sub-integrante",
            "name": "Integrante Axioma",
        }

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        stub = self

        class _Response:
            def __init__(self, payload: dict[str, object]) -> None:
                self._payload = payload

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict[str, object]:
                return self._payload

        class _AsyncClient:
            def __init__(self, *args: object, **kwargs: object) -> None:
                pass

            async def __aenter__(self) -> "_AsyncClient":
                return self

            async def __aexit__(self, *args: object) -> None:
                return None

            async def post(self, *args: object, **kwargs: object) -> _Response:
                return _Response(stub.token_response)

            async def get(self, *args: object, **kwargs: object) -> _Response:
                return _Response(stub.userinfo)

        monkeypatch.setattr(auth_module.httpx, "AsyncClient", _AsyncClient)


@pytest.fixture
def google(monkeypatch: pytest.MonkeyPatch) -> _GoogleStub:
    stub = _GoogleStub()
    stub.install(monkeypatch)
    return stub


@pytest.fixture
async def oauth_client(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncClient]:
    app = create_app(settings_override=_oauth_settings())

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as api_client:
        yield api_client


async def _start(api_client: AsyncClient) -> tuple[str, str]:
    """Inicia o login e devolve (valor do cookie de vínculo, state enviado ao Google)."""
    resp = await api_client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert resp.status_code in {302, 307}
    binding_value = resp.cookies[BINDING_COOKIE]
    state = parse_qs(urlparse(resp.headers["location"]).query)["state"][0]
    return binding_value, state


async def _callback(api_client: AsyncClient, state: str, *, cookie: str | None = None) -> str:
    headers = {"Cookie": f"{BINDING_COOKIE}={cookie}"} if cookie is not None else {}
    resp = await api_client.get(
        f"/api/v1/auth/google/callback?code=ok&state={state}",
        headers=headers,
        follow_redirects=False,
    )
    assert resp.status_code in {302, 307}
    return resp.headers["location"]


async def _exchange(api_client: AsyncClient, location: str, *, cookie: str | None):
    assert location.startswith(EXCHANGE_PREFIX), location
    ticket = location.removeprefix(EXCHANGE_PREFIX)
    headers = {"Cookie": f"{BINDING_COOKIE}={cookie}"} if cookie is not None else {}
    return await api_client.get(
        f"/api/v1/auth/google/exchange?ticket={ticket}",
        headers=headers,
        follow_redirects=False,
    )


# --- AUT-03: vínculo com o navegador -------------------------------------------------


async def test_google_start_sets_httponly_lax_binding_cookie_hashed_in_state(
    oauth_client: AsyncClient,
) -> None:
    resp = await oauth_client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert resp.status_code in {302, 307}
    assert resp.headers["cache-control"] == "no-store"

    set_cookie = resp.headers["set-cookie"]
    assert set_cookie.startswith(f"{BINDING_COOKIE}=")
    lowered = set_cookie.lower()
    assert "httponly" in lowered
    assert "secure" in lowered
    assert "samesite=lax" in lowered
    assert "path=/" in lowered

    binding_value = resp.cookies[BINDING_COOKIE]
    state = parse_qs(urlparse(resp.headers["location"]).query)["state"][0]
    claims = _jwt_claims(state, _oauth_settings())
    # O state leva só o hash: o valor do cookie não aparece na URL.
    assert claims["bh"] == hash_oauth_browser_binding(binding_value)
    assert binding_value not in resp.headers["location"]


async def test_full_google_flow_in_same_browser_logs_in(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    binding_value, state = await _start(oauth_client)
    # Callback no domínio da API: o cookie de vínculo não chega até ele.
    location = await _callback(oauth_client, state)
    ok = await _exchange(oauth_client, location, cookie=binding_value)
    assert ok.status_code == 302
    assert ok.headers["location"] == "http://localhost:5000/painel"
    assert "axioma_session" in ok.cookies
    # O cookie de vínculo é apagado depois da troca.
    cleared = [h for h in ok.headers.get_list("set-cookie") if h.startswith(BINDING_COOKIE)]
    assert cleared and "max-age=0" in cleared[0].lower()

    me = await oauth_client.get(
        "/api/v1/auth/me",
        headers={"Cookie": f"axioma_session={ok.cookies['axioma_session']}"},
    )
    assert me.status_code == 200
    assert me.json()["user"]["email"] == TEAM_EMAIL


async def test_callback_with_matching_cookie_on_same_domain_is_accepted(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    binding_value, state = await _start(oauth_client)
    location = await _callback(oauth_client, state, cookie=binding_value)
    ok = await _exchange(oauth_client, location, cookie=binding_value)
    assert ok.headers["location"] == "http://localhost:5000/painel"


async def test_exchange_ticket_sent_to_another_browser_is_rejected(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    """Cenário do AUT-03: o atacante manda a URL do próprio ticket a um colega."""
    attacker_binding, state = await _start(oauth_client)
    location = await _callback(oauth_client, state)

    # Navegador da vítima sem o cookie de vínculo.
    no_cookie = await _exchange(oauth_client, location, cookie=None)
    assert no_cookie.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")
    assert "axioma_session" not in no_cookie.cookies

    # Navegador da vítima com o cookie de um login dela mesma, iniciado em paralelo.
    victim_binding, _victim_state = await _start(oauth_client)
    other_cookie = await _exchange(oauth_client, location, cookie=victim_binding)
    assert other_cookie.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")
    assert "axioma_session" not in other_cookie.cookies

    # A recusa não gasta o ticket: o navegador certo ainda entra.
    ok = await _exchange(oauth_client, location, cookie=attacker_binding)
    assert ok.headers["location"] == "http://localhost:5000/painel"


async def test_callback_url_replayed_in_another_browser_yields_unusable_ticket(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    """O atacante manda a URL do callback (code + state dele): o ticket fica preso a ele."""
    _attacker_binding, state = await _start(oauth_client)
    victim_binding, _ = await _start(oauth_client)

    location = await _callback(oauth_client, state)
    resp = await _exchange(oauth_client, location, cookie=victim_binding)
    assert resp.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")
    assert "axioma_session" not in resp.cookies


async def test_callback_with_mismatched_cookie_is_rejected(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    _binding, state = await _start(oauth_client)
    other_binding, _ = generate_oauth_browser_binding()
    location = await _callback(oauth_client, state, cookie=other_binding)
    assert location.endswith("/entrar?erro=oauth_estado_invalido")


async def test_state_without_browser_binding_is_rejected(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    settings = _oauth_settings()
    now = datetime.now(UTC)
    legacy_state = jwt.encode(
        {
            "nonce": "abc",
            "type": "oauth_state",
            "iss": "axioma-api",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    assert verify_oauth_state(legacy_state, settings) is None
    location = await _callback(oauth_client, legacy_state)
    assert location.endswith("/entrar?erro=oauth_estado_invalido")


# --- AUT-03: ticket de uso único ------------------------------------------------------


async def test_exchange_ticket_is_single_use(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    binding_value, state = await _start(oauth_client)
    location = await _callback(oauth_client, state)

    first = await _exchange(oauth_client, location, cookie=binding_value)
    assert first.headers["location"] == "http://localhost:5000/painel"

    # Mesmo navegador, mesmo cookie, dentro dos 60 segundos: recusado.
    replay = await _exchange(oauth_client, location, cookie=binding_value)
    assert replay.status_code == 302
    assert replay.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")
    assert "axioma_session" not in replay.cookies


async def test_ticket_without_jti_or_binding_is_rejected(
    oauth_client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    settings = _oauth_settings()
    async with db_session_factory() as session:
        user = User(
            email=TEAM_EMAIL,
            full_name="Integrante",
            password_hash=None,
            role=UserRole.ADM,
            auth_provider=AuthProvider.GOOGLE,
            google_sub="sub-integrante",
            is_active=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

    now = datetime.now(UTC)
    legacy_ticket = jwt.encode(
        {
            "sub": str(user.id),
            "type": "oauth_exchange",
            "iss": "axioma-api",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=60)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    binding_value, _ = generate_oauth_browser_binding()
    resp = await oauth_client.get(
        f"/api/v1/auth/google/exchange?ticket={legacy_ticket}",
        headers={"Cookie": f"{BINDING_COOKIE}={binding_value}"},
        follow_redirects=False,
    )
    assert resp.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")
    assert "axioma_session" not in resp.cookies

    # Um ticket bem formado, do mesmo usuário, passa (o teste acima não é falso positivo).
    good_value, good_hash = generate_oauth_browser_binding()
    good_ticket = create_oauth_exchange_ticket(user.id, settings, browser_binding_hash=good_hash)
    ok = await oauth_client.get(
        f"/api/v1/auth/google/exchange?ticket={good_ticket}",
        headers={"Cookie": f"{BINDING_COOKIE}={good_value}"},
        follow_redirects=False,
    )
    assert ok.headers["location"] == "http://localhost:5000/painel"


def test_used_ticket_registry_forgets_entries_after_expiry() -> None:
    registry = UsedTicketRegistry()
    assert registry.consume("jti-1", expires_at=100.0, now=10.0) is True
    assert registry.consume("jti-1", expires_at=100.0, now=50.0) is False
    # Depois de expirar, o ticket já seria recusado pela assinatura; a entrada sai da
    # memória para ela não crescer sem limite.
    assert registry.consume("jti-2", expires_at=300.0, now=101.0) is True
    assert "jti-1" not in registry._used


def test_used_ticket_registry_is_bounded_and_never_forgets_a_valid_ticket() -> None:
    registry = UsedTicketRegistry(max_entries=3)
    for index in range(3):
        assert registry.consume(f"jti-{index}", expires_at=1_000.0, now=0.0) is True
    # Cheio de tickets ainda válidos: o novo é recusado em vez de expulsar um antigo,
    # que voltaria a ser aceito.
    for index in range(3, 10):
        assert registry.consume(f"jti-{index}", expires_at=1_000.0, now=0.0) is False
    assert len(registry._used) == 3
    assert registry.consume("jti-0", expires_at=1_000.0, now=1.0) is False
    # Quando os antigos expiram, há espaço de novo.
    assert registry.consume("jti-novo", expires_at=2_000.0, now=1_001.0) is True


# --- AUT-03: declaração `hd` do Google ------------------------------------------------


@pytest.mark.parametrize("hosted_domain", [None, "", "gmail.com", "outro.edu.br"])
async def test_google_account_without_institutional_hd_is_rejected(
    oauth_client: AsyncClient,
    google: _GoogleStub,
    db_session_factory: async_sessionmaker[AsyncSession],
    hosted_domain: str | None,
) -> None:
    """Conta Google pessoal criada com um endereço @impatech.edu.br não tem `hd`."""
    if hosted_domain is None:
        google.userinfo.pop("hd")
    else:
        google.userinfo["hd"] = hosted_domain

    _binding, state = await _start(oauth_client)
    location = await _callback(oauth_client, state)
    assert location.endswith("/entrar?erro=dominio_nao_autorizado")

    async with db_session_factory() as session:
        created = (
            await session.execute(select(User).where(User.email == TEAM_EMAIL))
        ).scalar_one_or_none()
    assert created is None


async def test_google_hd_comparison_ignores_case(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    google.userinfo["hd"] = "IMPATECH.edu.br"
    binding_value, state = await _start(oauth_client)
    location = await _callback(oauth_client, state)
    ok = await _exchange(oauth_client, location, cookie=binding_value)
    assert ok.headers["location"] == "http://localhost:5000/painel"


def _google_id_token(**claims: object) -> str:
    """ID token como o endpoint de token do Google devolve (a assinatura não é conferida)."""
    payload = {"iss": "https://accounts.google.com", "sub": "sub-integrante", **claims}
    return jwt.encode(payload, "chave-de-teste-com-mais-de-32-caracteres!", algorithm="HS256")


async def _login_ends_in_panel(api_client: AsyncClient) -> bool:
    binding_value, state = await _start(api_client)
    location = await _callback(api_client, state)
    if not location.startswith(EXCHANGE_PREFIX):
        assert location.endswith("/entrar?erro=dominio_nao_autorizado"), location
        return False
    ok = await _exchange(api_client, location, cookie=binding_value)
    return ok.headers["location"] == "http://localhost:5000/painel"


async def test_google_hd_is_read_from_the_id_token_when_userinfo_omits_it(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    """A documentação do Google põe `hd` no ID token; o `userinfo` não o promete.

    Se o `userinfo` não trouxer `hd`, o login da equipe não pode ser recusado por isso.
    """
    google.userinfo.pop("hd")
    google.token_response["id_token"] = _google_id_token(hd="impatech.edu.br")
    assert await _login_ends_in_panel(oauth_client) is True


async def test_google_id_token_hd_prevails_over_userinfo(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    google.userinfo["hd"] = "impatech.edu.br"
    google.token_response["id_token"] = _google_id_token(hd="gmail.com")
    assert await _login_ends_in_panel(oauth_client) is False


async def test_google_malformed_id_token_falls_back_to_userinfo_hd(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    google.token_response["id_token"] = "isto-nao-e-um-jwt"
    assert await _login_ends_in_panel(oauth_client) is True

    google.userinfo.pop("hd")
    assert await _login_ends_in_panel(oauth_client) is False


async def test_google_id_token_without_hd_and_userinfo_without_hd_is_rejected(
    oauth_client: AsyncClient,
    google: _GoogleStub,
) -> None:
    google.userinfo.pop("hd")
    google.token_response["id_token"] = _google_id_token(email=TEAM_EMAIL)
    assert await _login_ends_in_panel(oauth_client) is False


# --- AUT-02 / AUT-04: registro --------------------------------------------------------


def _register_payload(email: str) -> dict[str, str]:
    return {"email": email, "full_name": "Candidato Teste", "password": "senha-forte-123"}


async def test_register_is_rate_limited_per_email_and_ip(client: AsyncClient) -> None:
    email = "repetido@exemplo.org"
    first = await client.post("/api/v1/auth/register", json=_register_payload(email))
    assert first.status_code == 201
    await client.post("/api/v1/auth/logout")

    statuses = []
    for _ in range(auth_module.REGISTER_MAX_ATTEMPTS_PER_EMAIL_IP):
        resp = await client.post("/api/v1/auth/register", json=_register_payload(email))
        statuses.append(resp.status_code)
    assert statuses[:-1] == [409] * (auth_module.REGISTER_MAX_ATTEMPTS_PER_EMAIL_IP - 1)
    assert statuses[-1] == 429

    blocked = await client.post("/api/v1/auth/register", json=_register_payload(email))
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1

    # Outros e-mails do mesmo IP continuam podendo se registrar (o par é e-mail + IP).
    other = await client.post("/api/v1/auth/register", json=_register_payload("outro@exemplo.org"))
    assert other.status_code == 201


async def test_register_keeps_409_for_existing_email_until_email_verification(
    client: AsyncClient,
) -> None:
    """Risco aceito (AUT-04): o 409 continua até T-21 trazer o e-mail de confirmação."""
    await client.post("/api/v1/auth/register", json=_register_payload("ja@exemplo.org"))
    await client.post("/api/v1/auth/logout")
    dup = await client.post("/api/v1/auth/register", json=_register_payload("ja@exemplo.org"))
    assert dup.status_code == 409


async def _client_for(
    db_session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> AsyncClient:
    app = create_app(settings_override=settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


async def test_register_enumeration_is_limited_per_ip_when_proxy_is_trusted(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    settings = test_settings.model_copy(update={"trusted_proxy_hops": 1})
    async with db_session_factory() as session:
        for index in range(auth_module.REGISTER_MAX_CONFLICTS_PER_IP + 1):
            session.add(
                User(
                    email=f"aluno{index}@exemplo.org",
                    full_name="Aluno",
                    password_hash=None,
                    role=UserRole.PUBLICO,
                    auth_provider=AuthProvider.LOCAL,
                    is_active=True,
                )
            )
        await session.commit()

    attacker = {"X-Forwarded-For": "203.0.113.9"}
    async with await _client_for(db_session_factory, settings) as api_client:
        for index in range(auth_module.REGISTER_MAX_CONFLICTS_PER_IP):
            resp = await api_client.post(
                "/api/v1/auth/register",
                json=_register_payload(f"aluno{index}@exemplo.org"),
                headers=attacker,
            )
            assert resp.status_code == 409

        # Varredura bloqueada, inclusive para e-mails que não existem (não revela nada).
        blocked = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload(f"aluno{auth_module.REGISTER_MAX_CONFLICTS_PER_IP}@exemplo.org"),
            headers=attacker,
        )
        assert blocked.status_code == 429
        unknown = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload("inexistente@exemplo.org"),
            headers=attacker,
        )
        assert unknown.status_code == 429

        # Outro IP registra normalmente.
        legit = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload("novo.candidato@exemplo.org"),
            headers={"X-Forwarded-For": "198.51.100.20"},
        )
        assert legit.status_code == 201


async def test_register_ip_limit_stays_off_without_trusted_proxy(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    """Sem TRUSTED_PROXY_HOPS, todo mundo tem o IP do proxy: o limite por IP travaria todos."""
    assert test_settings.trusted_proxy_hops == 0
    total = auth_module.REGISTER_MAX_CONFLICTS_PER_IP + 3
    async with db_session_factory() as session:
        for index in range(total):
            session.add(
                User(
                    email=f"turma{index}@exemplo.org",
                    full_name="Aluno",
                    password_hash=None,
                    role=UserRole.PUBLICO,
                    auth_provider=AuthProvider.LOCAL,
                    is_active=True,
                )
            )
        await session.commit()

    async with await _client_for(db_session_factory, test_settings) as api_client:
        for index in range(total):
            resp = await api_client.post(
                "/api/v1/auth/register", json=_register_payload(f"turma{index}@exemplo.org")
            )
            assert resp.status_code == 409
        new = await api_client.post(
            "/api/v1/auth/register", json=_register_payload("nova.turma@exemplo.org")
        )
        assert new.status_code == 201


async def test_register_caps_new_accounts_per_ip_when_proxy_is_trusted(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    """Revisão externa: e-mails inéditos do mesmo IP não criam contas sem limite."""
    settings = test_settings.model_copy(update={"trusted_proxy_hops": 1})
    attacker = {"X-Forwarded-For": "203.0.113.50"}
    async with await _client_for(db_session_factory, settings) as api_client:
        for index in range(auth_module.REGISTER_MAX_ATTEMPTS_PER_IP):
            resp = await api_client.post(
                "/api/v1/auth/register",
                json=_register_payload(f"descartavel{index}@exemplo.org"),
                headers=attacker,
            )
            assert resp.status_code == 201
        blocked = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload("mais.uma@exemplo.org"),
            headers=attacker,
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["retry-after"]) >= 1

        legit = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload("outra.escola@exemplo.org"),
            headers={"X-Forwarded-For": "198.51.100.77"},
        )
        assert legit.status_code == 201

    async with db_session_factory() as session:
        created = await session.scalar(
            select(func.count()).select_from(User).where(User.email.like("descartavel%"))
        )
    assert created == auth_module.REGISTER_MAX_ATTEMPTS_PER_IP


async def test_register_burst_does_not_evict_login_lockout(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Revisão externa: o cadastro não divide a memória (LRU) com os bloqueios de login."""
    tiny = SlidingWindowLimiter(max_keys=2)
    monkeypatch.setattr(auth_module, "login_failure_limiter", tiny)
    settings = test_settings.model_copy(update={"login_max_failures": 2})
    async with await _client_for(db_session_factory, settings) as api_client:
        for _ in range(2):
            resp = await api_client.post(
                "/api/v1/auth/login",
                json={"email": "vitima@exemplo.org", "password": "chute-errado-123"},
            )
            assert resp.status_code == 401
        locked = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "vitima@exemplo.org", "password": "chute-errado-123"},
        )
        assert locked.status_code == 429

        for index in range(5):
            resp = await api_client.post(
                "/api/v1/auth/register",
                json=_register_payload(f"inedito{index}@exemplo.org"),
            )
            assert resp.status_code == 201
            await api_client.post("/api/v1/auth/logout")

        still_locked = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "vitima@exemplo.org", "password": "chute-errado-123"},
        )
        assert still_locked.status_code == 429


async def test_concurrent_register_of_same_email_returns_409(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    """Revisão externa: o segundo de dois cadastros simultâneos recebe 409, não 500."""
    settings = test_settings.model_copy(update={"trusted_proxy_hops": 1})
    app = create_app(settings_override=settings)
    email = "simultaneo@exemplo.org"

    raced = False

    async def racing_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            original_execute = session.execute

            async def execute_then_lose_race(*args: Any, **kwargs: Any) -> Any:
                nonlocal raced
                result = await original_execute(*args, **kwargs)
                if raced or "users.email" not in str(args[0]):
                    return result
                raced = True
                # Logo depois da checagem "e-mail livre?", outro pedido grava a conta.
                async with db_session_factory() as other:
                    other.add(
                        User(
                            email=email,
                            full_name="Outro pedido",
                            password_hash=None,
                            role=UserRole.PUBLICO,
                            auth_provider=AuthProvider.LOCAL,
                            is_active=True,
                        )
                    )
                    await other.commit()
                return result

            session.execute = execute_then_lose_race  # type: ignore[method-assign]
            yield session

    app.dependency_overrides[get_db] = racing_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as api_client:
        resp = await api_client.post(
            "/api/v1/auth/register",
            json=_register_payload(email),
            headers={"X-Forwarded-For": "203.0.113.60"},
        )
    assert raced
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Já existe uma conta cadastrada com este e-mail."
    conflicts = register_limiter.peek(
        "register-conflict-ip:203.0.113.60",
        limit=auth_module.REGISTER_MAX_CONFLICTS_PER_IP,
        window_seconds=60,
    )
    assert conflicts.count == 1


# --- AUT-06: sair de todos os aparelhos ----------------------------------------------


async def test_logout_all_invalidates_every_session_of_the_user(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
) -> None:
    laptop = await client.post("/api/v1/auth/dev-login", json={"role": "MEMBRO"})
    assert laptop.status_code == 200
    laptop_token = laptop.cookies["axioma_session"]
    user_id = laptop.json()["user"]["id"]

    phone = await client.post("/api/v1/auth/dev-login", json={"role": "MEMBRO"})
    phone_token = phone.cookies["axioma_session"]

    other = await client.post("/api/v1/auth/dev-login", json={"role": "SUPERVISOR"})
    other_token = other.cookies["axioma_session"]

    for token in (laptop_token, phone_token):
        me = await client.get("/api/v1/auth/me", headers={"Cookie": f"axioma_session={token}"})
        assert me.status_code == 200

    resp = await client.post(
        "/api/v1/auth/logout-all", headers={"Cookie": f"axioma_session={laptop_token}"}
    )
    assert resp.status_code == 200
    assert resp.json() == {"message": "Sessões encerradas em todos os aparelhos."}
    cleared = [h for h in resp.headers.get_list("set-cookie") if h.startswith("axioma_session=")]
    assert cleared and "max-age=0" in cleared[0].lower()

    for token in (laptop_token, phone_token):
        me = await client.get("/api/v1/auth/me", headers={"Cookie": f"axioma_session={token}"})
        assert me.status_code == 401
        assert me.json()["detail"] == "Sessão encerrada. Entre novamente."

    # Sessões de outras pessoas não são afetadas.
    other_me = await client.get(
        "/api/v1/auth/me", headers={"Cookie": f"axioma_session={other_token}"}
    )
    assert other_me.status_code == 200

    # Um novo login funciona normalmente.
    again = await client.post("/api/v1/auth/dev-login", json={"role": "MEMBRO"})
    again_me = await client.get(
        "/api/v1/auth/me",
        headers={"Cookie": f"axioma_session={again.cookies['axioma_session']}"},
    )
    assert again_me.status_code == 200

    audit = (
        (await db_session.execute(select(AuditLog).where(AuditLog.action == "auth.logout_all")))
        .scalars()
        .all()
    )
    assert [entry.target for entry in audit] == [user_id]


async def test_logout_all_requires_authentication(client: AsyncClient) -> None:
    resp = await client.post("/api/v1/auth/logout-all")
    assert resp.status_code == 401

    forged = create_access_token(uuid4(), UserRole.ADM, _oauth_settings())
    resp_forged = await client.post(
        "/api/v1/auth/logout-all", headers={"Cookie": f"axioma_session={forged}"}
    )
    assert resp_forged.status_code == 401


async def test_simple_logout_is_unchanged(client: AsyncClient) -> None:
    login = await client.post("/api/v1/auth/dev-login", json={"role": "MEMBRO"})
    assert login.status_code == 200
    resp = await client.post("/api/v1/auth/logout")
    assert resp.status_code == 200
    assert resp.json() == {"message": "Sessão encerrada com sucesso."}
    session = await client.get("/api/v1/auth/session")
    assert session.json() == {"authenticated": False, "user": None}


async def test_create_oauth_state_requires_binding_hash() -> None:
    settings = _oauth_settings()
    _value, binding_hash = generate_oauth_browser_binding()
    state = create_oauth_state(settings, browser_binding_hash=binding_hash)
    assert verify_oauth_state(state, settings) == binding_hash
    with pytest.raises(TypeError):
        create_oauth_state(settings)  # type: ignore[call-arg]


# --- Promoção pelo Google encerra as sessões antigas -------------------------------


async def test_role_promotion_through_google_ends_older_sessions(
    oauth_client: AsyncClient,
    google: _GoogleStub,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Uma sessão aberta com o perfil antigo não pode passar a valer com o perfil novo."""
    settings = _oauth_settings()
    async with db_session_factory() as session:
        user = User(
            email=TEAM_EMAIL,
            full_name="Integrante Axioma",
            password_hash=None,
            role=UserRole.PUBLICO,
            auth_provider=AuthProvider.LOCAL,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        user_id = user.id
        version_before = user.session_version
        old_token = create_access_token(
            user.id, user.role, settings, session_version=user.session_version
        )

    old_cookie = {"Cookie": f"axioma_session={old_token}"}
    assert (await oauth_client.get("/api/v1/auth/me", headers=old_cookie)).status_code == 200

    assert await _login_ends_in_panel(oauth_client)

    async with db_session_factory() as session:
        promoted = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        assert promoted.role == UserRole.ADM
        assert promoted.session_version == version_before + 1
    assert (await oauth_client.get("/api/v1/auth/me", headers=old_cookie)).status_code == 401

    # Um login seguinte, sem mudança de perfil, não derruba as sessões abertas.
    assert await _login_ends_in_panel(oauth_client)
    async with db_session_factory() as session:
        same = (await session.execute(select(User).where(User.id == user_id))).scalar_one()
        assert same.session_version == version_before + 1
