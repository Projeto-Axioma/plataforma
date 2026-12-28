from collections.abc import AsyncGenerator
from datetime import UTC, datetime

from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.models.edition import Edition

CAMPOS_DO_DRIVE = {
    "hours_sheets_spreadsheet_id",
    "hours_sheets_tab_name",
    "hours_last_synced_at",
    "applications_sheets_spreadsheet_id",
    "applications_last_synced_at",
    "documents_drive_folder_id",
}
ID_FICTICIO = "id-de-teste-nao-publico-123"


async def test_health_nao_informa_o_ambiente(client: AsyncClient) -> None:
    for caminho in ("/health", "/api/v1/health"):
        resposta = await client.get(caminho)
        assert resposta.status_code == 200
        corpo = resposta.json()
        assert corpo == {"status": "ok", "database": "ok"}
        assert "env" not in corpo


async def test_raiz_da_api_nao_informa_o_ambiente(client: AsyncClient) -> None:
    """Revisão externa: INF-03 vale também para GET /."""
    resposta = await client.get("/")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert "env" not in corpo
    assert "development" not in resposta.text
    assert corpo["service"]


async def test_validacao_com_nan_ou_infinity_devolve_422_limpo(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    """Revisão externa: NaN/Infinity no corpo não pode virar 500 no erro de validação."""
    app = create_app(settings_override=test_settings)

    class Nota(BaseModel):
        valor: float = Field(ge=0, le=10)

    @app.post("/teste-validacao")
    async def _rota(nota: Nota) -> dict[str, float]:
        return {"valor": nota.valor}

    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as api:
        # O valor recebido volta em `input` como texto, no lugar do número inválido.
        for bruto in ("NaN", "Infinity", "-Infinity"):
            resposta = await api.post(
                "/teste-validacao",
                content=f'{{"valor": {bruto}}}',
                headers={"Content-Type": "application/json"},
            )
            assert resposta.status_code == 422, resposta.text
            erro = resposta.json()["detail"][0]
            assert erro["loc"] == ["body", "valor"]
            assert erro["input"] == bruto

        # Os demais erros de validação mantêm o formato padrão do FastAPI.
        comum = await api.post("/teste-validacao", json={"valor": "dez"})
        assert comum.status_code == 422
        assert comum.json()["detail"][0]["loc"] == ["body", "valor"]
        assert comum.json()["detail"][0]["input"] == "dez"
        assert (await api.post("/teste-validacao", json={"valor": 3.5})).json() == {"valor": 3.5}


async def test_editions_publicas_nao_expoem_identificadores_do_drive(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        edicao = (await session.execute(select(Edition))).scalars().one()
        edicao.hours_sheets_spreadsheet_id = ID_FICTICIO
        edicao.hours_sheets_tab_name = "Horas"
        edicao.hours_last_synced_at = datetime(2027, 3, 1, tzinfo=UTC)
        edicao.applications_sheets_spreadsheet_id = ID_FICTICIO
        edicao.applications_last_synced_at = datetime(2027, 3, 1, tzinfo=UTC)
        edicao.documents_drive_folder_id = ID_FICTICIO
        await session.commit()

    resposta = await client.get("/api/v1/editions")
    assert resposta.status_code == 200
    itens = resposta.json()
    assert len(itens) == 1
    assert CAMPOS_DO_DRIVE.isdisjoint(itens[0].keys())
    assert ID_FICTICIO not in resposta.text
