from collections.abc import AsyncGenerator
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import auth as auth_module
from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_oauth_exchange_ticket,
    create_oauth_state,
    generate_oauth_browser_binding,
    hash_password,
)
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.user import AuthProvider, User, UserRole


async def test_auth_config_exposes_dev_flag_in_dev(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/auth/config")
    assert resp.status_code == 200
    data = resp.json()
    assert data == {
        "google_oauth_enabled": False,
        "dev_auth_bypass": True,
        "institutional_domain": "impatech.edu.br",
    }


async def test_register_forbids_extra_fields_and_prevents_duplicates(client: AsyncClient) -> None:
    bad_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "novo@exemplo.org",
            "full_name": "Candidato Teste",
            "password": "senha-forte-123",
            "role": "ADM",
        },
    )
    assert bad_resp.status_code == 422

    ok_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "Candidato.Teste@Exemplo.org",
            "full_name": "Candidato Teste",
            "password": "senha-forte-123",
        },
    )
    assert ok_resp.status_code == 201
    user = ok_resp.json()["user"]
    assert user["email"] == "candidato.teste@exemplo.org"
    assert user["role"] == UserRole.PUBLICO.value
    assert "axioma_session" in ok_resp.cookies

    dup_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "candidato.teste@exemplo.org",
            "full_name": "Outro Nome",
            "password": "outra-senha-123",
        },
    )
    assert dup_resp.status_code == 409


async def test_login_me_logout_and_password_reset_flow(client: AsyncClient) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "aluno.futuro@exemplo.org",
            "full_name": "Estudante Fictício",
            "password": "senha-inicial-123",
        },
    )
    assert reg.status_code == 201

    me_resp = await client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "aluno.futuro@exemplo.org"

    logout_resp = await client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200

    me_after = await client.get("/api/v1/auth/me")
    assert me_after.status_code == 401

    wrong_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "aluno.futuro@exemplo.org", "password": "errada"},
    )
    assert wrong_login.status_code == 401

    # Neutral response for unknown email
    unknown_reset = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nao.existe@exemplo.org"},
    )
    assert unknown_reset.status_code == 200

    # A known account gets the same answer; the code only reaches the ADM
    reset_req = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "aluno.futuro@exemplo.org"},
    )
    assert reset_req.status_code == 200
    assert reset_req.json() == unknown_reset.json()
    await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    issued = await client.post(
        "/api/v1/admin/password-resets", json={"email": "aluno.futuro@exemplo.org"}
    )
    assert issued.status_code == 200
    reset_token = issued.json()["code"]

    confirm = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "nova-senha-segura-456"},
    )
    assert confirm.status_code == 200

    # Reuse must fail
    reuse = await client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "outra-senha-segura-789"},
    )
    assert reuse.status_code == 400

    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "aluno.futuro@exemplo.org", "password": "senha-inicial-123"},
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "aluno.futuro@exemplo.org", "password": "nova-senha-segura-456"},
    )
    assert new_login.status_code == 200


