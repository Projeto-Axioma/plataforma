"""Administração e configuração: AUT-08, AUT-09 e INF-01 (docs/seguranca/auditoria.md)."""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, update
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import admin as admin_module
from app.core.config import Settings
from app.core.security import create_access_token, generate_api_key
from app.db.session import get_db
from app.main import create_app
from app.models.api_key import ApiKey, ApiKeyScope
from app.models.audit import AuditLog
from app.models.user import AuthProvider, User, UserRole

JWT_SECRET = "production-secret-key-at-least-32-chars-ok"
OWNER = "dono.plataforma@impatech.edu.br"
REPO_ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# Configuração (INF-01 e AUT-08)
# ---------------------------------------------------------------------------


@pytest.fixture
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tira do ambiente tudo o que mudaria o padrão da configuração."""
    for name in (
        "APP_ENV",
        "JWT_SECRET_KEY",
        "OWNER_EMAILS",
        "DEV_AUTH_BYPASS",
        "ENABLE_API_DOCS",
        "COOKIE_SECURE",
        "RENDER",
        "RENDER_SERVICE_ID",
        "RAILWAY_ENVIRONMENT",
        "FLY_APP_NAME",
    ):
        monkeypatch.delenv(name, raising=False)


def test_app_env_defaults_to_production(clean_environment: None) -> None:
    assert Settings.model_fields["app_env"].default == "production"

    # Sem APP_ENV nem segredo próprio, a API se recusa a iniciar (e não cai em development
    # com o segredo público do repositório).
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None)

    settings = Settings(
        _env_file=None,
        jwt_secret_key=JWT_SECRET,
        owner_emails=OWNER,
        dev_auth_bypass=True,
    )
    assert settings.app_env == "production"
    assert settings.dev_bypass_enabled is False
    assert settings.api_docs_enabled is False
    assert settings.effective_cookie_secure is True


def test_development_must_be_chosen_explicitly(
    clean_environment: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DEV_AUTH_BYPASS", "true")
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.dev_bypass_enabled is True


@pytest.mark.parametrize("app_env", ["production", "staging"])
@pytest.mark.parametrize("owner_emails", ["", "   ", " , ,"])
def test_owner_emails_required_outside_development(
    clean_environment: None, app_env: str, owner_emails: str
) -> None:
    with pytest.raises(ValueError, match="OWNER_EMAILS"):
        Settings(
            _env_file=None,
            app_env=app_env,
            jwt_secret_key=JWT_SECRET,
            owner_emails=owner_emails,
        )


def test_owner_emails_accepted_and_not_required_in_development(
    clean_environment: None,
) -> None:
    for app_env in ("production", "staging"):
        settings = Settings(
            _env_file=None,
            app_env=app_env,
            jwt_secret_key=JWT_SECRET,
            owner_emails=f" {OWNER.upper()} , outro@impatech.edu.br",
        )
        assert settings.is_owner_email(OWNER) is True
    # Em development a lista pode ficar vazia (contas de teste, sem proprietário).
    assert Settings(_env_file=None, app_env="development").owner_email_set == set()


def test_environments_that_run_the_api_define_app_env_explicitly() -> None:
    """Com o padrão em production, quem precisa de development tem de dizê-lo."""
    compose = REPO_ROOT / "docker-compose.yml"
    render = REPO_ROOT / "render.yaml"
    if not compose.exists() or not render.exists():
        pytest.skip("arquivos de implantação fora da imagem de teste")
    assert "APP_ENV: development" in compose.read_text(encoding="utf-8")
    render_text = render.read_text(encoding="utf-8")
    assert "key: APP_ENV\n        value: production" in render_text


# ---------------------------------------------------------------------------
# Painel de administração (AUT-08 e AUT-09)
# ---------------------------------------------------------------------------


@dataclass
class AdminEnv:
    app: FastAPI
    client: AsyncClient
    settings: Settings
    factory: async_sessionmaker[AsyncSession]


@pytest.fixture
async def env(
    db_session_factory: async_sessionmaker[AsyncSession], test_settings: Settings
) -> AsyncGenerator[AdminEnv]:
    """API sem o seed de desenvolvimento: só existem os usuários que o teste cria."""
    app = create_app(settings_override=test_settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield AdminEnv(app, client, test_settings, db_session_factory)


async def _add_user(
    env: AdminEnv,
    email: str,
    role: UserRole,
    *,
    provider: AuthProvider = AuthProvider.GOOGLE,
    is_active: bool = True,
) -> User:
    async with env.factory() as session:
        user = User(
            email=email,
            full_name=email.split("@")[0],
            password_hash=None,
            role=role,
            auth_provider=provider,
            google_sub=f"sub-{email}" if provider == AuthProvider.GOOGLE else None,
            is_active=is_active,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user


async def _add_key(
    env: AdminEnv,
    user: User,
    name: str = "Chave de teste",
    *,
    scope: ApiKeyScope = ApiKeyScope.READ_ONLY,
) -> str:
    raw, prefix, key_hash = generate_api_key()
    async with env.factory() as session:
        session.add(
            ApiKey(
                user_id=user.id,
                name=name,
                key_prefix=prefix,
                key_hash=key_hash,
                scope=scope,
            )
        )
        await session.commit()
    return raw


async def _load_user(env: AdminEnv, user: User) -> User:
    async with env.factory() as session:
        return (await session.execute(select(User).where(User.id == user.id))).scalar_one()


def _session_headers(env: AdminEnv, user: User) -> dict[str, str]:
    token = create_access_token(
        user.id, user.role, env.settings, session_version=user.session_version
    )
    return {"Cookie": f"{env.settings.cookie_name}={token}"}


async def _patch(env: AdminEnv, actor: User, target: User, **body: object):
    return await env.client.patch(
        f"/api/v1/admin/users/{target.id}",
        json=body,
        headers=_session_headers(env, actor),
    )


async def _me_status(env: AdminEnv, *, key: str | None = None, user: User | None = None) -> int:
    headers = {"X-API-Key": key} if key is not None else _session_headers(env, user)  # type: ignore[arg-type]
    return (await env.client.get("/api/v1/auth/me", headers=headers)).status_code


# --- AUT-08: perfis da equipe só para contas do Google -----------------------


@pytest.mark.parametrize("team_role", ["ADM", "SUPERVISOR", "MEMBRO"])
async def test_team_roles_are_refused_for_local_accounts(env: AdminEnv, team_role: str) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    candidate = await _add_user(
        env, "candidato@exemplo.org", UserRole.PUBLICO, provider=AuthProvider.LOCAL
    )

    resp = await _patch(env, admin, candidate, role=team_role)
    assert resp.status_code == 400
    assert "Google" in resp.json()["detail"]
    # Revisão externa: o login com o Google só aceita quem já está numa lista *_EMAILS,
    # então a mensagem precisa mandar incluir o e-mail antes (e não só "entrar uma vez").
    assert "MEMBRO_EMAILS" in resp.json()["detail"]
    assert (await _load_user(env, candidate)).role == UserRole.PUBLICO

    # Combinar o perfil proibido com outra mudança também não passa.
    combined = await _patch(env, admin, candidate, role=team_role, is_active=False)
    assert combined.status_code == 400
    reloaded = await _load_user(env, candidate)
    assert reloaded.role == UserRole.PUBLICO
    assert reloaded.is_active is True


async def test_local_accounts_can_still_be_student_or_public_and_google_accounts_can_be_team(
    env: AdminEnv,
) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    local = await _add_user(
        env, "candidato@exemplo.org", UserRole.PUBLICO, provider=AuthProvider.LOCAL
    )
    google = await _add_user(env, "pessoa@impatech.edu.br", UserRole.PUBLICO)

    assert (await _patch(env, admin, local, role="ALUNO")).status_code == 200
    assert (await _patch(env, admin, local, role="PUBLICO")).status_code == 200
    for team_role in ("MEMBRO", "SUPERVISOR", "ADM"):
        resp = await _patch(env, admin, google, role=team_role)
        assert resp.status_code == 200
        assert resp.json()["role"] == team_role


async def test_legacy_local_team_account_can_still_be_managed(env: AdminEnv) -> None:
    """Conta local que já tinha perfil da equipe antes da regra: continua administrável."""
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    legacy = await _add_user(
        env, "antigo@impatech.edu.br", UserRole.MEMBRO, provider=AuthProvider.LOCAL
    )

    # Repetir o perfil que já tem não é uma promoção.
    assert (await _patch(env, admin, legacy, role="MEMBRO")).status_code == 200
    # Rebaixar e desativar também seguem funcionando.
    assert (await _patch(env, admin, legacy, is_active=False)).status_code == 200
    assert (await _patch(env, admin, legacy, role="ALUNO")).status_code == 200
    assert (await _load_user(env, legacy)).role == UserRole.ALUNO


# --- AUT-08: último ADM ativo -------------------------------------------------


def _stale_actor(env: AdminEnv, actor: User) -> None:
    """Faz a requisição seguinte valer como a de `actor`, sem olhar o banco.

    Reproduz a corrida em que o ADM foi autenticado, mas outra requisição o rebaixou
    antes de esta chegar à rota. É o único jeito de chegar aqui com um ADM só no banco,
    pois a rota exige um ADM autenticado.
    """
    dependency = admin_module.AdmUser.__metadata__[0].dependency
    env.app.dependency_overrides[dependency] = lambda: actor


@pytest.mark.parametrize(
    "body",
    [{"role": "MEMBRO"}, {"is_active": False}, {"role": "PUBLICO", "is_active": False}],
)
async def test_last_active_admin_cannot_be_demoted_or_deactivated(
    env: AdminEnv, body: dict[str, object]
) -> None:
    only_admin = await _add_user(env, "unico@impatech.edu.br", UserRole.ADM)
    already_demoted = await _add_user(env, "recem.rebaixado@impatech.edu.br", UserRole.MEMBRO)
    _stale_actor(env, already_demoted)

    resp = await env.client.patch(f"/api/v1/admin/users/{only_admin.id}", json=body)
    assert resp.status_code == 409
    assert "única conta ADM ativa" in resp.json()["detail"]

    reloaded = await _load_user(env, only_admin)
    assert reloaded.role == UserRole.ADM
    assert reloaded.is_active is True
    assert reloaded.session_version == 0


async def test_inactive_admins_do_not_count_as_a_spare(env: AdminEnv) -> None:
    only_active = await _add_user(env, "ativo@impatech.edu.br", UserRole.ADM)
    await _add_user(env, "inativo@impatech.edu.br", UserRole.ADM, is_active=False)
    ghost = await _add_user(env, "fantasma@impatech.edu.br", UserRole.MEMBRO)
    _stale_actor(env, ghost)

    resp = await env.client.patch(f"/api/v1/admin/users/{only_active.id}", json={"role": "MEMBRO"})
    assert resp.status_code == 409


async def test_admin_can_be_demoted_when_another_active_admin_remains(env: AdminEnv) -> None:
    first = await _add_user(env, "primeiro@impatech.edu.br", UserRole.ADM)
    second = await _add_user(env, "segundo@impatech.edu.br", UserRole.ADM)

    assert (await _patch(env, first, second, role="SUPERVISOR")).status_code == 200
    assert (await _load_user(env, second)).role == UserRole.SUPERVISOR


async def test_last_admin_rule_does_not_block_other_changes(env: AdminEnv) -> None:
    only_admin = await _add_user(env, "unico@impatech.edu.br", UserRole.ADM)
    ghost = await _add_user(env, "fantasma@impatech.edu.br", UserRole.MEMBRO)
    other = await _add_user(env, "outro@impatech.edu.br", UserRole.MEMBRO)
    _stale_actor(env, ghost)

    # Manter o perfil ADM e a conta ativa não é remover o administrador.
    same = await env.client.patch(
        f"/api/v1/admin/users/{only_admin.id}", json={"role": "ADM", "is_active": True}
    )
    assert same.status_code == 200
    # E rebaixar quem não é ADM não depende da contagem.
    demote_other = await env.client.patch(f"/api/v1/admin/users/{other.id}", json={"role": "ALUNO"})
    assert demote_other.status_code == 200


def test_admin_lock_query_locks_rows_in_a_fixed_order() -> None:
    """O teste roda em SQLite, que ignora a trava; confere o SQL que o PostgreSQL recebe."""
    query = admin_module._locked_active_admin_ids_query(uuid4())
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert sql.rstrip().endswith("FOR UPDATE")
    assert "ORDER BY users.id" in sql
    assert "users.is_active IS true" in sql
    # A conta alvo entra na trava mesmo que a leitura inicial não a mostre como ADM.
    assert "users.id = %(id_1)s" in sql


async def test_target_promoted_to_admin_after_first_read_is_still_protected(
    env: AdminEnv,
) -> None:
    """Revisão externa: a regra do último ADM decide com a conta relida depois da trava.

    A requisição lê o alvo como MEMBRO; antes da trava, outra requisição o promove a ADM e
    rebaixa o ADM que havia. Sem reler depois da trava, o rebaixamento passaria e a
    plataforma ficaria sem nenhum ADM ativo.
    """
    old_admin = await _add_user(env, "antigo.adm@impatech.edu.br", UserRole.ADM)
    target = await _add_user(env, "alvo@impatech.edu.br", UserRole.MEMBRO)
    _stale_actor(env, old_admin)
    raced = False

    async def racing_get_db() -> AsyncGenerator[AsyncSession]:
        async with env.factory() as session:
            original_execute = session.execute

            async def execute_then_lose_race(*args: object, **kwargs: object) -> object:
                nonlocal raced
                result = await original_execute(*args, **kwargs)  # type: ignore[arg-type]
                sql = str(args[0])
                # Só depois da leitura inicial do alvo na rota (sem trava).
                if raced or "FROM users" not in sql or "FOR UPDATE" in sql:
                    return result
                raced = True
                async with env.factory() as other:
                    await other.execute(
                        update(User).where(User.id == target.id).values(role=UserRole.ADM)
                    )
                    await other.execute(
                        update(User).where(User.id == old_admin.id).values(role=UserRole.MEMBRO)
                    )
                    await other.commit()
                return result

            session.execute = execute_then_lose_race  # type: ignore[method-assign]
            yield session

    env.app.dependency_overrides[get_db] = racing_get_db
    resp = await env.client.patch(f"/api/v1/admin/users/{target.id}", json={"role": "ALUNO"})
    assert raced
    assert resp.status_code == 409
    assert "única conta ADM ativa" in resp.json()["detail"]
    reloaded = await _load_user(env, target)
    assert reloaded.role == UserRole.ADM
    assert reloaded.is_active is True


# --- AUT-09: quem perde poder perde as chaves e as sessões -------------------


async def test_demotion_revokes_keys_and_ends_sessions(env: AdminEnv) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    member = await _add_user(env, "saiu@impatech.edu.br", UserRole.MEMBRO)
    bystander = await _add_user(env, "fica@impatech.edu.br", UserRole.MEMBRO)
    first_key = await _add_key(env, member, "Notebook")
    second_key = await _add_key(env, member, "Servidor")
    bystander_key = await _add_key(env, bystander)
    old_session = _session_headers(env, member)

    assert await _me_status(env, key=first_key) == 200
    assert (await env.client.get("/api/v1/auth/me", headers=old_session)).status_code == 200

    resp = await _patch(env, admin, member, role="ALUNO")
    assert resp.status_code == 200
    assert resp.json()["role"] == "ALUNO"

    # As chaves antigas e o cookie antigo morrem; o de outra pessoa não é tocado.
    assert await _me_status(env, key=first_key) == 401
    assert await _me_status(env, key=second_key) == 401
    assert (await env.client.get("/api/v1/auth/me", headers=old_session)).status_code == 401
    assert await _me_status(env, key=bystander_key) == 200
    assert (await _load_user(env, member)).session_version == 1
    assert (await _load_user(env, bystander)).session_version == 0

    async with env.factory() as session:
        keys = (
            (await session.execute(select(ApiKey).where(ApiKey.user_id == member.id)))
            .scalars()
            .all()
        )
        assert len(keys) == 2
        assert all(key.is_revoked and key.revoked_by_id == admin.id for key in keys)
        bystander_keys = (
            (await session.execute(select(ApiKey).where(ApiKey.user_id == bystander.id)))
            .scalars()
            .all()
        )
        assert [key.is_revoked for key in bystander_keys] == [False]

        update_log = (
            await session.execute(select(AuditLog).where(AuditLog.action == "admin.user_update"))
        ).scalar_one()
        assert update_log.target == str(member.id)
        assert update_log.metadata_json["api_keys_revoked"] == 2
        assert update_log.metadata_json["sessions_invalidated"] is True
        actions = set((await session.execute(select(AuditLog.action))).scalars().all())
        assert {"api_keys.mass_revoked", "auth.sessions_invalidated"} <= actions


async def test_deactivation_revokes_keys_and_reactivation_does_not_bring_them_back(
    env: AdminEnv,
) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    supervisor = await _add_user(env, "sup@impatech.edu.br", UserRole.SUPERVISOR)
    key = await _add_key(env, supervisor)
    old_session = _session_headers(env, supervisor)

    assert (await _patch(env, admin, supervisor, is_active=False)).status_code == 200
    assert await _me_status(env, key=key) in (401, 403)

    assert (await _patch(env, admin, supervisor, is_active=True)).status_code == 200
    assert (await _load_user(env, supervisor)).is_active is True
    # Voltou a ser ativa, mas nem a chave nem o cookie de antes voltam a valer.
    assert await _me_status(env, key=key) == 401
    assert (await env.client.get("/api/v1/auth/me", headers=old_session)).status_code == 401
    # Uma sessão nova, com a versão atual, funciona.
    fresh = await _load_user(env, supervisor)
    assert fresh.session_version == 1
    assert await _me_status(env, user=fresh) == 200


@pytest.mark.parametrize(
    ("start", "target"),
    [
        (UserRole.ADM, "SUPERVISOR"),
        (UserRole.ADM, "PUBLICO"),
        (UserRole.SUPERVISOR, "MEMBRO"),
        (UserRole.MEMBRO, "ALUNO"),
        (UserRole.ALUNO, "PUBLICO"),
        # MEMBRO e SUPERVISOR não se comparam: cada um tem permissões que o outro não tem.
        (UserRole.MEMBRO, "SUPERVISOR"),
    ],
)
async def test_every_demotion_revokes_keys(env: AdminEnv, start: UserRole, target: str) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    # Quando `start` é ADM, o `admin` é o outro ADM ativo que torna o rebaixamento possível.
    person = await _add_user(env, "pessoa@impatech.edu.br", start)
    key = await _add_key(env, person)

    assert (await _patch(env, admin, person, role=target)).status_code == 200
    assert await _me_status(env, key=key) == 401
    assert (await _load_user(env, person)).session_version == 1


@pytest.mark.parametrize(
    ("start", "body"),
    [
        (UserRole.ALUNO, {"role": "MEMBRO"}),
        (UserRole.MEMBRO, {"role": "ADM"}),
        (UserRole.SUPERVISOR, {"role": "ADM"}),
        (UserRole.MEMBRO, {"role": "MEMBRO"}),
        (UserRole.MEMBRO, {"is_active": True}),
        (UserRole.MEMBRO, {}),
    ],
)
async def test_promotions_and_no_ops_keep_keys_and_sessions(
    env: AdminEnv, start: UserRole, body: dict[str, object]
) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    person = await _add_user(env, "pessoa@impatech.edu.br", start)
    key = await _add_key(env, person)

    assert (await _patch(env, admin, person, **body)).status_code == 200
    assert await _me_status(env, key=key) == 200
    assert (await _load_user(env, person)).session_version == 0
    async with env.factory() as session:
        revoked = (
            (await session.execute(select(ApiKey.is_revoked).where(ApiKey.user_id == person.id)))
            .scalars()
            .all()
        )
        assert revoked == [False]


async def test_member_moved_to_supervisor_loses_read_write_keys_and_sessions(
    env: AdminEnv,
) -> None:
    """Revisão externa: MEMBRO -> SUPERVISOR perde a escrita; a chave read_write morre."""
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    member = await _add_user(env, "membro@impatech.edu.br", UserRole.MEMBRO)
    key = await _add_key(env, member, scope=ApiKeyScope.READ_WRITE)
    old_session = _session_headers(env, member)
    assert await _me_status(env, key=key) == 200

    resp = await _patch(env, admin, member, role="SUPERVISOR")
    assert resp.status_code == 200
    assert await _me_status(env, key=key) == 401
    assert (await env.client.get("/api/v1/auth/me", headers=old_session)).status_code == 401
    async with env.factory() as session:
        stored = (
            await session.execute(select(ApiKey).where(ApiKey.user_id == member.id))
        ).scalar_one()
        assert stored.scope == ApiKeyScope.READ_WRITE
        assert stored.is_revoked is True


async def test_refused_changes_do_not_revoke_anything(env: AdminEnv) -> None:
    admin = await _add_user(env, "adm@impatech.edu.br", UserRole.ADM)
    legacy = await _add_user(
        env, "antigo@impatech.edu.br", UserRole.MEMBRO, provider=AuthProvider.LOCAL
    )
    key = await _add_key(env, legacy)

    # Perfil proibido para conta local junto de uma desativação: nada é aplicado.
    refused = await _patch(env, admin, legacy, role="SUPERVISOR", is_active=False)
    assert refused.status_code == 400
    assert await _me_status(env, key=key) == 200
    reloaded = await _load_user(env, legacy)
    assert reloaded.session_version == 0
    assert reloaded.is_active is True
