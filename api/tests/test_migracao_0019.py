"""Chamada pelo celular: a migração vai e volta sem mexer nas aulas e presenças que já existem."""

import sqlite3
from pathlib import Path

from tests.test_migracao_0011 import _alembic, _columns


def test_ida_e_volta(tmp_path: Path) -> None:
    database = tmp_path / "axioma.db"
    _alembic(database, "upgrade", "0018_atividades_online")
    with sqlite3.connect(database) as conn:
        conn.executescript(
            """
            INSERT INTO class_sessions (id, course_id, session_date, topic, status)
                VALUES ('s1', 'c1', '2027-03-13', 'Aula 1', 'encerrada');
            INSERT INTO attendance_records
                (id, session_id, student_user_id, status, method, updated_at)
                VALUES ('r1', 's1', 'u1', 'presente', 'manual', '2027-03-13 11:02:00');
            """
        )

    for _ in range(2):
        _alembic(database, "upgrade", "0019_chamada_pelo_celular")
        with sqlite3.connect(database) as conn:
            assert "public_key" in _columns(conn, "student_phones")
            assert conn.execute("SELECT topic, head_count FROM class_sessions").fetchall() == [
                ("Aula 1", None)
            ]
            assert conn.execute(
                "SELECT status, marked_at, refused_checkin_at FROM attendance_records"
            ).fetchall() == [("presente", "2027-03-13 11:02:00", None)]
        _alembic(database, "downgrade", "0018_atividades_online")
        with sqlite3.connect(database) as conn:
            assert not _columns(conn, "student_phones")
            assert "head_count" not in _columns(conn, "class_sessions")
            assert conn.execute("SELECT status FROM attendance_records").fetchall() == [
                ("presente",)
            ]
