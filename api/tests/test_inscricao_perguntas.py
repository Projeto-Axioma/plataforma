"""Perguntas da inscrição que vieram do formulário de 2026, mais município e bairro."""

import sqlite3
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edition import Edition
from tests.application_payload import application_payload, register, register_and_apply
from tests.test_migracao_0011 import _alembic, _columns

ROUTE = "/api/v1/selection/applications"


@pytest.mark.parametrize("missing", ["city", "neighborhood", "available_saturdays"])
async def test_home_and_saturdays_are_required(client: AsyncClient, missing: str) -> None:
    await register(client, "falta@exemplo.org")
    payload = application_payload()
    del payload[missing]
    assert (await client.post(ROUTE, json=payload)).status_code == 422
    if missing != "available_saturdays":
        blank = await client.post(ROUTE, json=application_payload(**{missing: "   "}))
        assert blank.status_code == 422


async def test_new_answers_reach_the_candidate_and_the_coordination(client: AsyncClient) -> None:
    created = await register_and_apply(
        client,
        "respostas@exemplo.org",
        city="  Duque   de Caxias ",
        neighborhood=" Jardim  Primavera ",
        available_saturdays=False,
        partner_institution="  Instituto Exemplo ",
        achievements="  Prata na OBMEP 2025\nMenção na OBM  ",
    )
    expected = {
        "city": "Duque de Caxias",
        "neighborhood": "Jardim Primavera",
        # "Não" é uma resposta: fica registrada para a equipe ver.
        "available_saturdays": False,
        "partner_institution": "Instituto Exemplo",
        "achievements": "Prata na OBMEP 2025\nMenção na OBM",
    }
    assert {key: created[key] for key in expected} == expected

    login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert login.status_code == 200, login.text
    items = (await client.get("/api/v1/admin/selection/applications")).json()["items"]
    mine = next(item for item in items if item["id"] == created["id"])
    assert {key: mine[key] for key in expected} == expected


async def test_achievements_and_partner_are_optional(client: AsyncClient) -> None:
    created = await register_and_apply(client, "opcional@exemplo.org", achievements="  ")
    assert created["achievements"] is None
    assert created["partner_institution"] is None


async def test_closed_registration_message_fits_before_and_after(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    edition = (await db_session.execute(select(Edition))).scalars().one()
    edition.registration_open = False
    await db_session.commit()
    await register(client, "cedo@exemplo.org")
    resp = await client.post(ROUTE, json=application_payload())
    assert resp.status_code == 403
    assert resp.json()["detail"] == "As inscrições desta edição não estão abertas no momento."


def test_migration_0013_keeps_existing_applications(tmp_path: Path) -> None:
    db_file = tmp_path / "migracao.db"
    new = {"city", "neighborhood", "available_saturdays", "partner_institution", "achievements"}
    _alembic(db_file, "upgrade", "0012_registration_closed_at")
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(
            "INSERT INTO applications (id, edition_id, user_id, modality, is_returning_student, "
            "school_name, school_type, grade_level, birth_date, status, created_at, updated_at) "
            "VALUES ('a1', 'e1', 'u1', 'minicurso', 0, 'Escola', 'publica', '2_em', "
            "'2010-01-01', 'inscrito', '2026-12-01', '2026-12-01')"
        )
    _alembic(db_file, "upgrade", "0013_perguntas_inscricao")
    with sqlite3.connect(db_file) as conn:
        assert new <= _columns(conn, "applications")
        kept = conn.execute("SELECT school_name, city, available_saturdays FROM applications")
        assert kept.fetchone() == ("Escola", None, None)
    _alembic(db_file, "downgrade", "0012_registration_closed_at")
    with sqlite3.connect(db_file) as conn:
        assert new.isdisjoint(_columns(conn, "applications"))
        assert conn.execute("SELECT school_name FROM applications").fetchone() == ("Escola",)
