"""A inscrição aceita estudantes do 8º ano do ensino fundamental."""

import pytest
from httpx import AsyncClient

from app.api.v1 import selection as selection_module
from tests.application_payload import HOME_AND_SATURDAYS

PASSWORD = "senha-candidato-123"


@pytest.fixture(autouse=True)
def _reset_limiter() -> None:
    selection_module.application_create_limiter.reset()


@pytest.mark.parametrize("grade", ["8_ef", "9_ef", "3_em"])
async def test_application_accepts_grade(client: AsyncClient, grade: str) -> None:
    email = f"serie-{grade}@exemplo.org"
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Candidato Série", "password": PASSWORD},
    )
    assert resp.status_code == 201, resp.text
    resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": False,
            "school_name": "Escola Municipal",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": grade,
            "birth_date": "2012-05-10",
            "accepts_regulation": True,
            "guardian_consent": True,
            "guardian_name": "Responsável Teste",
            "guardian_email": "responsavel@exemplo.org",
        },
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["grade_level"] == grade


async def test_application_rejects_unknown_grade(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "serie-7@exemplo.org", "full_name": "Candidato", "password": PASSWORD},
    )
    resp = await client.post(
        "/api/v1/selection/applications",
        json={
            "modality": "minicurso",
            "is_returning_student": False,
            "school_name": "Escola Municipal",
            **HOME_AND_SATURDAYS,
            "school_type": "publica",
            "grade_level": "7_ef",
            "birth_date": "2013-05-10",
            "accepts_regulation": True,
            "guardian_consent": True,
            "guardian_name": "Responsável Teste",
            "guardian_email": "responsavel@exemplo.org",
        },
    )
    assert resp.status_code == 422
