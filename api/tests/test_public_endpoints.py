from datetime import UTC, datetime

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.edition import Edition

CAMPOS_DE_PLANILHA = {
    "hours_sheets_spreadsheet_id",
    "hours_sheets_tab_name",
    "hours_last_synced_at",
}
PLANILHA_FICTICIA = "planilha-de-teste-nao-publica-123"


async def test_health_nao_informa_o_ambiente(client: AsyncClient) -> None:
    for caminho in ("/health", "/api/v1/health"):
        resposta = await client.get(caminho)
        assert resposta.status_code == 200
        corpo = resposta.json()
        assert corpo == {"status": "ok", "database": "ok"}
        assert "env" not in corpo


async def test_editions_publicas_nao_expoem_identificadores_de_planilha(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        edicao = (await session.execute(select(Edition))).scalars().one()
        edicao.hours_sheets_spreadsheet_id = PLANILHA_FICTICIA
        edicao.hours_sheets_tab_name = "Horas"
        edicao.hours_last_synced_at = datetime(2027, 3, 1, tzinfo=UTC)
        await session.commit()

    resposta = await client.get("/api/v1/editions")
    assert resposta.status_code == 200
    itens = resposta.json()
    assert len(itens) == 1
    assert CAMPOS_DE_PLANILHA.isdisjoint(itens[0].keys())
    assert PLANILHA_FICTICIA not in resposta.text
