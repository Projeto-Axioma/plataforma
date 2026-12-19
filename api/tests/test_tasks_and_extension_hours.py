import csv
import io
from datetime import date

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.models.audit import AuditLog
from app.models.user import AuthProvider, User, UserRole


async def _login(client: AsyncClient, role: UserRole) -> dict:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _create_extra_member(
    factory: async_sessionmaker[AsyncSession],
    *,
    email: str = "docente2@impatech.edu.br",
    full_name: str = "Docente Secundário",
    is_active: bool = True,
) -> User:
    async with factory() as session:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password("axioma-test-123"),
            role=UserRole.MEMBRO,
            auth_provider=AuthProvider.GOOGLE,
            is_active=is_active,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def _audit_actions(factory: async_sessionmaker[AsyncSession]) -> list[AuditLog]:
    async with factory() as session:
        rows = await session.execute(select(AuditLog).order_by(AuditLog.created_at))
        return list(rows.scalars().all())


async def test_task_lifecycle_filters_and_audit(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    extra = await _create_extra_member(db_session_factory)
    adm = await _login(client, UserRole.ADM)

    create_resp = await client.post(
        "/api/v1/tasks",
        json={
            "title": "  Preparar   lista de Álgebra  ",
            "description": "Incluir exercícios sobre quocientes.",
            "category": "aulas_ementas",
            "priority": "alta",
            "due_date": "2027-04-05",
            "external_url": "https://github.com/Projeto-Axioma/aulas",
            "assignee_ids": [adm["id"], str(extra.id)],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    task = create_resp.json()
    assert task["title"] == "Preparar lista de Álgebra"
    assert task["status"] == "a_fazer"
    assert task["completed_at"] is None
    assert len(task["assignees"]) == 2
    assert task["logged_hours_total"] == 0.0

    # Outra tarefa não atribuída ao ADM
    other_resp = await client.post(
        "/api/v1/tasks",
        json={
            "title": "Contato escola parceira",
            "category": "captacao_divulgacao",
            "priority": "media",
            "assignee_ids": [str(extra.id)],
        },
    )
    assert other_resp.status_code == 201

    only_mine = await client.get("/api/v1/tasks", params={"only_mine": "true"})
    assert only_mine.status_code == 200
    assert only_mine.json()["total"] == 1
    assert only_mine.json()["items"][0]["id"] == task["id"]

    by_category = await client.get(
        "/api/v1/tasks", params={"category": "captacao_divulgacao"}
    )
    assert by_category.status_code == 200
    assert by_category.json()["total"] == 1

    # Concluir define completed_at; reabrir limpa completed_at
    done_resp = await client.patch(
        f"/api/v1/tasks/{task['id']}", json={"status": "concluido"}
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["completed_at"] is not None

    not_completed = await client.get(
        "/api/v1/tasks", params={"include_completed": "false"}
    )
    assert not_completed.status_code == 200
    assert [t["title"] for t in not_completed.json()["items"]] == ["Contato escola parceira"]

    by_status = await client.get("/api/v1/tasks", params={"status": "concluido"})
    assert by_status.status_code == 200
    assert [t["id"] for t in by_status.json()["items"]] == [task["id"]]

    reopened = await client.patch(
        f"/api/v1/tasks/{task['id']}", json={"status": "em_andamento"}
    )
    assert reopened.status_code == 200
    assert reopened.json()["completed_at"] is None

    audit = await _audit_actions(db_session_factory)
    actions = [entry.action for entry in audit]
    assert "tarefas.criada" in actions
    assert "tarefas.atualizada" in actions


async def test_validation_rules_for_tasks_and_hours(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    aluno = await _login(client, UserRole.ALUNO)
    inactive_member = await _create_extra_member(
        db_session_factory,
        email="inativo@impatech.edu.br",
        full_name="Ex-Integrante",
        is_active=False,
    )
    await _login(client, UserRole.ADM)

    bad_url = await client.post(
        "/api/v1/tasks",
        json={
            "title": "Link malicioso",
            "category": "tech_plataforma",
            "external_url": "javascript:alert(1)",
        },
    )
    assert bad_url.status_code == 422

    bad_role_assignee = await client.post(
        "/api/v1/tasks",
        json={
            "title": "Atribuir a aluno",
            "category": "acompanhamento",
            "assignee_ids": [aluno["id"]],
        },
    )
    assert bad_role_assignee.status_code == 400

    inactive_assignee = await client.post(
        "/api/v1/tasks",
        json={
            "title": "Atribuir a inativo",
            "category": "acompanhamento",
            "assignee_ids": [str(inactive_member.id)],
        },
    )
    assert inactive_assignee.status_code == 400

    for invalid_hour in (0, -1):
        bad_hr = await client.post(
            "/api/v1/extension-hours",
            json={
                "category": "aula",
                "hours": invalid_hour,
                "activity_date": date.today().isoformat(),
            },
        )
        assert bad_hr.status_code == 422

    over_24_hr = await client.post(
        "/api/v1/extension-hours",
        json={
            "category": "aula",
            "hours": 25,
            "activity_date": date.today().isoformat(),
        },
    )
    assert over_24_hr.status_code == 201
    assert over_24_hr.json()["hours"] == 25.0

    missing_task_hr = await client.post(
        "/api/v1/extension-hours",
        json={
            "task_id": "00000000-0000-0000-0000-000000000001",
            "category": "aula",
            "hours": 2,
            "activity_date": date.today().isoformat(),
        },
    )
    assert missing_task_hr.status_code == 404


async def test_rbac_for_tasks_and_extension_hours(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/tasks")).status_code == 401
    assert (await client.get("/api/v1/extension-hours")).status_code == 401

    for blocked_role in (UserRole.PUBLICO, UserRole.ALUNO):
        await _login(client, blocked_role)
        assert (await client.get("/api/v1/tasks")).status_code == 403
        assert (await client.get("/api/v1/extension-hours")).status_code == 403
        assert (await client.get("/api/v1/extension-hours/summary")).status_code == 403
        assert (await client.get("/api/v1/extension-hours/export.csv")).status_code == 403

    adm = await _login(client, UserRole.ADM)
    adm_task = (
        await client.post(
            "/api/v1/tasks",
            json={"title": "Tarefa criada pelo ADM", "category": "administrativo_cie"},
        )
    ).json()

    # SUPERVISOR tem leitura completa, mas escrita bloqueada
    await _login(client, UserRole.SUPERVISOR)
    assert (await client.get("/api/v1/tasks")).status_code == 200
    assert (await client.get("/api/v1/tasks/members")).status_code == 200
    assert (await client.get("/api/v1/extension-hours")).status_code == 200
    assert (await client.get("/api/v1/extension-hours/summary")).status_code == 200
    assert (await client.get("/api/v1/extension-hours/export.csv")).status_code == 200
    assert (
        await client.post(
            "/api/v1/tasks",
            json={"title": "Bloqueado", "category": "acompanhamento"},
        )
    ).status_code == 403
    assert (
        await client.patch(f"/api/v1/tasks/{adm_task['id']}", json={"status": "revisao"})
    ).status_code == 403
    assert (await client.delete(f"/api/v1/tasks/{adm_task['id']}")).status_code == 403
    assert (
        await client.post(
            "/api/v1/extension-hours",
            json={"category": "reuniao", "hours": 1, "activity_date": "2027-03-20"},
        )
    ).status_code == 403

    # MEMBRO não exclui tarefa do ADM nem lança horas em nome do ADM
    membro = await _login(client, UserRole.MEMBRO)
    assert (await client.delete(f"/api/v1/tasks/{adm_task['id']}")).status_code == 403
    assert (
        await client.post(
            "/api/v1/extension-hours",
            json={
                "member_id": adm["id"],
                "category": "reuniao",
                "hours": 1,
                "activity_date": "2027-03-20",
            },
        )
    ).status_code == 403

    # ADM lança horas para MEMBRO e pode excluir tarefa de outro
    membro_task = (
        await client.post(
            "/api/v1/tasks",
            json={"title": "Tarefa do membro", "category": "aulas_ementas"},
        )
    ).json()

    await _login(client, UserRole.ADM)
    for_member = await client.post(
        "/api/v1/extension-hours",
        json={
            "member_id": membro["id"],
            "task_id": membro_task["id"],
            "category": "preparacao",
            "hours": 2.5,
            "activity_date": "2027-03-21",
        },
    )
    assert for_member.status_code == 201
    assert for_member.json()["member_id"] == membro["id"]
    assert (await client.delete(f"/api/v1/tasks/{membro_task['id']}")).status_code == 204


async def test_turnover_preservation_and_task_deletion_keeps_hours(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    leaver = await _create_extra_member(
        db_session_factory,
        email="egresso@impatech.edu.br",
        full_name="Integrante Egresso",
        is_active=True,
    )
    await _login(client, UserRole.ADM)

    task = (
        await client.post(
            "/api/v1/tasks",
            json={
                "title": "Revisar ementa de Análise",
                "category": "aulas_ementas",
                "assignee_ids": [str(leaver.id)],
            },
        )
    ).json()
    hour = (
        await client.post(
            "/api/v1/extension-hours",
            json={
                "member_id": str(leaver.id),
                "task_id": task["id"],
                "category": "preparacao",
                "hours": 3.0,
                "activity_date": "2027-03-22",
                "notes": "Ementa concluída",
            },
        )
    ).json()
    assert hour["task_id"] == task["id"]

    # Desativa integrante (rotatividade semestral)
    deact = await client.patch(
        f"/api/v1/admin/users/{leaver.id}", json={"is_active": False}
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Atualizar status sem mexer nos responsáveis preserva integrante inativo na tarefa
    updated_task = await client.patch(
        f"/api/v1/tasks/{task['id']}", json={"status": "concluido"}
    )
    assert updated_task.status_code == 200
    assert updated_task.json()["assignees"][0]["is_active"] is False

    # Excluir a tarefa preserva as horas de extensão com task_id = None
    assert (await client.delete(f"/api/v1/tasks/{task['id']}")).status_code == 204
    hours_after = (await client.get("/api/v1/extension-hours")).json()
    assert hours_after["total"] == 1
    assert hours_after["items"][0]["task_id"] is None
    assert hours_after["items"][0]["task_title"] is None
    assert hours_after["items"][0]["member_is_active"] is False

    summary = (await client.get("/api/v1/extension-hours/summary")).json()
    assert summary["total_hours"] == 3.0
    assert summary["by_member"][0]["full_name"] == "Integrante Egresso"
    assert summary["by_member"][0]["is_active"] is False


async def test_extension_hours_summary_and_csv_export(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    adm = await _login(client, UserRole.ADM)
    await client.post(
        "/api/v1/extension-hours",
        json={
            "category": "reuniao",
            "hours": 1.25,
            "activity_date": "2027-03-10",
            "notes": "=cmd|' /C calc'!A0",
        },
    )
    await client.post(
        "/api/v1/extension-hours",
        json={
            "category": "aula",
            "hours": 2.75,
            "activity_date": "2027-03-15",
            "notes": "Aula inaugural",
        },
    )

    membro = await _login(client, UserRole.MEMBRO)
    await client.post(
        "/api/v1/extension-hours",
        json={
            "category": "monitoria",
            "hours": 0.5,
            "activity_date": "2027-03-16",
            "notes": "Plantão de dúvidas",
        },
    )

    # Exportação de MEMBRO traz somente suas próprias horas
    membro_csv = await client.get("/api/v1/extension-hours/export.csv")
    assert membro_csv.status_code == 200
    assert membro_csv.content.startswith(b"\xef\xbb\xbf")
    membro_rows = list(csv.reader(io.StringIO(membro_csv.content.decode("utf-8-sig"))))
    assert len(membro_rows) == 2
    assert membro_rows[1][2] == membro["email"]

    # Resumo e CSV de ADM consolidam toda a equipe com soma exata e proteção contra CSV injection
    await _login(client, UserRole.ADM)
    summary = (await client.get("/api/v1/extension-hours/summary")).json()
    assert summary["total_hours"] == 4.5
    assert summary["entries_count"] == 3
    adm_summary = next(item for item in summary["by_member"] if item["member_id"] == adm["id"])
    assert adm_summary["total_hours"] == 4.0
    assert adm_summary["by_category"] == {"aula": 2.75, "reuniao": 1.25}

    adm_csv = await client.get("/api/v1/extension-hours/export.csv")
    assert adm_csv.status_code == 200
    adm_rows = list(csv.reader(io.StringIO(adm_csv.content.decode("utf-8-sig"))))
    assert len(adm_rows) == 4
    formula_row = next(row for row in adm_rows[1:] if "calc" in row[8])
    assert formula_row[8].startswith("'=")

    audit = await _audit_actions(db_session_factory)
    assert any(entry.action == "horas_extensao.exportar_csv" for entry in audit)
