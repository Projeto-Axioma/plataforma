import base64
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

import segno
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import ensure_utc
from app.models.academic import (
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    SessionStatus,
)
from app.services.audit import record_audit


@dataclass
class StudentAttendanceSummary:
    total_sessions: int
    present_count: int
    justified_count: int
    absent_count: int
    frequency_pct: float
    eligible_certificate: bool
    dropout_alert: bool


# --- QR Code da chamada ---------------------------------------------------------------
#
# Cada aula com QR aberto guarda um segredo aleatório (na coluna `qr_token_hash`). A partir
# dele e da chave do servidor, cada janela de 10 segundos tem o próprio código. Um código
# vale enquanto está na tela e por mais 20 segundos, o tempo de o celular abrir a página:
# uma foto mandada a quem está fora da sala chega tarde.
#
# O código só prova que o celular leu a tela agora. Quem é o aluno, a passkey dele diz
# (`services/passkeys.py`).

QR_WINDOW_SECONDS = 10
QR_ACCEPTED_PAST_WINDOWS = 2
# A tela da equipe recebe os próximos códigos de uma vez e pede outros a cada 30 segundos:
# uma queda de rede de até um minuto não interrompe a chamada.
QR_FRAMES = 9
QR_LIFETIME = timedelta(seconds=QR_WINDOW_SECONDS * (QR_FRAMES + QR_ACCEPTED_PAST_WINDOWS))

_QR_CODE_RE = re.compile(r"[A-Za-z0-9_-]{38}")


@dataclass(frozen=True)
class QRFrame:
    svg_data_uri: str
    # Quanto tempo o código fica na tela.
    seconds: float


def qr_window(now: datetime) -> int:
    return int(ensure_utc(now).timestamp()) // QR_WINDOW_SECONDS


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def qr_code_for_window(session: ClassSession, *, secret: str, window: int) -> str:
    """Código de uma janela: a aula em 22 caracteres e a assinatura em 16.

    Curto de propósito, para o QR ter poucos quadrados e ser lido do fundo da sala.
    """
    message = f"axioma-qr:{session.id.hex}:{session.qr_token_hash}:{window}"
    mac = hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()
    return _b64(session.id.bytes) + _b64(mac[:12])


def qr_is_open(session: ClassSession, now: datetime) -> bool:
    return (
        session.status == SessionStatus.ABERTA
        and session.qr_token_hash is not None
        and session.qr_expires_at is not None
        and ensure_utc(session.qr_expires_at) > ensure_utc(now)
    )


def show_qr(
    session: ClassSession, *, secret: str, frontend_url: str, now: datetime
) -> list[QRFrame]:
    """Abre o QR da aula, ou o mantém aberto, e devolve os próximos códigos da tela."""
    if not qr_is_open(session, now):
        session.qr_token_hash = secrets.token_hex(32)
    session.qr_expires_at = ensure_utc(now) + QR_LIFETIME

    # O código vai no fragmento (#), que o navegador não manda ao servidor do site.
    page = f"{frontend_url.rstrip('/')}/presenca#"
    current = qr_window(now)
    left_in_window = (current + 1) * QR_WINDOW_SECONDS - ensure_utc(now).timestamp()
    frames = []
    for offset in range(QR_FRAMES):
        code = qr_code_for_window(session, secret=secret, window=current + offset)
        # Sem `mask`, a biblioteca testa as oito possíveis, e isso se repete a cada código.
        # Quase preto no branco: as cores do site somem em um projetor com a sala clara.
        image = segno.make(page + code, error="m", mask=3).svg_data_uri(
            scale=6, border=2, dark="#142227", light="#ffffff"
        )
        frames.append(QRFrame(image, QR_WINDOW_SECONDS if offset else left_in_window))
    return frames


def hide_qr(session: ClassSession) -> None:
    session.qr_token_hash = None
    session.qr_expires_at = None


def session_of_code(code: str) -> UUID | None:
    """A aula de um código de QR, ainda sem conferir a assinatura."""
    if _QR_CODE_RE.fullmatch(code) is None:
        return None
    return UUID(bytes=base64.urlsafe_b64decode(code[:22] + "=="))


def is_current_code(session: ClassSession, code: str, *, secret: str, now: datetime) -> bool:
    if not qr_is_open(session, now):
        return False
    current = qr_window(now)
    accepted = range(current - QR_ACCEPTED_PAST_WINDOWS, current + 1)
    return any(
        hmac.compare_digest(qr_code_for_window(session, secret=secret, window=window), code)
        for window in accepted
    )


# --- Marcação --------------------------------------------------------------------------


async def lock_session(db: AsyncSession, session_id: UUID) -> ClassSession | None:
    """Trava a aula. Quem lança, confirma ou encerra passa por aqui, um de cada vez.

    Sem a trava, uma presença do celular que entrasse no meio de um lançamento da equipe se
    perderia ou derrubaria o lançamento.
    """
    return await db.scalar(
        select(ClassSession)
        .where(ClassSession.id == session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def check_in(
    db: AsyncSession, session: ClassSession, student_id: UUID, now: datetime
) -> bool:
    """Dá a presença pelo celular, com a aula já travada. Falso se a equipe lançou outra coisa.

    O lançamento da equipe vale mais: a tentativa só fica anotada, e a chamada a mostra.
    """
    record = await db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_user_id == student_id,
        )
    )
    if record is None:
        db.add(
            AttendanceRecord(
                session_id=session.id,
                student_user_id=student_id,
                status=AttendanceStatus.PRESENTE,
                method=AttendanceMethod.QR,
                recorded_by_id=student_id,
            )
        )
        await record_audit(
            db, actor_id=student_id, action="academic.qr_checkin", target=str(session.id)
        )
        return True
    if record.status == AttendanceStatus.PRESENTE:
        return True
    if record.refused_checkin_at is None:
        # Só a primeira tentativa entra na auditoria, para repetir não a encher.
        await record_audit(
            db,
            actor_id=student_id,
            action="academic.qr_checkin_blocked",
            target=str(session.id),
            metadata={"existing_status": record.status.value},
        )
    record.refused_checkin_at = now
    return False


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
