import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.security import generate_api_key, hash_api_key, hash_password
from app.db.session import get_db
from app.main import create_app
from app.models.academic import (
    Assessment,
    AssessmentKind,
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    Grade,
    SessionStatus,
)
from app.models.api_key import ApiKey, ApiKeyScope
from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    Course,
    CourseModality,
    GradeLevel,
    SchoolType,
)
from app.models.user import AuthProvider, User, UserRole


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _create_user(
    session: AsyncSession,
    *,
    email: str,
    full_name: str,
    role: UserRole,
    is_active: bool = True,
) -> User:
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password("axioma-test-123"),
        role=role,
        auth_provider=AuthProvider.LOCAL
        if role in (UserRole.PUBLICO, UserRole.ALUNO)
        else AuthProvider.GOOGLE,
        is_active=is_active,
    )
    session.add(user)
    await session.flush()
    return user


async def test_api_keys_lifecycle_rbac_and_revocation(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    assert (await client.get("/api/v1/api-keys")).status_code == 401

    for forbidden in (UserRole.PUBLICO, UserRole.ALUNO):
        await _login(client, forbidden)
        assert (await client.get("/api/v1/api-keys")).status_code == 403
        assert (
            await client.post("/api/v1/api-keys", json={"name": "Minha chave"})
        ).status_code == 403

    # SUPERVISOR: only read_only allowed; blocked from read_write or all_users
    await _login(client, UserRole.SUPERVISOR)
    rw_sup = await client.post(
        "/api/v1/api-keys",
        json={"name": "Supervisor RW", "scope": "read_write"},
    )
    assert rw_sup.status_code == 403
    assert (await client.get("/api/v1/api-keys?all_users=true")).status_code == 403

    sup_create = await client.post(
        "/api/v1/api-keys",
        json={"name": "  Claude   Supervisão ", "scope": "read_only", "expires_in_days": 30},
    )
    assert sup_create.status_code == 201, sup_create.text
    sup_data = sup_create.json()
    sup_plain = sup_data["plain_key"]
    assert sup_plain.startswith("axm_")
    assert sup_data["api_key"]["name"] == "Claude Supervisão"
    assert sup_data["api_key"]["key_prefix"] == sup_plain[:12]

    # Key hash is persisted, never plaintext
    async with db_session_factory() as session:
        stored = (
            await session.execute(
                select(ApiKey).where(ApiKey.id == uuid.UUID(sup_data["api_key"]["id"]))
            )
        ).scalar_one()
        assert stored.key_hash == hash_api_key(sup_plain)
        assert stored.key_hash != sup_plain

    # MEMBRO: creates read_write key, sees only own keys
    await _login(client, UserRole.MEMBRO)
    mem_create = await client.post(
        "/api/v1/api-keys",
        json={"name": "Agente Operação", "scope": "read_write", "expires_in_days": 90},
    )
    assert mem_create.status_code == 201, mem_create.text
    mem_key_id = mem_create.json()["api_key"]["id"]
    mem_plain = mem_create.json()["plain_key"]

    mem_list = await client.get("/api/v1/api-keys")
    assert mem_list.status_code == 200
    assert mem_list.json()["can_manage_all"] is False
    assert [k["id"] for k in mem_list.json()["items"]] == [mem_key_id]
    assert "plain_key" not in mem_list.json()["items"][0]

    # MEMBRO cannot revoke supervisor's key
    assert (
        await client.post(f"/api/v1/api-keys/{sup_data['api_key']['id']}/revoke")
    ).status_code == 403

    # ADM can list all keys and revoke member's key
    await _login(client, UserRole.ADM)
    all_list = await client.get("/api/v1/api-keys?all_users=true")
    assert all_list.status_code == 200
    assert all_list.json()["can_manage_all"] is True
    all_ids = {item["id"] for item in all_list.json()["items"]}
    assert {sup_data["api_key"]["id"], mem_key_id}.issubset(all_ids)

    rev_resp = await client.post(f"/api/v1/api-keys/{mem_key_id}/revoke")
    assert rev_resp.status_code == 200
    assert rev_resp.json()["is_revoked"] is True

    # Revoked key is immediately rejected even without cookies
    client.cookies.clear()
    rejected = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {mem_plain}"},
    )
    assert rejected.status_code == 401


