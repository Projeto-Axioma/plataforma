import base64
import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import segno

from app.core.rate_limit import qr_checkin_failure_limiter as qr_checkin_failure_limiter
from app.core.security import ensure_utc
from app.models.academic import AttendanceRecord, AttendanceStatus, ClassSession, SessionStatus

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


# --- Presença por QR -----------------------------------------------------------------
#
# Cada aula com QR aberto guarda um segredo aleatório (na coluna `qr_token_hash`, que
# antes guardava o hash de um token fixo). A partir dele e da chave do servidor, cada
# janela de 30 segundos tem o seu próprio token (no QR) e o seu próprio código curto.
# A tela da equipe pede um código novo a cada janela; um código emitido continua aceito
# por no máximo 5 minutos, então quem escaneou pouco antes da troca, ou uma tela que
# perdeu a rede no meio da renovação, não perde a chamada. Nenhum código vale depois
# de 5 minutos, nem depois de a equipe desativar o QR ou encerrar a chamada.

QR_WINDOW_SECONDS = 30
QR_MAX_TTL_SECONDS = 300
# Janelas anteriores à atual que ainda são aceitas: 9 x 30 s + a janela atual = 5 min.
QR_ACCEPTED_PAST_WINDOWS = QR_MAX_TTL_SECONDS // QR_WINDOW_SECONDS - 1
QR_SHORT_CODE_LENGTH = 6

# Falhas de check-in toleradas por aluno (código errado, vencido ou de outra turma).
QR_CHECKIN_MAX_FAILURES = 10
QR_CHECKIN_FAILURE_WINDOW_SECONDS = 600

_QR_TOKEN_RE = re.compile(r"^([0-9a-f]{32})\.([0-9]{1,12})\.([A-Za-z0-9_-]{43})$")


@dataclass(frozen=True)
class IssuedQRCode:
    token: str
    short_code: str
    expires_at: datetime
    checkin_url: str
    qr_url: str
    svg_data_uri: str


def qr_window(now: datetime) -> int:
    return int(ensure_utc(now).timestamp()) // QR_WINDOW_SECONDS


def _accepted_windows(now: datetime) -> range:
    current = qr_window(now)
    return range(current, current - QR_ACCEPTED_PAST_WINDOWS - 1, -1)


def _window_valid_until(window: int) -> datetime:
    end = (window + QR_ACCEPTED_PAST_WINDOWS + 1) * QR_WINDOW_SECONDS
    return datetime.fromtimestamp(end, tz=UTC)


def _qr_mac(secret: str, purpose: str, session: ClassSession, window: int) -> bytes:
    seed = session.qr_token_hash or ""
    message = f"axioma-qr:{purpose}:{session.id.hex}:{seed}:{window}"
    return hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).digest()


def qr_token_for_window(session: ClassSession, *, secret: str, window: int) -> str:
    mac = base64.urlsafe_b64encode(_qr_mac(secret, "token", session, window)).decode()
    return f"{session.id.hex}.{window}.{mac.rstrip('=')}"


def qr_short_code_for_window(session: ClassSession, *, secret: str, window: int) -> str:
    digest = _qr_mac(secret, "code", session, window)
    # 256 é múltiplo de 32 (tamanho do alfabeto): o resto da divisão não tem viés.
    return "".join(
        _SHORT_CODE_ALPHABET[byte % len(_SHORT_CODE_ALPHABET)]
        for byte in digest[:QR_SHORT_CODE_LENGTH]
    )


def qr_is_active(session: ClassSession, now: datetime) -> bool:
    return (
        session.status == SessionStatus.ABERTA
        and bool(session.qr_token_hash)
        and session.qr_expires_at is not None
        and ensure_utc(session.qr_expires_at) > ensure_utc(now)
    )


def issue_session_qr(
    session: ClassSession,
    *,
    secret: str,
    frontend_url: str,
    ttl_seconds: int,
    now: datetime,
    new_secret: bool,
) -> IssuedQRCode:
    """Emite o código da janela atual e prorroga o QR da aula por até 5 minutos.

    Com `new_secret`, troca o segredo da aula e invalida todos os códigos anteriores.
    """
    if new_secret or not session.qr_token_hash:
        session.qr_token_hash = secrets.token_hex(32)
    ttl = max(1, min(ttl_seconds, QR_MAX_TTL_SECONDS))
    session.qr_expires_at = ensure_utc(now) + timedelta(seconds=ttl)

    window = qr_window(now)
    token = qr_token_for_window(session, secret=secret, window=window)
    short_code = qr_short_code_for_window(session, secret=secret, window=window)
    session.qr_short_code = short_code
    expires_at = min(session.qr_expires_at, _window_valid_until(window))

    base = frontend_url.rstrip("/")
    # O QR leva o token no fragmento (#), que o navegador não envia ao servidor nem
    # grava nos logs de acesso; a página limpa o fragmento assim que o lê.
    qr_url = f"{base}/painel/presenca#token={token}"
    # Mantido no formato antigo só por compatibilidade da resposta da API; o site não
    # usa este campo e o QR projetado não o contém.
    checkin_url = f"{base}/painel/presenca?token={token}"
    qr = segno.make(qr_url, error="m")
    svg_data_uri = qr.svg_data_uri(scale=6, border=2, dark="#335c67", light="#f8f5ef")
    return IssuedQRCode(
        token=token,
        short_code=short_code,
        expires_at=expires_at,
        checkin_url=checkin_url,
        qr_url=qr_url,
        svg_data_uri=svg_data_uri,
    )


def clear_session_qr(session: ClassSession) -> None:
    session.qr_token_hash = None
    session.qr_short_code = None
    session.qr_expires_at = None


def parse_qr_token(token: str) -> tuple[UUID, int] | None:
    """Extrai a aula e a janela de um token de QR, sem validá-lo."""
    match = _QR_TOKEN_RE.fullmatch(token.strip())
    if match is None:
        return None
    return UUID(hex=match.group(1)), int(match.group(2))


def verify_qr_token(session: ClassSession, token: str, *, secret: str, now: datetime) -> bool:
    parsed = parse_qr_token(token)
    if parsed is None or parsed[0] != session.id or not qr_is_active(session, now):
        return False
    window = parsed[1]
    if window not in _accepted_windows(now):
        return False
    expected = qr_token_for_window(session, secret=secret, window=window)
    return hmac.compare_digest(expected.encode(), token.strip().encode())


def normalize_short_code(code: str) -> str | None:
    normalized = code.strip().upper()
    if len(normalized) != QR_SHORT_CODE_LENGTH or any(
        char not in _SHORT_CODE_ALPHABET for char in normalized
    ):
        return None
    return normalized


def verify_qr_short_code(
    session: ClassSession, code: str, *, secret: str, now: datetime
) -> bool:
    normalized = normalize_short_code(code)
    if normalized is None or not qr_is_active(session, now):
        return False
    matched = False
    for window in _accepted_windows(now):
        expected = qr_short_code_for_window(session, secret=secret, window=window)
        # Sem parada antecipada: o tempo não indica qual janela coincidiu.
        matched |= hmac.compare_digest(expected.encode(), normalized.encode())
    return matched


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
    # Regulamento 2027/1, 4.2: as faltas justificadas não entram no cálculo da frequência.
    # Contam só as sessões com presença ou com falta sem justificativa: P / (P + F).
    computable = present_count + absent_count
    if computable == 0:
        frequency_pct = 100.0
    else:
        frequency_pct = round((present_count / computable) * 100.0, 1)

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
