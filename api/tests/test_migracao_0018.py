"""Fórum e atividades: as migrações vão e voltam sem mexer nas notas que já existem."""

import sqlite3
from pathlib import Path

from tests.test_migracao_0011 import _alembic, _columns

NEW_TABLES = {
    "forum_posts",
    "activities",
    "activity_questions",
    "activity_attempts",
    "activity_answers",
}


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_ida_e_volta(tmp_path: Path) -> None:
    database = tmp_path / "axioma.db"
    _alembic(database, "upgrade", "0016_link_de_senha")
    with sqlite3.connect(database) as conn:
        conn.executescript(
            """
            INSERT INTO assessments (id, course_id, title, kind, weight, max_score,
                question_count, answer_key_released)
                VALUES ('a1', 'c1', 'Prova', 'prova', 1, 10, 0, 0);
            INSERT INTO grades (id, assessment_id, student_user_id, score, question_scores_json)
                VALUES ('g1', 'a1', 'u1', 8.5, '{}');
            """
        )

    for _ in range(2):
        _alembic(database, "upgrade", "0018_atividades_online")
        with sqlite3.connect(database) as conn:
            assert NEW_TABLES <= _tables(conn)
            # As notas lançadas antes contam como lançadas à mão.
            assert conn.execute("SELECT score, from_activity FROM grades").fetchall() == [(8.5, 0)]
            assert conn.execute("SELECT title, activity_id FROM assessments").fetchall() == [
                ("Prova", None)
            ]
        _alembic(database, "downgrade", "0016_link_de_senha")
        with sqlite3.connect(database) as conn:
            assert not NEW_TABLES & _tables(conn)
            assert "activity_id" not in _columns(conn, "assessments")
            assert conn.execute("SELECT score FROM grades").fetchall() == [(8.5,)]
