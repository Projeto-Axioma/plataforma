import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import segno

from app.models.academic import AttendanceRecord, AttendanceStatus, ClassSession, SessionStatus
from app.models.base import utc_now

_SHORT_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


@dataclass
class StudentAttendanceSummary:
    total_sessions: int
    present_count: int
    justified_count: int
    absent_count: int
    frequency_pct: float
    eligible_certificate: bool
    dropout_alert: bool


def hash_qr_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_rotating_qr(
    session: ClassSession,
    *,
    frontend_url: str,
    ttl_minutes: int = 20,
) -> tuple[str, str, datetime, str, str]:
    """Gera token rotativo SHA-256, código curto e SVG do QR Code da aula."""
    raw_token = secrets.token_urlsafe(24)
    short_code = "".join(secrets.choice(_SHORT_CODE_ALPHABET) for _ in range(6))
    expires_at = utc_now() + timedelta(minutes=ttl_minutes)

    session.qr_token_hash = hash_qr_token(raw_token)
    session.qr_short_code = short_code
    session.qr_expires_at = expires_at

    checkin_url = f"{frontend_url.rstrip('/')}/painel/presenca?token={raw_token}"
    qr = segno.make(checkin_url, error="m")
    svg_data_uri = qr.svg_data_uri(scale=6, border=2, dark="#335c67", light="#f8f5ef")
    return raw_token, short_code, expires_at, checkin_url, svg_data_uri


def compute_student_attendance_summary(
    sessions: list[ClassSession],
    records_by_session: dict[UUID, AttendanceRecord],
) -> StudentAttendanceSummary:
    ordered_sessions = sorted(
        sessions,
        key=lambda item: (item.session_date, item.created_at),
    )

    present_count = 0
    justified_count = 0
    absent_count = 0
    counted_statuses: list[AttendanceStatus] = []

    for session in ordered_sessions:
        record = records_by_session.get(session.id)
        if record is not None:
            counted_statuses.append(record.status)
            if record.status == AttendanceStatus.PRESENTE:
                present_count += 1
            elif record.status == AttendanceStatus.JUSTIFICADA:
                justified_count += 1
            else:
                absent_count += 1
        elif session.status == SessionStatus.ENCERRADA:
            counted_statuses.append(AttendanceStatus.FALTA)
            absent_count += 1

    total_sessions = len(counted_statuses)
    if total_sessions == 0:
        frequency_pct = 100.0
    else:
        attended = present_count + justified_count
        frequency_pct = round((attended / total_sessions) * 100.0, 1)

    dropout_alert = (
        len(counted_statuses) >= 2
        and counted_statuses[-1] == AttendanceStatus.FALTA
        and counted_statuses[-2] == AttendanceStatus.FALTA
    )

    return StudentAttendanceSummary(
        total_sessions=total_sessions,
        present_count=present_count,
        justified_count=justified_count,
        absent_count=absent_count,
        frequency_pct=frequency_pct,
        eligible_certificate=frequency_pct >= 75.0,
        dropout_alert=dropout_alert,
    )
