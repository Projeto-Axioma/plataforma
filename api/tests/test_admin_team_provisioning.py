from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import auth as auth_module
from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.team import TeamProfile, TeamProfileStatus, TeamSection
from app.models.user import AuthProvider, User, UserRole


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


class _GoogleOAuthStub:
    def __init__(self, email: str, sub: str, name: str) -> None:
        self.email = email
        self.sub = sub
        self.name = name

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
                return _Response({"access_token": "tok"})

            async def get(self, *args: object, **kwargs: object) -> _Response:
                return _Response(
                    {
                        "email": stub.email,
                        "email_verified": True,
                        "sub": stub.sub,
                        "name": stub.name,
                        "hd": "impatech.edu.br",
                    }
                )

        monkeypatch.setattr(auth_module.httpx, "AsyncClient", _AsyncClient)


async def test_admin_create_user_validation_and_audit(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    for role in (UserRole.PUBLICO, UserRole.ALUNO, UserRole.MEMBRO, UserRole.SUPERVISOR):
        await _login(client, role)
        forbidden = await client.post(
            "/api/v1/admin/users",
            json={"email": "novo@impatech.edu.br", "role": "MEMBRO"},
        )
        assert forbidden.status_code == 403

    await _login(client, UserRole.ADM)

    bad_domain = await client.post(
        "/api/v1/admin/users",
        json={"email": "pessoal@gmail.com", "role": "MEMBRO"},
    )
    assert bad_domain.status_code == 400

    for bad_role in ("PUBLICO", "ALUNO"):
        resp = await client.post(
            "/api/v1/admin/users",
            json={"email": "aluno.ext@impatech.edu.br", "role": bad_role},
        )
        assert resp.status_code == 400

    active_resp = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "  Prof.Novo@IMPATECH.EDU.BR ",
            "full_name": "  Prof   Novo  ",
            "role": "MEMBRO",
            "is_active": True,
        },
    )
    assert active_resp.status_code == 201, active_resp.text
    active_user = active_resp.json()
    assert active_user["email"] == "prof.novo@impatech.edu.br"
    assert active_user["full_name"] == "Prof Novo"
    assert active_user["role"] == "MEMBRO"
    assert active_user["is_active"] is True
    assert active_user["auth_provider"] == "google"

    inactive_resp = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "ex.integrante@impatech.edu.br",
            "role": "MEMBRO",
            "is_active": False,
        },
    )
    assert inactive_resp.status_code == 201, inactive_resp.text
    assert inactive_resp.json()["full_name"] == "ex.integrante"
    assert inactive_resp.json()["is_active"] is False

    sup_resp = await client.post(
        "/api/v1/admin/users",
        json={"email": "coord@impatech.edu.br", "role": "SUPERVISOR"},
    )
    assert sup_resp.status_code == 201, sup_resp.text
    assert sup_resp.json()["role"] == "SUPERVISOR"

    dup_resp = await client.post(
        "/api/v1/admin/users",
        json={"email": "prof.novo@impatech.edu.br", "role": "MEMBRO"},
    )
    assert dup_resp.status_code == 409

    async with db_session_factory() as session:
        logs = (
            await session.execute(
                select(AuditLog).where(AuditLog.action == "admin.user_created")
            )
        ).scalars().all()
    assert len(logs) == 3
    for log in logs:
        assert "email" not in (log.metadata_json or {})


