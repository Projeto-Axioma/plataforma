"""Inscrição pronta para os testes que precisam de um candidato, e os arquivos dele."""

from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.selection import EnrollmentDocumentFile

PASSWORD = "senha-candidato-123"

# Respostas que o formulário exige além das escolares.
HOME_AND_SATURDAYS = {
    "city": "Rio de Janeiro",
    "neighborhood": "Tijuca",
    "available_saturdays": True,
}


def application_payload(**overrides: object) -> dict[str, object]:
    return {
        "modality": "minicurso",
        "school_name": "Escola Estadual",
        "school_type": "publica",
        "grade_level": "3_em",
        "birth_date": "2006-01-12",
        "accepts_regulation": True,
        **HOME_AND_SATURDAYS,
        **overrides,
    }


async def register(client: AsyncClient, email: str) -> None:
    """Cria a conta e termina logado como ela."""
    account = {"email": email, "full_name": f"Candidato {email}", "password": PASSWORD}
    resp = await client.post("/api/v1/auth/register", json=account)
    assert resp.status_code == 201, resp.text


async def register_and_apply(
    client: AsyncClient, email: str, **overrides: object
) -> dict[str, object]:
    """Cria a conta e se inscreve. Termina logado como o candidato."""
    await register(client, email)
    resp = await client.post(
        "/api/v1/selection/applications", json=application_payload(**overrides)
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def waiting_files(db: AsyncSession) -> dict[UUID, bytes]:
    """Arquivos de matrícula guardados no banco, por documento."""
    rows = await db.execute(
        select(EnrollmentDocumentFile.document_id, EnrollmentDocumentFile.data)
    )
    return {document_id: data for document_id, data in rows}
