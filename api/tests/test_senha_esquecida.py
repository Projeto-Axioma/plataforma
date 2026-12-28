"""Senha esquecida: o candidato pede, um ADM gera o link, e só o dono da conta troca a senha."""

import json
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.base import utc_now
from app.models.user import PasswordResetToken, User, UserRole
from app.services.password_reset import REQUEST_TTL
from tests.application_payload import PASSWORD, register
from tests.test_migracao_0011 import _alembic, _columns

ASK = "/api/v1/auth/password-reset/request"
CONFIRM = "/api/v1/auth/password-reset/confirm"
ADMIN = "/api/v1/admin/password-resets"
EMAIL = "ana@exemplo.org"
NEW_PASSWORD = "senha-nova-456"


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _login(client: AsyncClient, password: str, email: str = EMAIL) -> int:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return resp.status_code


async def _issue(client: AsyncClient, email: str = EMAIL) -> str:
    """Como ADM, gera o link e devolve o código que vai nele."""
    await _dev_login(client, UserRole.ADM)
    resp = await client.post(ADMIN, json={"email": email})
    assert resp.status_code == 200, resp.text
    return resp.json()["code"]


async def _confirm(client: AsyncClient, code: str) -> int:
    resp = await client.post(CONFIRM, json={"token": code, "new_password": NEW_PASSWORD})
    return resp.status_code


async def _waiting(client: AsyncClient) -> list[str]:
    await _dev_login(client, UserRole.ADM)
    return [item["email"] for item in (await client.get(ADMIN)).json()]


async def test_do_pedido_a_senha_nova(client: AsyncClient, db_session: AsyncSession) -> None:
    await register(client, EMAIL)
    client.cookies.clear()
    assert (await client.post(ASK, json={"email": f" {EMAIL.upper()} "})).status_code == 200

    await _dev_login(client, UserRole.ADM)
    [waiting] = (await client.get(ADMIN)).json()
    assert waiting["email"] == EMAIL
    assert waiting["full_name"] == f"Candidato {EMAIL}"

    issued = await client.post(ADMIN, json={"email": EMAIL})
    assert issued.headers["cache-control"] == "no-store"
    code = issued.json()["code"]
    # O pedido atendido sai da lista, e o banco guarda só o hash do código.
    assert (await client.get(ADMIN)).json() == []
    assert code not in str((await db_session.scalars(select(PasswordResetToken.token_hash))).all())

    client.cookies.clear()
    assert await _login(client, PASSWORD) == 200
    assert await _confirm(client, code) == 200
    assert await _login(client, PASSWORD) == 401
    assert await _login(client, NEW_PASSWORD) == 200
    assert await _confirm(client, code) == 400


async def test_resposta_nao_revela_se_a_conta_existe(client: AsyncClient) -> None:
    await register(client, EMAIL)
    known = await client.post(ASK, json={"email": EMAIL})
    unknown = await client.post(ASK, json={"email": "ninguem@exemplo.org"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert set(known.json()) == {"message"}
    assert await _waiting(client) == [EMAIL]


async def test_pedido_de_terceiros_nao_cancela_o_link_enviado(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await register(client, EMAIL)
    code = await _issue(client)
    for _ in range(2):
        assert (await client.post(ASK, json={"email": EMAIL})).status_code == 200
    # O segundo pedido da mesma conta não grava nada.
    requests = select(PasswordResetToken).where(PasswordResetToken.issued_at.is_(None))
    assert len((await db_session.scalars(requests)).all()) == 1
    assert await _waiting(client) == [EMAIL]
    assert await _confirm(client, code) == 200
    # Com a senha trocada, o pedido que sobrou não precisa mais de resposta.
    assert await _waiting(client) == []


async def test_link_novo_cancela_o_anterior(client: AsyncClient) -> None:
    await register(client, EMAIL)
    first, second = await _issue(client), await _issue(client)
    assert await _confirm(client, first) == 400
    assert await _confirm(client, second) == 200


# A página /recuperar-senha/nova diz que o link vale por dois dias.
@pytest.mark.parametrize(
    ("age", "expected"),
    [(timedelta(days=2, minutes=1), 400), (timedelta(days=1, hours=23), 200)],
)
async def test_link_vale_dois_dias(
    client: AsyncClient, db_session: AsyncSession, age: timedelta, expected: int
) -> None:
    await register(client, EMAIL)
    code = await _issue(client)
    entry = (await db_session.scalars(select(PasswordResetToken))).one()
    entry.expires_at -= age
    await db_session.commit()
    assert await _confirm(client, code) == expected


async def test_pedido_antigo_sai_da_lista(client: AsyncClient, db_session: AsyncSession) -> None:
    await register(client, EMAIL)
    await client.post(ASK, json={"email": EMAIL})
    entry = (await db_session.scalars(select(PasswordResetToken))).one()
    assert entry.expires_at.replace(tzinfo=None) > (utc_now() + REQUEST_TTL / 2).replace(
        tzinfo=None
    )
    entry.expires_at -= REQUEST_TTL
    await db_session.commit()
    assert await _waiting(client) == []


async def test_so_adm_ve_pedidos_e_gera_link(client: AsyncClient) -> None:
    assert (await client.get(ADMIN)).status_code == 401
    assert (await client.post(ADMIN, json={"email": EMAIL})).status_code == 401
    for role in (UserRole.MEMBRO, UserRole.SUPERVISOR, UserRole.ALUNO):
        await _dev_login(client, role)
        assert (await client.get(ADMIN)).status_code == 403
        assert (await client.post(ADMIN, json={"email": EMAIL})).status_code == 403


async def test_link_nao_serve_para_conta_da_equipe_nem_desativada(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await register(client, EMAIL)
    await _dev_login(client, UserRole.MEMBRO)
    member = (await client.get("/api/v1/auth/me")).json()["user"]["email"]
    await _dev_login(client, UserRole.ADM)

    missing = await client.post(ADMIN, json={"email": "ninguem@exemplo.org"})
    assert missing.status_code == 404
    assert "Google" in (await client.post(ADMIN, json={"email": member})).json()["detail"]

    await client.post(ASK, json={"email": EMAIL})
    await db_session.execute(update(User).where(User.email == EMAIL).values(is_active=False))
    await db_session.commit()
    assert (await client.get(ADMIN)).json() == []
    disabled = await client.post(ADMIN, json={"email": EMAIL})
    assert disabled.status_code == 400
    assert "desativada" in disabled.json()["detail"]


async def test_auditoria_diz_quem_gerou_o_link(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await register(client, EMAIL)
    code = await _issue(client)
    adm = await db_session.scalar(select(User.id).where(User.role == UserRole.ADM))
    target = await db_session.scalar(select(User.id).where(User.email == EMAIL))
    log = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.action == "auth.password_reset_link_issued")
        )
    ).one()
    assert (log.actor_id, log.target) == (adm, str(target))
    assert code not in json.dumps(log.metadata_json)


def test_migracao_0016_ida_e_volta(tmp_path: Path) -> None:
    database = tmp_path / "axioma.db"
    _alembic(database, "upgrade", "0015_documentos_no_drive")
    with sqlite3.connect(database) as conn:
        assert "issued_at" not in _columns(conn, "password_reset_tokens")
    _alembic(database, "upgrade", "0016_link_de_senha")
    with sqlite3.connect(database) as conn:
        assert "issued_at" in _columns(conn, "password_reset_tokens")
    _alembic(database, "downgrade", "0015_documentos_no_drive")
    with sqlite3.connect(database) as conn:
        assert "issued_at" not in _columns(conn, "password_reset_tokens")