async def test_dev_login_disabled_outside_development(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    prod_settings = Settings(
        app_env="production",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="production-secret-key-at-least-32-chars-ok",
        owner_emails="dono.plataforma@impatech.edu.br",
        dev_auth_bypass=True,
    )
    assert prod_settings.dev_bypass_enabled is False

    app = create_app(settings_override=prod_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as prod_client:
        resp = await prod_client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
        assert resp.status_code == 404


async def test_rbac_admin_users_and_inactive_block(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    for non_adm_role in [
        UserRole.PUBLICO,
        UserRole.ALUNO,
        UserRole.MEMBRO,
        UserRole.SUPERVISOR,
    ]:
        login = await client.post(
            "/api/v1/auth/dev-login",
            json={"role": non_adm_role.value},
        )
        assert login.status_code == 200
        forbidden = await client.get("/api/v1/admin/users")
        assert forbidden.status_code == 403

    # ADM can list and update accounts
    adm_login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert adm_login.status_code == 200
    adm_id = adm_login.json()["user"]["id"]

    users_resp = await client.get("/api/v1/admin/users")
    assert users_resp.status_code == 200
    items = users_resp.json()["items"]
    assert users_resp.json()["total"] == 5

    # ADM cannot self-deactivate or self-demote
    self_demote = await client.patch(
        f"/api/v1/admin/users/{adm_id}",
        json={"role": "MEMBRO"},
    )
    assert self_demote.status_code == 400
    self_disable = await client.patch(
        f"/api/v1/admin/users/{adm_id}",
        json={"is_active": False},
    )
    assert self_disable.status_code == 400

    # Promote publico -> MEMBRO then deactivate publico account. Perfis da equipe só vão
    # para contas do Google (AUT-08), então a conta de teste passa a ser dessa origem.
    publico_user = next(u for u in items if u["role"] == "PUBLICO")
    await db_session.execute(
        update(User)
        .where(User.id == UUID(publico_user["id"]))
        .values(auth_provider=AuthProvider.GOOGLE)
    )
    await db_session.commit()
    patch_resp = await client.patch(
        f"/api/v1/admin/users/{publico_user['id']}",
        json={"role": "MEMBRO", "is_active": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["role"] == "MEMBRO"
    assert patch_resp.json()["is_active"] is False

    # Verify audit trail recorded
    audit_res = await db_session.execute(
        select(AuditLog).where(AuditLog.action == "admin.user_update")
    )
    logs = list(audit_res.scalars().all())
    assert len(logs) == 1
    assert logs[0].target == publico_user["id"]

    # Deactivated account cannot log in
    disabled_login = await client.post(
        "/api/v1/auth/login",
        json={"email": publico_user["email"], "password": "axioma-dev-password"},
    )
    assert disabled_login.status_code == 403

    # Google OAuth unconfigured returns 503 clearly
    oauth_start = await client.get("/api/v1/auth/google/start")
    assert oauth_start.status_code == 503


async def test_inactive_user_session_cookie_is_rejected_on_me(client: AsyncClient) -> None:
    aluno_login = await client.post("/api/v1/auth/dev-login", json={"role": "ALUNO"})
    assert aluno_login.status_code == 200
    aluno_id = aluno_login.json()["user"]["id"]
    aluno_token = aluno_login.cookies["axioma_session"]

    adm_login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert adm_login.status_code == 200
    disable_resp = await client.patch(
        f"/api/v1/admin/users/{aluno_id}",
        json={"is_active": False},
    )
    assert disable_resp.status_code == 200

    # Session held by deactivated student must fail /me with 403
    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Cookie": f"axioma_session={aluno_token}"},
    )
    assert me_resp.status_code == 403


async def test_session_endpoint_silent_unauthenticated_and_active_flow(client: AsyncClient) -> None:
    anon_resp = await client.get("/api/v1/auth/session")
    assert anon_resp.status_code == 200
    assert anon_resp.json() == {"authenticated": False, "user": None}

    adm_login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert adm_login.status_code == 200

    active_resp = await client.get("/api/v1/auth/session")
    assert active_resp.status_code == 200
    data = active_resp.json()
    assert data["authenticated"] is True
    assert data["user"]["role"] == "ADM"

    logout_resp = await client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200

    after_logout = await client.get("/api/v1/auth/session")
    assert after_logout.status_code == 200
    assert after_logout.json() == {"authenticated": False, "user": None}


async def test_google_oauth_exchange_sets_cookie_and_validates_ticket(
    client: AsyncClient,
    test_settings: Settings,
) -> None:
    adm_login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert adm_login.status_code == 200
    adm_id = UUID(adm_login.json()["user"]["id"])

    aluno_login = await client.post("/api/v1/auth/dev-login", json={"role": "ALUNO"})
    assert aluno_login.status_code == 200
    aluno_id = UUID(aluno_login.json()["user"]["id"])

    await client.post("/api/v1/auth/logout")

    # Ticket inválido redireciona com erro
    bad_resp = await client.get(
        "/api/v1/auth/google/exchange?ticket=invalido",
        follow_redirects=False,
    )
    assert bad_resp.status_code == 302
    assert bad_resp.headers["location"].endswith("/entrar?erro=oauth_estado_invalido")

    # Ticket válido para ADM ativo, no navegador que iniciou o login, grava cookie de
    # sessão e redireciona para /painel
    binding_value, binding_hash = generate_oauth_browser_binding()
    valid_ticket = create_oauth_exchange_ticket(
        adm_id, test_settings, browser_binding_hash=binding_hash
    )
    ok_resp = await client.get(
        f"/api/v1/auth/google/exchange?ticket={valid_ticket}",
        headers={"Cookie": f"axioma_oauth_binding={binding_value}"},
        follow_redirects=False,
    )
    assert ok_resp.status_code == 302
    assert ok_resp.headers["location"] == "http://localhost:5000/painel"
    assert "axioma_session" in ok_resp.cookies

    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Cookie": f"axioma_session={ok_resp.cookies['axioma_session']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["role"] == "ADM"

    # Desativa aluno e confirma que ticket para conta inativa é recusado
    await client.patch(
        f"/api/v1/admin/users/{aluno_id}",
        json={"is_active": False},
        headers={"Cookie": f"axioma_session={ok_resp.cookies['axioma_session']}"},
    )
    inactive_binding_value, inactive_binding_hash = generate_oauth_browser_binding()
    inactive_ticket = create_oauth_exchange_ticket(
        aluno_id, test_settings, browser_binding_hash=inactive_binding_hash
    )
    inactive_resp = await client.get(
        f"/api/v1/auth/google/exchange?ticket={inactive_ticket}",
        headers={"Cookie": f"axioma_oauth_binding={inactive_binding_value}"},
        follow_redirects=False,
    )
    assert inactive_resp.status_code == 302
    assert inactive_resp.headers["location"].endswith("/entrar?erro=conta_inativa")


async def test_institutional_email_blocked_on_local_auth_endpoints(client: AsyncClient) -> None:
    register_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "al.theo.ambrosio@impatech.edu.br",
            "full_name": "Theo Veiga",
            "password": "senha-forte-123",
        },
    )
    assert register_resp.status_code == 400
    detail = register_resp.json()["detail"]
    assert "impatech.edu.br" in detail
    assert "Google" in detail

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "al.theo.ambrosio@impatech.edu.br",
            "password": "senha-forte-123",
        },
    )
    assert login_resp.status_code == 400

    reset_resp = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "al.theo.ambrosio@impatech.edu.br"},
    )
    assert reset_resp.status_code == 400


