"""Migração 0011 (Regulamento 2027/1): sobe, desce e sobe de novo em SQLite."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]


def _alembic(db_file: Path, *args: str) -> None:
    env = {
        **os.environ,
        "APP_ENV": "development",
        "DATABASE_URL": f"sqlite+aiosqlite:///{db_file}",
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=API_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def test_migration_0011_up_down_up(tmp_path: Path) -> None:
    db_file = tmp_path / "migracao.db"
    _alembic(db_file, "upgrade", "0010_grade_level_ef_8")

    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO editions (id, code, title, status, minicursos_vacancies, "
            "extensivo_vacancies_each, registration_open, exam_open, results_published, "
            "exam_duration_minutes, created_at, updated_at) VALUES "
            "('e1', '2027.1', 'Ciclo', 'planejada', 25, 10, 1, 0, 0, 180, "
            "'2026-12-01', '2026-12-01')"
        )
        conn.execute(
            "INSERT INTO courses (id, edition_id, slug, name, modality, capacity, "
            "is_active, created_at, updated_at) VALUES ('c1', 'e1', "
            "'calculo-probabilidade', 'Cálculo com Probabilidade', 'extensivo', 10, 1, "
            "'2026-12-01', '2026-12-01')"
        )

    _alembic(db_file, "upgrade", "head")
    with sqlite3.connect(db_file) as conn:
        name, course_id = conn.execute("SELECT name, id FROM courses").fetchone()
        assert (name, course_id) == ("Probabilidade e Cálculo", "c1")
        assert {
            "regulation_accepted_at",
            "guardian_consent_at",
            "wants_both_courses",
            "assigned_second_course_id",
        } <= _columns(
            conn, "applications"
        )

    _alembic(db_file, "downgrade", "0010_grade_level_ef_8")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT name FROM courses").fetchone()[0] == (
            "Cálculo com Probabilidade"
        )
        assert "regulation_accepted_at" not in _columns(conn, "applications")

    _alembic(db_file, "upgrade", "head")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT name FROM courses").fetchone()[0] == (
            "Probabilidade e Cálculo"
        )
