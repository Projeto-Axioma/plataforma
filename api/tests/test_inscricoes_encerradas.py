"""Hora do encerramento das inscrições, usada pelo selo "Inscrições encerradas" do site."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from httpx import AsyncClient

from tests.test_migracao_0011 import _alembic, _columns


async def _edicao_publica(client: AsyncClient) -> dict[str, object]:
    resp = await client.get("/api/v1/editions")
    assert resp.status_code == 200, resp.text
    return resp.json()[0]


async def _alterar(client: AsyncClient, edicao_id: object, **campos: object) -> dict[str, object]:
    login = await client.post("/api/v1/auth/dev-login", json={"role": "ADM"})
    assert login.status_code == 200, login.text
    resp = await client.patch(f"/api/v1/admin/selection/editions/{edicao_id}", json=campos)
    assert resp.status_code == 200, resp.text
    # O site lê a edição sem login: a conferência seguinte também.
    client.cookies.clear()
    return resp.json()


async def test_encerrar_grava_a_hora_e_reabrir_apaga(client: AsyncClient) -> None:
    edicao = await _edicao_publica(client)
    assert edicao["registration_open"] is True
    assert edicao["registration_closed_at"] is None

    antes = datetime.now(UTC)
    encerrada = await _alterar(client, edicao["id"], registration_open=False)
    quando = datetime.fromisoformat(str(encerrada["registration_closed_at"]))
    assert antes <= quando <= datetime.now(UTC)
    publica = await _edicao_publica(client)
    assert publica["registration_open"] is False
    assert publica["registration_closed_at"] == encerrada["registration_closed_at"]

    await _alterar(client, edicao["id"], registration_open=True)
    reaberta = await _edicao_publica(client)
    assert reaberta["registration_open"] is True
    assert reaberta["registration_closed_at"] is None


async def test_outras_mudancas_nao_mexem_na_hora(client: AsyncClient) -> None:
    edicao_id = (await _edicao_publica(client))["id"]
    hora = (await _alterar(client, edicao_id, registration_open=False))["registration_closed_at"]
    assert hora is not None

    # Mandar "fechada" de novo não é outro encerramento.
    await _alterar(client, edicao_id, registration_open=False)
    await _alterar(client, edicao_id, exam_open=True, exam_duration_minutes=120)
    assert (await _edicao_publica(client))["registration_closed_at"] == hora


def test_migracao_0012_deixa_edicoes_existentes_sem_hora(tmp_path: Path) -> None:
    banco = tmp_path / "migracao.db"
    _alembic(banco, "upgrade", "0011_regulamento_2027_1")
    with sqlite3.connect(banco) as conn:
        # Inscrições já fechadas no painel antes da migração, como a 2027.1 em produção.
        conn.execute(
            "INSERT INTO editions (id, code, title, status, minicursos_vacancies, "
            "extensivo_vacancies_each, registration_open, exam_open, results_published, "
            "exam_duration_minutes, created_at, updated_at) VALUES "
            "('e1', '2027.1', 'Ciclo', 'inscricoes_abertas', 25, 10, 0, 0, 0, 180, "
            "'2026-12-01', '2026-12-01')"
        )

    _alembic(banco, "upgrade", "head")
    with sqlite3.connect(banco) as conn:
        linha = conn.execute(
            "SELECT registration_open, registration_closed_at FROM editions"
        ).fetchone()
        assert linha == (0, None)

    _alembic(banco, "downgrade", "0011_regulamento_2027_1")
    with sqlite3.connect(banco) as conn:
        assert "registration_closed_at" not in _columns(conn, "editions")
        assert conn.execute("SELECT code FROM editions").fetchone() == ("2027.1",)
    _alembic(banco, "upgrade", "head")
