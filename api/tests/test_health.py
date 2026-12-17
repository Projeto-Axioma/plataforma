from httpx import AsyncClient


async def test_health_endpoints(client: AsyncClient) -> None:
    root_health = await client.get("/health")
    assert root_health.status_code == 200
    assert root_health.json() == {
        "status": "ok",
        "database": "ok",
        "env": "development",
    }

    v1_health = await client.get("/api/v1/health")
    assert v1_health.status_code == 200
    assert v1_health.json()["database"] == "ok"


async def test_editions_seeded(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/editions")
    assert resp.status_code == 200
    editions = resp.json()
    assert len(editions) == 1
    assert editions[0]["code"] == "2027.1"
    assert editions[0]["minicursos_vacancies"] == 25
    assert editions[0]["extensivo_vacancies_each"] == 10
