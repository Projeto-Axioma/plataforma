"""Fórmula de frequência do Regulamento 2027/1 (v1.1), seção 4.2.

A falta justificada não conta como falta: entra no cálculo como presença,
(P + J) / total de aulas. É a leitura mais favorável ao aluno, por decisão da
coordenação (20/12/2026), para não prejudicar quem justificou ausências.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.models.academic import AttendanceStatus, SessionStatus
from app.services.attendance import compute_student_attendance_summary

P = AttendanceStatus.PRESENTE
J = AttendanceStatus.JUSTIFICADA
F = AttendanceStatus.FALTA


def _summary(statuses: list[AttendanceStatus | None]):
    """Uma aula encerrada por posição; `None` é aula encerrada sem registro (vira falta)."""
    base = datetime(2027, 3, 1, tzinfo=UTC)
    sessions = []
    records = {}
    for index, status in enumerate(statuses):
        session = SimpleNamespace(
            id=uuid4(),
            session_date=(base + timedelta(days=index)).date(),
            created_at=base + timedelta(days=index),
            status=SessionStatus.ENCERRADA,
        )
        sessions.append(session)
        if status is not None:
            records[session.id] = SimpleNamespace(status=status)
    return compute_student_attendance_summary(sessions, records)


@pytest.mark.parametrize(
    ("statuses", "expected_pct", "eligible"),
    [
        ([P, P, P, F], 75.0, True),
        ([P, J, F, F], 50.0, False),
        ([P, J, J, J], 100.0, True),
        ([P, P, P, F, J, J, J, J], 87.5, True),
        ([P, F, J, J, J, J], 83.3, True),
        ([J, J, J], 100.0, True),
        ([], 100.0, True),  # nenhuma aula: 100%
        ([None, P], 50.0, False),  # aula encerrada sem registro conta como falta
    ],
)
def test_frequency_counts_justified_absences_in_favor_of_student(statuses, expected_pct, eligible):
    summary = _summary(statuses)
    assert summary.frequency_pct == expected_pct
    assert summary.eligible_certificate is eligible


def test_justified_absence_does_not_lower_frequency():
    without = _summary([P, P, P, F])
    with_justified = _summary([P, J, P, P, F])
    assert without.frequency_pct == 75.0
    assert with_justified.frequency_pct == 80.0  # (3 + 1) / 5: a justificada ajuda, não atrapalha
    assert with_justified.justified_count == 1


def test_dropout_alert_still_needs_two_consecutive_unjustified_absences():
    assert _summary([P, F, F]).dropout_alert is True
    assert _summary([F, F, P]).dropout_alert is False
    assert _summary([F, J, F]).dropout_alert is False
