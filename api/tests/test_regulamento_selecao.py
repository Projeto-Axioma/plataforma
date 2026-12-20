"""Seleção e inscrição conforme o Regulamento 2027/1 (v1.1), seções 3.2 a 3.7 e 5."""

from datetime import date, timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import exams as exams_module
from app.api.v1 import selection as selection_module
from app.models.audit import AuditLog
from app.models.selection import (
    Application,
)
from app.models.user import UserRole

PASSWORD = "senha-candidato-123"


@pytest.fixture(autouse=True)
def _reset_selection_limiters() -> None:
    exams_module.exam_start_limiter.reset()
    selection_module.application_create_limiter.reset()


async def _register(client: AsyncClient, email: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": f"Candidato {email}", "password": PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["user"]


async def _dev_login(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


def _birth_for_age(age: int) -> str:
    today = date.today()
    # Um dia a menos que o aniversário de `age` anos: idade exata `age`.
    return (today.replace(year=today.year - age) - timedelta(days=1)).isoformat()


def _payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "modality": "minicurso",
        "is_returning_student": False,
        "school_name": "Escola Estadual",
        "school_type": "publica",
        "grade_level": "2_em",
        "birth_date": _birth_for_age(20),
        "accepts_regulation": True,
    }
    payload.update(overrides)
    return payload


# --- Inscrição (seção 1 e seção 7) ------------------------------------------------


async def test_minimum_age_is_twelve(client: AsyncClient) -> None:
    await _register(client, "onze@exemplo.org")
    minor_extra = {
        "guardian_name": "Responsável",
        "guardian_email": "resp@exemplo.org",
        "guardian_consent": True,
        "grade_level": "8_ef",
    }
    eleven = await client.post(
        "/api/v1/selection/applications",
        json=_payload(birth_date=_birth_for_age(11), **minor_extra),
    )
    assert eleven.status_code == 422
    assert "12 anos" in eleven.text

    twelve = await client.post(
        "/api/v1/selection/applications",
        json=_payload(birth_date=_birth_for_age(12), **minor_extra),
    )
    assert twelve.status_code == 201, twelve.text


async def test_regulation_declaration_is_required_and_stored(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "declara@exemplo.org")
    missing = await client.post(
        "/api/v1/selection/applications", json=_payload(accepts_regulation=False)
    )
    assert missing.status_code == 422
    assert "Regulamento" in missing.text

    created = await client.post("/api/v1/selection/applications", json=_payload())
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["regulation_accepted_at"] is not None
    # Adulto: não há declaração do responsável.
    assert body["guardian_consent_at"] is None

    app = (
        await db_session.execute(
            select(Application).where(Application.id == UUID(body["id"]))
        )
    ).scalar_one()
    assert app.regulation_accepted_at is not None
    audit = (
        await db_session.execute(
            select(AuditLog).where(AuditLog.action == "selection.application_created")
        )
    ).scalar_one()
    assert audit.metadata_json["regulation_version"] == "2027/1 (v1.1)"


async def test_minor_needs_guardian_consent_declaration(client: AsyncClient) -> None:
    await _register(client, "menor@exemplo.org")
    minor = {
        "birth_date": _birth_for_age(15),
        "grade_level": "1_em",
        "guardian_name": "Responsável Legal",
        "guardian_email": "resp@exemplo.org",
    }
    without = await client.post("/api/v1/selection/applications", json=_payload(**minor))
    assert without.status_code == 422
    assert "responsável legal" in without.text

    with_consent = await client.post(
        "/api/v1/selection/applications",
        json=_payload(guardian_consent=True, **minor),
    )
    assert with_consent.status_code == 201, with_consent.text
    assert with_consent.json()["guardian_consent_at"] is not None


# --- Nota no certificado só a pedido (seção 5) ------------------------------------


async def test_new_application_does_not_include_cr_by_default(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _register(client, "cr@exemplo.org")
    created = await client.post("/api/v1/selection/applications", json=_payload())
    assert created.status_code == 201, created.text
    app = (
        await db_session.execute(
            select(Application).where(Application.id == UUID(created.json()["id"]))
        )
    ).scalar_one()
    assert app.include_cr_in_certificate is False

    server_default = Application.__table__.c.include_cr_in_certificate.server_default
    assert server_default is not None
    assert str(server_default.arg.compile(dialect=postgresql.dialect())) == "false"


# --- Nome do curso longo -----------------------------------------------------------


async def test_long_course_is_named_probabilidade_e_calculo(client: AsyncClient) -> None:
    await _register(client, "nome@exemplo.org")
    courses = (await client.get("/api/v1/selection/current")).json()["courses"]
    names = {c["slug"]: c["name"] for c in courses}
    assert names["calculo-probabilidade"] == "Probabilidade e Cálculo"