async def test_google_oauth_callback_reconciles_existing_user_role_and_blocks_unauthorized(
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    oauth_settings = Settings(
        app_env="production",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="production-secret-key-at-least-32-chars-ok",
        google_oauth_client_id="client-id",
        google_oauth_client_secret="client-secret",
        owner_emails="dono.plataforma@impatech.edu.br",
        adm_emails="al.theo.ambrosio@impatech.edu.br",
        membro_emails="manual.adm@impatech.edu.br",
        frontend_url="http://localhost:5000",
    )

    async with db_session_factory() as session:
        session.add_all(
            [
                User(
                    email="al.theo.ambrosio@impatech.edu.br",
                    full_name="Theo Veiga",
                    password_hash=hash_password("senha-qualquer-123"),
                    role=UserRole.PUBLICO,
                    auth_provider=AuthProvider.LOCAL,
                    is_active=True,
                ),
                User(
                    email="nao.autorizado@impatech.edu.br",
                    full_name="Nao Autorizado",
                    password_hash=hash_password("senha-qualquer-123"),
                    role=UserRole.PUBLICO,
                    auth_provider=AuthProvider.LOCAL,
                    is_active=True,
                ),
                User(
                    email="manual.adm@impatech.edu.br",
                    full_name="Admin Manual",
                    password_hash=None,
                    role=UserRole.ADM,
                    auth_provider=AuthProvider.GOOGLE,
                    google_sub="sub-manual",
                    is_active=True,
                ),
            ]
        )
        await session.commit()

    current_userinfo: dict[str, object] = {}

    class _StubResponse:
        def __init__(self, payload: dict[str, object]) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return self._payload

    class _StubAsyncClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "_StubAsyncClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> _StubResponse:
            return _StubResponse({"access_token": "fake-token"})

        async def get(self, *args: object, **kwargs: object) -> _StubResponse:
            return _StubResponse(current_userinfo)

    monkeypatch.setattr(auth_module.httpx, "AsyncClient", _StubAsyncClient)

    app = create_app(settings_override=oauth_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)

    # O callback pode rodar no domínio da API, onde o cookie de vínculo não chega: aqui
    # ele vem sem cookie, e a conferência fica para a troca do ticket.
    _binding_value, binding_hash = generate_oauth_browser_binding()

    async with AsyncClient(transport=transport, base_url="http://testserver") as oauth_client:
        # 1) Usuário pré-existente como PUBLICO em ADM_EMAILS deve ser promovido para ADM
        current_userinfo = {
            "email": "al.theo.ambrosio@impatech.edu.br",
            "email_verified": True,
            "hd": "impatech.edu.br",
            "sub": "sub-theo",
            "name": "Theo Veiga",
        }
        state_theo = create_oauth_state(oauth_settings, browser_binding_hash=binding_hash)
        resp_theo = await oauth_client.get(
            f"/api/v1/auth/google/callback?code=ok&state={state_theo}",
            follow_redirects=False,
        )
        assert resp_theo.status_code == 302
        assert resp_theo.headers["location"].startswith(
            "http://localhost:5000/api/backend/api/v1/auth/google/exchange?ticket="
        )

        # 2) Conta PUBLICO pré-existente fora das listas não pode entrar via Google OAuth
        current_userinfo = {
            "email": "nao.autorizado@impatech.edu.br",
            "email_verified": True,
            "hd": "impatech.edu.br",
            "sub": "sub-unlisted",
            "name": "Nao Autorizado",
        }
        state_unlisted = create_oauth_state(oauth_settings, browser_binding_hash=binding_hash)
        resp_unlisted = await oauth_client.get(
            f"/api/v1/auth/google/callback?code=ok&state={state_unlisted}",
            follow_redirects=False,
        )
        assert resp_unlisted.status_code in {302, 307}
        assert resp_unlisted.headers["location"].endswith("/entrar?erro=nao_autorizado")

        # 3) ADM promovido manualmente não deve ser rebaixado por estar em MEMBRO_EMAILS
        current_userinfo = {
            "email": "manual.adm@impatech.edu.br",
            "email_verified": True,
            "hd": "impatech.edu.br",
            "sub": "sub-manual",
            "name": "Admin Manual",
        }
        state_manual = create_oauth_state(oauth_settings, browser_binding_hash=binding_hash)
        resp_manual = await oauth_client.get(
            f"/api/v1/auth/google/callback?code=ok&state={state_manual}",
            follow_redirects=False,
        )
        assert resp_manual.status_code == 302
        assert resp_manual.headers["location"].startswith(
            "http://localhost:5000/api/backend/api/v1/auth/google/exchange?ticket="
        )

    async with db_session_factory() as verify_session:
        theo_db = (
            await verify_session.execute(
                select(User).where(User.email == "al.theo.ambrosio@impatech.edu.br")
            )
        ).scalar_one()
        assert theo_db.role == UserRole.ADM
        assert theo_db.auth_provider == AuthProvider.GOOGLE
        assert theo_db.password_hash is None
        assert theo_db.google_sub == "sub-theo"

        unlisted_db = (
            await verify_session.execute(
                select(User).where(User.email == "nao.autorizado@impatech.edu.br")
            )
        ).scalar_one()
        assert unlisted_db.role == UserRole.PUBLICO

        manual_db = (
            await verify_session.execute(
                select(User).where(User.email == "manual.adm@impatech.edu.br")
            )
        ).scalar_one()
        assert manual_db.role == UserRole.ADM


async def test_owner_email_is_protected_from_other_adms_and_gets_adm_role(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    owner_settings = Settings(
        app_env="production",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="production-secret-key-at-least-32-chars-ok",
        owner_emails="criador@impatech.edu.br",
        adm_emails="outro.adm@impatech.edu.br",
    )
    assert "criador@impatech.edu.br" in owner_settings.adm_email_set
    assert owner_settings.is_owner_email("criador@impatech.edu.br") is True

    criador = User(
        email="criador@impatech.edu.br",
        full_name="Criador Axioma",
        password_hash=None,
        role=UserRole.ADM,
        auth_provider=AuthProvider.GOOGLE,
        google_sub="sub-criador",
        is_active=True,
    )
    outro_adm = User(
        email="outro.adm@impatech.edu.br",
        full_name="Outro ADM",
        password_hash=None,
        role=UserRole.ADM,
        auth_provider=AuthProvider.GOOGLE,
        google_sub="sub-outro-adm",
        is_active=True,
    )
    async with db_session_factory() as session:
        session.add_all([criador, outro_adm])
        await session.commit()
        await session.refresh(criador)
        await session.refresh(outro_adm)

    app = create_app(settings_override=owner_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)

    outro_token = create_access_token(outro_adm.id, outro_adm.role, owner_settings)
    criador_token = create_access_token(criador.id, criador.role, owner_settings)

    async with AsyncClient(transport=transport, base_url="http://testserver") as api_client:
        list_resp = await api_client.get(
            "/api/v1/admin/users",
            headers={"Cookie": f"axioma_session={outro_token}"},
        )
        assert list_resp.status_code == 200
        items_by_email = {item["email"]: item for item in list_resp.json()["items"]}
        assert items_by_email["criador@impatech.edu.br"]["is_protected_owner"] is True
        assert items_by_email["outro.adm@impatech.edu.br"]["is_protected_owner"] is False

        demote_resp = await api_client.patch(
            f"/api/v1/admin/users/{criador.id}",
            json={"role": "PUBLICO"},
            headers={"Cookie": f"axioma_session={outro_token}"},
        )
        assert demote_resp.status_code == 403

        disable_resp = await api_client.patch(
            f"/api/v1/admin/users/{criador.id}",
            json={"is_active": False},
            headers={"Cookie": f"axioma_session={outro_token}"},
        )
        assert disable_resp.status_code == 403

        owner_action_resp = await api_client.patch(
            f"/api/v1/admin/users/{outro_adm.id}",
            json={"role": "MEMBRO"},
            headers={"Cookie": f"axioma_session={criador_token}"},
        )
        assert owner_action_resp.status_code == 200
        assert owner_action_resp.json()["role"] == "MEMBRO"

    async with db_session_factory() as verify_session:
        criador_db = (
            await verify_session.execute(select(User).where(User.id == criador.id))
        ).scalar_one()
        assert criador_db.role == UserRole.ADM
        assert criador_db.is_active is True
