"""Postulado: a migração cria o blog com o primeiro texto ainda como rascunho."""

import sqlite3
from pathlib import Path

from tests.test_migracao_0011 import _alembic, _columns


def test_ida_e_volta(tmp_path: Path) -> None:
    database = tmp_path / "axioma.db"
    for _ in range(2):
        _alembic(database, "upgrade", "0020_postulado")
        with sqlite3.connect(database) as conn:
            title, status, published_at, body = conn.execute(
                "SELECT title, status, published_at, body FROM blog_posts"
            ).fetchone()
            assert (title, status, published_at) == ("Frases de Escher", "rascunho", None)
            assert "$$h_1 < h_2 < h_3 < h_4 < h_1.$$" in body
        _alembic(database, "downgrade", "0019_chamada_pelo_celular")
        with sqlite3.connect(database) as conn:
            assert not _columns(conn, "blog_posts") and not _columns(conn, "blog_images")
