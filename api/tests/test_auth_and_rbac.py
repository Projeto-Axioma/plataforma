from collections.abc import AsyncGenerator
from uuid import UUID

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.security import create_oauth_exchange_ticket
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.user import UserRole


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
    assert unknown_reset.json()["dev_reset_token"] is None

    # Valid password reset request in dev mode returns token
    reset_req = await client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "aluno.futuro@exemplo.org"},
    )
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["dev_reset_token"]
    assert reset_token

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

    # Promote publico -> MEMBRO then deactivate publico account
    publico_user = next(u for u in items if u["role"] == "PUBLICO")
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

    # Ticket válido para ADM ativo grava cookie de sessão e redireciona para /painel
    valid_ticket = create_oauth_exchange_ticket(adm_id, test_settings)
    ok_resp = await client.get(
        f"/api/v1/auth/google/exchange?ticket={valid_ticket}",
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
    inactive_ticket = create_oauth_exchange_ticket(aluno_id, test_settings)
    inactive_resp = await client.get(
        f"/api/v1/auth/google/exchange?ticket={inactive_ticket}",
        follow_redirects=False,
    )
    assert inactive_resp.status_code == 302
    assert inactive_resp.headers["location"].endswith("/entrar?erro=conta_inativa")