async def test_preregistered_member_oauth_login_active_and_inactive(
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    oauth_settings = Settings(
        app_env="development",
        database_url="sqlite+aiosqlite:///:memory:",
        jwt_secret_key="test-secret-key-with-at-least-32-characters-long",
        dev_auth_bypass=True,
        allowed_origins="http://localhost:5000",
        frontend_url="http://localhost:5000",
        google_oauth_client_id="client-id",
        google_oauth_client_secret="client-secret",
        google_oauth_redirect_uri="http://testserver/api/v1/auth/google/callback",
        institutional_email_domain="impatech.edu.br",
    )
    app = create_app(settings_override=oauth_settings)

    async def override_get_db():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    async with db_session_factory() as session:
        session.add_all(
            [
                User(
                    email="ativo@impatech.edu.br",
                    full_name="Ativo",
                    password_hash=None,
                    role=UserRole.MEMBRO,
                    auth_provider=AuthProvider.GOOGLE,
                    google_sub=None,
                    is_active=True,
                ),
                User(
                    email="inativo@impatech.edu.br",
                    full_name="Inativo",
                    password_hash=None,
                    role=UserRole.MEMBRO,
                    auth_provider=AuthProvider.GOOGLE,
                    google_sub=None,
                    is_active=False,
                ),
            ]
        )
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as oauth_client:
        _GoogleOAuthStub("ativo@impatech.edu.br", "sub-ativo", "Ativo Nome").install(monkeypatch)
        start = await oauth_client.get("/api/v1/auth/google/start", follow_redirects=False)
        binding = start.cookies["axioma_oauth_binding"]
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        cb = await oauth_client.get(
            f"/api/v1/auth/google/callback?code=ok&state={state}",
            headers={"Cookie": f"axioma_oauth_binding={binding}"},
            follow_redirects=False,
        )
        assert cb.status_code in {302, 307}
        assert "ticket=" in cb.headers["location"]

        _GoogleOAuthStub("inativo@impatech.edu.br", "sub-inativo", "Inativo").install(monkeypatch)
        start2 = await oauth_client.get("/api/v1/auth/google/start", follow_redirects=False)
        binding2 = start2.cookies["axioma_oauth_binding"]
        state2 = parse_qs(urlparse(start2.headers["location"]).query)["state"][0]
        cb2 = await oauth_client.get(
            f"/api/v1/auth/google/callback?code=ok&state={state2}",
            headers={"Cookie": f"axioma_oauth_binding={binding2}"},
            follow_redirects=False,
        )
        assert cb2.status_code in {302, 307}
        assert "erro=conta_inativa" in cb2.headers["location"]


async def test_team_profile_publish_and_retroactive_sync_provisioning(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _login(client, UserRole.ADM)

    async def _create_profile(
        *,
        slug: str,
        name: str,
        email: str | None,
        section: TeamSection,
        status: TeamProfileStatus = TeamProfileStatus.PENDENTE,
    ) -> str:
        async with db_session_factory() as session:
            profile = TeamProfile(
                slug=slug,
                display_name=name,
                contact_email=email,
                section=section,
                headline="Headline",
                roles=[],
                periods=["2027.1"],
                axioma_bio="Atuação no Axioma.",
                current_bio="",
                status=status,
                consent_at=utc_now(),
                display_order=100,
                photos=[],
            )
            session.add(profile)
            await session.commit()
            return str(profile.id)

    prof_id = await _create_profile(
        slug="prof-ativo",
        name="Docente Ativo",
        email="docente.ativo@impatech.edu.br",
        section=TeamSection.PROFESSORES,
    )
    ex_id = await _create_profile(
        slug="ex-membro-1",
        name="Ex Integrante",
        email="ex.membro@impatech.edu.br",
        section=TeamSection.EX_MEMBROS,
    )
    coord_id = await _create_profile(
        slug="coord-1",
        name="Coordenação Nova",
        email="coord.nova@impatech.edu.br",
        section=TeamSection.COORDENACAO,
    )
    gmail_id = await _create_profile(
        slug="externo-1",
        name="Pessoa Externa",
        email="pessoa@gmail.com",
        section=TeamSection.PROFESSORES,
    )
    async with db_session_factory() as session:
        existing_adm = User(
            email="adm.existente@impatech.edu.br",
            full_name="ADM Existente",
            password_hash=None,
            role=UserRole.ADM,
            auth_provider=AuthProvider.GOOGLE,
            google_sub="sub-adm-existente",
            is_active=True,
        )
        session.add(existing_adm)
        await session.commit()

    existing_adm_id = await _create_profile(
        slug="adm-existente",
        name="ADM Existente",
        email="adm.existente@impatech.edu.br",
        section=TeamSection.EX_MEMBROS,
    )

    for pid in (prof_id, ex_id, coord_id, gmail_id, existing_adm_id):
        pub = await client.post(f"/api/v1/admin/equipe/{pid}/publicar")
        assert pub.status_code == 200, pub.text

    # Perfil já publicado antes da feature (testando sincronização retroativa)
    await _create_profile(
        slug="retro-ativo",
        name="Retro Ativo",
        email="retro.ativo@impatech.edu.br",
        section=TeamSection.ORGANIZACAO,
        status=TeamProfileStatus.PUBLICADO,
    )
    await _create_profile(
        slug="retro-inativo",
        name="Retro Inativo",
        email="retro.inativo@impatech.edu.br",
        section=TeamSection.EX_MEMBROS,
        status=TeamProfileStatus.PUBLICADO,
    )

    sync1 = await client.post("/api/v1/admin/equipe/sincronizar-contas")
    assert sync1.status_code == 200, sync1.text
    s1 = sync1.json()
    assert s1["profiles_checked"] == 7
    assert s1["created_active"] == 1
    assert s1["created_inactive"] == 1
    assert s1["already_exists"] == 4
    assert s1["skipped"] == 1

    # Idempotente na segunda execução
    sync2 = await client.post("/api/v1/admin/equipe/sincronizar-contas")
    assert sync2.status_code == 200
    s2 = sync2.json()
    assert s2["created_active"] == 0
    assert s2["created_inactive"] == 0
    assert s2["already_exists"] == 6
    assert s2["skipped"] == 1

    async with db_session_factory() as session:
        users = {
            u.email: u
            for u in (await session.execute(select(User))).scalars().all()
        }

    assert users["docente.ativo@impatech.edu.br"].role == UserRole.MEMBRO
    assert users["docente.ativo@impatech.edu.br"].is_active is True
    assert users["ex.membro@impatech.edu.br"].role == UserRole.MEMBRO
    assert users["ex.membro@impatech.edu.br"].is_active is False
    assert users["coord.nova@impatech.edu.br"].role == UserRole.SUPERVISOR
    assert users["coord.nova@impatech.edu.br"].is_active is True
    assert "pessoa@gmail.com" not in users
    # ADM existente não foi rebaixado nem desativado mesmo em ex_membros
    assert users["adm.existente@impatech.edu.br"].role == UserRole.ADM
    assert users["adm.existente@impatech.edu.br"].is_active is True
    assert users["retro.ativo@impatech.edu.br"].role == UserRole.MEMBRO
    assert users["retro.ativo@impatech.edu.br"].is_active is True
    assert users["retro.inativo@impatech.edu.br"].role == UserRole.MEMBRO
    assert users["retro.inativo@impatech.edu.br"].is_active is False