async def test_api_key_auth_scopes_pii_allowlist_and_mcp_endpoints(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    adm = await _login(client, UserRole.ADM)
    adm_id = uuid.UUID(adm["id"])

    student_pii = [
        ("Estudante Privada Uno", "privada.uno@aluno.example"),
        ("Estudante Privado Dois", "privado.dois@aluno.example"),
    ]

    async with db_session_factory() as session:
        edition = Edition(
            code="2028.1",
            title="Edição MCP 2028.1",
            status="inscricoes_abertas",
        )
        session.add(edition)
        await session.flush()

        course = Course(
            edition_id=edition.id,
            slug="mcp-intro-logica",
            name="Introdução à Lógica MCP",
            modality=CourseModality.MINICURSO,
            capacity=25,
            is_active=True,
        )
        session.add(course)
        await session.flush()

        s1 = await _create_user(
            session, email=student_pii[0][1], full_name=student_pii[0][0], role=UserRole.ALUNO
        )
        s2 = await _create_user(
            session, email=student_pii[1][1], full_name=student_pii[1][0], role=UserRole.ALUNO
        )
        for student in (s1, s2):
            session.add(
                Application(
                    edition_id=edition.id,
                    user_id=student.id,
                    modality=CourseModality.MINICURSO,
                    school_name="Escola Sigilosa",
                    school_type=SchoolType.PUBLICA,
                    grade_level=GradeLevel.EM_2,
                    birth_date=date(2010, 4, 15),
                    is_returning_student=False,
                    first_choice_course_id=course.id,
                    assigned_course_id=course.id,
                    status=ApplicationStatus.MATRICULADO,
                )
            )

        cs1 = ClassSession(
            course_id=course.id,
            session_date=date(2028, 3, 4),
            topic="Encontro 1",
            status=SessionStatus.ENCERRADA,
            created_by_id=adm_id,
        )
        cs2 = ClassSession(
            course_id=course.id,
            session_date=date(2028, 3, 11),
            topic="Encontro 2",
            status=SessionStatus.ENCERRADA,
            created_by_id=adm_id,
        )
        session.add_all([cs1, cs2])
        await session.flush()

        # s1: 2/2 -> eligible; s2: 0/2 -> dropout alert (<75%)
        session.add_all(
            [
                AttendanceRecord(
                    session_id=cs1.id,
                    student_user_id=s1.id,
                    status=AttendanceStatus.PRESENTE,
                    method=AttendanceMethod.MANUAL,
                    recorded_by_id=adm_id,
                ),
                AttendanceRecord(
                    session_id=cs2.id,
                    student_user_id=s1.id,
                    status=AttendanceStatus.JUSTIFICADA,
                    method=AttendanceMethod.MANUAL,
                    recorded_by_id=adm_id,
                ),
                AttendanceRecord(
                    session_id=cs1.id,
                    student_user_id=s2.id,
                    status=AttendanceStatus.FALTA,
                    method=AttendanceMethod.MANUAL,
                    recorded_by_id=adm_id,
                ),
                AttendanceRecord(
                    session_id=cs2.id,
                    student_user_id=s2.id,
                    status=AttendanceStatus.FALTA,
                    method=AttendanceMethod.MANUAL,
                    recorded_by_id=adm_id,
                ),
            ]
        )

        asmt = Assessment(
            course_id=course.id,
            title="Teste 1",
            kind=AssessmentKind.TESTE,
            weight=1.0,
            max_score=10.0,
        )
        session.add(asmt)
        await session.flush()
        session.add_all(
            [
                Grade(
                    assessment_id=asmt.id,
                    student_user_id=s1.id,
                    score=9.0,
                    updated_by_id=adm_id,
                ),
                Grade(
                    assessment_id=asmt.id,
                    student_user_id=s2.id,
                    score=3.0,
                    updated_by_id=adm_id,
                ),
            ]
        )

        # Inactive member key and expired key edge cases
        inactive_user = await _create_user(
            session,
            email="inativo@impatech.edu.br",
            full_name="Inativo MCP",
            role=UserRole.MEMBRO,
            is_active=False,
        )
        inactive_plain = "axm_inactive_test_token_0001"
        expired_plain = "axm_expired_test_token_0002"
        session.add_all(
            [
                ApiKey(
                    user_id=inactive_user.id,
                    name="Inativo",
                    key_prefix=inactive_plain[:12],
                    key_hash=hash_api_key(inactive_plain),
                    scope=ApiKeyScope.READ_ONLY,
                    is_revoked=False,
                ),
                ApiKey(
                    user_id=adm_id,
                    name="Expirada",
                    key_prefix=expired_plain[:12],
                    key_hash=hash_api_key(expired_plain),
                    scope=ApiKeyScope.READ_ONLY,
                    is_revoked=False,
                    expires_at=utc_now() - timedelta(minutes=5),
                ),
            ]
        )
        await session.commit()
        edition_id = str(edition.id)
        course_id = str(course.id)

    # Create read_only (SUPERVISOR) and read_write (MEMBRO) keys
    await _login(client, UserRole.SUPERVISOR)
    ro_plain = (
        await client.post("/api/v1/api-keys", json={"name": "Sup RO", "scope": "read_only"})
    ).json()["plain_key"]

    await _login(client, UserRole.MEMBRO)
    rw_plain = (
        await client.post("/api/v1/api-keys", json={"name": "Membro RW", "scope": "read_write"})
    ).json()["plain_key"]

    client.cookies.clear()

    # Inactive & expired check
    assert (
        await client.get("/api/v1/auth/me", headers={"X-API-Key": inactive_plain})
    ).status_code == 403
    assert (
        await client.get("/api/v1/auth/me", headers={"X-API-Key": expired_plain})
    ).status_code == 401

    # Zero-PII & admin route block via API key (even ADM or read_write)
    ro_headers = {"Authorization": f"Bearer {ro_plain}"}
    rw_headers = {"X-API-Key": rw_plain}

    for blocked_path in (
        "/api/v1/admin/selection/applications",
        f"/api/v1/academic/courses/{course_id}/roster",
        f"/api/v1/academic/courses/{course_id}/gradebook",
        "/api/v1/admin/audit-logs",
        "/api/v1/api-keys",
        "/api/v1/extension-hours/export.csv",
    ):
        assert (await client.get(blocked_path, headers=rw_headers)).status_code == 403

    # read_only blocks write endpoints
    assert (
        await client.post(
            "/api/v1/tasks",
            headers=ro_headers,
            json={"edition_id": edition_id, "title": "Bloqueada RO", "category": "aulas_ementas"},
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/extension-hours",
            headers=ro_headers,
            json={
                "edition_id": edition_id,
                "category": "aula",
                "hours": 2,
                "activity_date": "2028-03-04",
            },
        )
    ).status_code == 403

    # Test all 5 zero-PII /api/v1/mcp/* endpoints via Bearer axm_...
    courses_resp = await client.get(
        f"/api/v1/mcp/courses?edition_id={edition_id}", headers=ro_headers
    )
    assert courses_resp.status_code == 200, courses_resp.text
    assert courses_resp.json()["edition_code"] == "2028.1"
    assert courses_resp.json()["courses"][0]["enrolled_count"] == 2

    att_resp = await client.get(
        f"/api/v1/mcp/courses/{course_id}/attendance-summary", headers=ro_headers
    )
    assert att_resp.status_code == 200, att_resp.text
    att_json = att_resp.json()
    # Regulamento 4.2: faltas justificadas fora do cálculo (presenças / (presenças + faltas)).
    assert att_json["attendance_rate_pct"] == 33.3
    assert att_json["eligible_count"] == 1
    assert att_json["dropout_alert_count"] == 1
    assert att_json["alerts"][0]["student_ref"].startswith("ALUNO-")

    grades_resp = await client.get(
        f"/api/v1/mcp/courses/{course_id}/grades-summary", headers=ro_headers
    )
    assert grades_resp.status_code == 200, grades_resp.text
    # Dois alunos com nota (menos de 5): a média seria a de quase uma pessoa só (KEY-05).
    grades_json = grades_resp.json()["grades"]
    assert grades_json["sample_size"] == 2
    assert grades_json["suppressed"] is True
    assert grades_json["mean"] is None
    assert grades_json["median"] is None
    assert grades_json["stddev"] is None
    assert grades_json["buckets"] == []
    assert grades_resp.json()["assessments"][0]["graded_count"] == 2
    assert grades_resp.json()["assessments"][0]["average_score"] is None

    alerts_resp = await client.get(
        f"/api/v1/mcp/dropout-alerts?edition_id={edition_id}", headers=ro_headers
    )
    assert alerts_resp.status_code == 200, alerts_resp.text
    assert alerts_resp.json()["total_alerts"] == 1

    elig_resp = await client.get(
        f"/api/v1/mcp/certificate-eligibility?edition_id={edition_id}", headers=ro_headers
    )
    assert elig_resp.status_code == 200, elig_resp.text
    assert elig_resp.json()["eligible_count"] == 1
    assert elig_resp.json()["pending_count"] == 1

    # Verify zero student PII in all MCP responses
    for resp in (courses_resp, att_resp, grades_resp, alerts_resp, elig_resp):
        for s_name, s_email in student_pii:
            assert s_name not in resp.text
            assert s_email not in resp.text

    # read_write key writes task + patches task + logs extension hours -> audit channel="mcp"
    create_task = await client.post(
        "/api/v1/tasks",
        headers=rw_headers,
        json={
            "edition_id": edition_id,
            "title": "Revisar faltantes via MCP",
            "category": "acompanhamento",
            "priority": "alta",
        },
    )
    assert create_task.status_code == 201, create_task.text
    task_id = create_task.json()["id"]

    patch_task = await client.patch(
        f"/api/v1/tasks/{task_id}",
        headers=rw_headers,
        json={"status": "em_andamento"},
    )
    assert patch_task.status_code == 200
    assert patch_task.json()["status"] == "em_andamento"

    log_hour = await client.post(
        "/api/v1/extension-hours",
        headers=rw_headers,
        json={
            "edition_id": edition_id,
            "task_id": task_id,
            "category": "acompanhamento",
            "hours": "1.5",
            "activity_date": "2028-03-11",
            "notes": "Contato via agente MCP",
        },
    )
    assert log_hour.status_code == 201, log_hour.text

    async with db_session_factory() as session:
        mcp_logs = (
            await session.execute(
                select(AuditLog)
                .where(AuditLog.channel == "mcp")
                .order_by(AuditLog.created_at.asc())
            )
        ).scalars().all()
        actions = {entry.action for entry in mcp_logs}
        assert {"tarefas.criada", "tarefas.atualizada", "horas_extensao.registrada"}.issubset(
            actions
        )


# ----------------------------------------------------------------------------
# T-16 · KEY-02: toda chave nova tem prazo; as antigas sem prazo continuam valendo
# ----------------------------------------------------------------------------


async def test_creating_a_key_without_expiry_is_refused_for_every_role(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    for role in (UserRole.MEMBRO, UserRole.SUPERVISOR, UserRole.ADM):
        await _login(client, role)
        refused = await client.post(
            "/api/v1/api-keys",
            json={"name": f"Sem prazo {role.value}", "expires_in_days": None},
        )
        assert refused.status_code == 422, (role, refused.text)
        message = refused.json()["detail"][0]["msg"]
        assert "prazo de validade" in message
        assert "plain_key" not in refused.text

    # A recusa não deixa chave nenhuma para trás.
    async with db_session_factory() as session:
        assert (await session.execute(select(ApiKey))).scalars().all() == []


@pytest.mark.parametrize("days", [0, -1, 366, 10_000])
async def test_expiry_outside_the_allowed_range_is_refused(client: AsyncClient, days: int) -> None:
    await _login(client, UserRole.ADM)
    resp = await client.post(
        "/api/v1/api-keys", json={"name": "Fora da faixa", "expires_in_days": days}
    )
    assert resp.status_code == 422, resp.text


async def test_expiry_limits_and_default_still_produce_a_deadline(client: AsyncClient) -> None:
    await _login(client, UserRole.ADM)
    for days in (1, 30, 365):
        resp = await client.post(
            "/api/v1/api-keys", json={"name": f"Prazo {days}", "expires_in_days": days}
        )
        assert resp.status_code == 201, resp.text
        expires_at = datetime.fromisoformat(resp.json()["api_key"]["expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        assert timedelta(days=days - 1) < expires_at - datetime.now(UTC) <= timedelta(days=days)

    omitted = await client.post("/api/v1/api-keys", json={"name": "Prazo omitido"})
    assert omitted.status_code == 201, omitted.text
    assert omitted.json()["api_key"]["expires_at"] is not None


async def test_existing_key_without_expiry_keeps_working_and_can_be_revoked(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    member = await _login(client, UserRole.MEMBRO)
    raw_key, key_prefix, key_hash = generate_api_key()
    async with db_session_factory() as session:
        session.add(
            ApiKey(
                user_id=uuid.UUID(member["id"]),
                name="Chave antiga sem prazo",
                key_prefix=key_prefix,
                key_hash=key_hash,
                scope=ApiKeyScope.READ_ONLY,
                is_revoked=False,
                expires_at=None,
            )
        )
        await session.commit()

    # A chave emitida antes da regra continua autenticando, sem cookie de sessão.
    listed = (await client.get("/api/v1/api-keys")).json()["items"]
    assert [item["expires_at"] for item in listed] == [None]
    key_id = listed[0]["id"]
    client.cookies.clear()
    via_key = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {raw_key}"})
    assert via_key.status_code == 200, via_key.text

    # E o dono ainda consegue revogá-la.
    await _login(client, UserRole.MEMBRO)
    assert (await client.post(f"/api/v1/api-keys/{key_id}/revoke")).status_code == 200
    client.cookies.clear()
    after = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {raw_key}"})
    assert after.status_code == 401


# ----------------------------------------------------------------------------
# T-16 · KEY-07: URL pública da API em /auth/config
# ----------------------------------------------------------------------------


def _settings_from_environment(test_settings: Settings, **overrides: object) -> Settings:
    """Monta Settings de novo (com validação), lendo o ambiente e o `.env.local` atuais."""
    data = test_settings.model_dump(exclude={"public_api_url"})
    data.update(overrides)
    return Settings(**data)


async def _auth_config(
    db_session_factory: async_sessionmaker[AsyncSession], settings: Settings
) -> httpx.Response:
    app = create_app(settings_override=settings)

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as api_client:
        return await api_client.get("/api/v1/auth/config")


async def test_auth_config_omits_public_api_url_when_not_configured(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PUBLIC_API_URL", raising=False)
    resp = await _auth_config(db_session_factory, _settings_from_environment(test_settings))
    data = resp.json()
    assert "public_api_url" not in data
    # O restante da resposta não muda.
    assert data["institutional_domain"] == "impatech.edu.br"
    assert data["dev_auth_bypass"] is True


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("https://axioma-api.onrender.com", "https://axioma-api.onrender.com"),
        ("  https://axioma-api.onrender.com/  ", "https://axioma-api.onrender.com"),
        ("https://api.exemplo.org/base/", "https://api.exemplo.org/base"),
        ("http://localhost:5001", "http://localhost:5001"),
        ("http://127.0.0.1:5001/", "http://127.0.0.1:5001"),
        ("http://[::1]:5001", "http://[::1]:5001"),
    ],
)
async def test_auth_config_returns_the_configured_public_api_url(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    configured: str,
    expected: str,
) -> None:
    monkeypatch.setenv("PUBLIC_API_URL", configured)
    resp = await _auth_config(db_session_factory, _settings_from_environment(test_settings))
    assert resp.status_code == 200
    assert resp.json()["public_api_url"] == expected


@pytest.mark.parametrize(
    "configured",
    [
        "javascript:alert(1)",
        "data:text/html,<script>1</script>",
        "ftp://api.exemplo.org",
        "http://api.exemplo.org",  # texto puro fora da máquina local
        "http://localhost.exemplo.org",  # parece local, mas não é
        "https://api.exemplo.org:99999",
        "https://api.exemplo.org/com espaco",
        "https://usuario:senha@api.exemplo.org",
        "https://api.exemplo.org/?token=1",
        "https://api.exemplo.org/#frag",
        "https://",
        "api.exemplo.org",
        "https://api.exemplo.org/" + "a" * 3000,
        "   ",
    ],
)
async def test_auth_config_ignores_an_invalid_public_api_url_without_failing(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    configured: str,
) -> None:
    monkeypatch.setenv("PUBLIC_API_URL", configured)
    # Um valor ruim não pode derrubar a API nem a tela de login, que depende desta rota.
    settings = _settings_from_environment(test_settings)
    assert settings.public_api_url is None
    resp = await _auth_config(db_session_factory, settings)
    assert resp.status_code == 200, resp.text
    assert "public_api_url" not in resp.json()
    assert resp.json()["institutional_domain"] == "impatech.edu.br"


async def test_auth_config_reads_public_api_url_from_env_local_file(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    # Em desenvolvimento a API lê `.env.local`, como o resto da configuração.
    monkeypatch.delenv("PUBLIC_API_URL", raising=False)
    (tmp_path / ".env.local").write_text("PUBLIC_API_URL=https://da-api.exemplo.org/\n")
    monkeypatch.chdir(tmp_path)
    resp = await _auth_config(db_session_factory, _settings_from_environment(test_settings))
    assert resp.json()["public_api_url"] == "https://da-api.exemplo.org"


async def test_auth_config_uses_the_injected_settings_not_the_disk(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    """Revisão externa: a rota usa as Settings do app; não relê ambiente nem disco."""
    monkeypatch.setenv("PUBLIC_API_URL", "https://do-ambiente.exemplo.org")
    (tmp_path / ".env.local").write_text("PUBLIC_API_URL=https://do-arquivo.exemplo.org\n")
    monkeypatch.chdir(tmp_path)
    data = (await client.get("/api/v1/auth/config")).json()
    # `client` foi montado com test_settings, que não tem URL pública.
    assert "public_api_url" not in data
