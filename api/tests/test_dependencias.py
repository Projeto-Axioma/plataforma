from httpx import AsyncClient


async def test_caminho_com_quebra_de_linha_no_fim_nao_casa_com_rota(client: AsyncClient) -> None:
    """DEP-02: Starlette 1.10.0 fazia `/api/v1/admin/users%0A` casar com a rota de usuários.

    Com a versão atual, o caminho com `%0A` no fim precisa responder 404, como qualquer
    rota inexistente. Se voltar a casar, regras de bloqueio por caminho podem ser
    contornadas.
    """
    resp = await client.get("/api/v1/admin/users%0A")
    assert resp.status_code == 404


async def test_rota_admin_sem_sufixo_continua_exigindo_autenticacao(client: AsyncClient) -> None:
    """Controle: a rota real continua existindo e exige login (401), sem depender da versão."""
    resp = await client.get("/api/v1/admin/users")
    assert resp.status_code == 401
