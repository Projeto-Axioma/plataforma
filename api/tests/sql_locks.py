"""Captura as consultas do ORM como o PostgreSQL as receberia.

Os testes rodam em SQLite, que ignora `FOR UPDATE`. Para provar que uma rota trava as
linhas certas, as consultas são compiladas no dialeto do PostgreSQL e conferidas como texto.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import ORMExecuteState, Session


@contextmanager
def capture_selects() -> Iterator[list[str]]:
    captured: list[str] = []

    def _capture(state: ORMExecuteState) -> None:
        if state.is_select:
            captured.append(str(state.statement.compile(dialect=postgresql.dialect())))

    event.listen(Session, "do_orm_execute", _capture)
    try:
        yield captured
    finally:
        event.remove(Session, "do_orm_execute", _capture)


def locked_selects(captured: list[str], table: str) -> list[str]:
    """As consultas que leem `table` com `FOR UPDATE`, na ordem em que foram feitas."""
    return [sql for sql in captured if f"FROM {table}" in sql and "FOR UPDATE" in sql]
