"""Presença por QR (T-07): EXM-05 e WEB-08.

Cobre a validade máxima de 5 minutos por código, a renovação a cada 30 segundos sem
derrubar quem escaneou o código anterior, o check-in que não desfaz lançamento manual,
o limite de tentativas por aluno e o token no fragmento da URL do QR.
"""

from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import pytest
import segno
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1 import academic as academic_module
from app.core.config import Settings
from app.models.academic import (
    AttendanceMethod,
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    SessionStatus,
)
from app.models.audit import AuditLog
from app.models.user import UserRole
from app.services import attendance as attendance_service

T0 = datetime(2027, 3, 13, 12, 0, 0, tzinfo=UTC)  # início exato de uma janela de 30 s
CHECKIN = "/api/v1/academic/attendance/qr-checkin"


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def set(self, delta: timedelta) -> None:
        self.now = T0 + delta


@pytest.fixture(autouse=True)
def _reset_qr_limiter() -> None:
    attendance_service.qr_checkin_failure_limiter.reset()


@pytest.fixture
async def other_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession]:
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock(T0)
    monkeypatch.setattr(academic_module, "utc_now", fake)
    return fake


async def _login(client: AsyncClient, role: UserRole) -> dict[str, object]:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


async def _open_calc_session_id(client: AsyncClient) -> str:
    """Encontro 2 de Cálculo: aberto no seed, com o aluno de teste matriculado."""
    courses = (await client.get("/api/v1/academic/courses")).json()
    calc = next(c for c in courses if c["slug"] == "calculo-probabilidade")
    sessions = (await client.get(f"/api/v1/academic/courses/{calc['id']}/sessions")).json()
    return next(s["id"] for s in sessions if s["status"] == "aberta")


async def _open_qr(client: AsyncClient, session_id: str, ttl_minutes: int = 5) -> dict:
    resp = await client.post(
        f"/api/v1/academic/sessions/{session_id}/qr/open",
        json={"ttl_minutes": ttl_minutes},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _token_of(qr: dict) -> str:
    return parse_qs(urlparse(qr["checkin_url"]).query)["token"][0]


async def _staff_row(client: AsyncClient, session_id: str, student_id: str) -> dict:
    resp = await client.get(f"/api/v1/academic/sessions/{session_id}/attendance")
    assert resp.status_code == 200, resp.text
    return next(r for r in resp.json()["rows"] if r["student_user_id"] == student_id)


async def _load_session(db_session: AsyncSession, session_id: str) -> ClassSession:
    db_session.expire_all()
    return (
        await db_session.execute(
            select(ClassSession).where(ClassSession.id == UUID(session_id))
        )
    ).scalar_one()


# --- Validade máxima e renovação ----------------------------------------------------


async def test_qr_validity_is_capped_at_five_minutes_even_for_old_clients(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)

    # Um cliente antigo ainda pede 240 minutos: a API aceita, mas limita a 5.
    qr = await _open_qr(client, session_id, ttl_minutes=240)
    expires_at = datetime.fromisoformat(qr["expires_at"])
    assert expires_at <= T0 + timedelta(minutes=5)
    stored = await _load_session(db_session, session_id)
    assert attendance_service.qr_is_active(stored, T0 + timedelta(seconds=299))
    assert not attendance_service.qr_is_active(stored, T0 + timedelta(seconds=301))

    await _login(client, UserRole.ALUNO)
    clock.set(timedelta(minutes=5, seconds=1))
    late = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
    assert late.status_code == 400
    late_token = await client.post(CHECKIN, json={"token": _token_of(qr)})
    assert late_token.status_code == 400


async def test_code_older_than_five_minutes_is_rejected_even_with_qr_renewed(
    client: AsyncClient, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)

    # A tela da equipe continua renovando; o QR da aula segue ativo.
    for seconds in range(30, 330, 30):
        clock.set(timedelta(seconds=seconds))
        await _open_qr(client, session_id)

    await _login(client, UserRole.ALUNO)
    clock.set(timedelta(seconds=300))
    by_code = await client.post(CHECKIN, json={"short_code": first["short_code"]})
    assert by_code.status_code == 400
    by_token = await client.post(CHECKIN, json={"token": _token_of(first)})
    assert by_token.status_code == 400


async def test_renewal_rotates_code_and_keeps_recent_codes_valid(
    client: AsyncClient, clock: Clock
) -> None:
    """Quem escaneou pouco antes da troca, ou a tela que perdeu a rede, não perde a chamada."""
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)

    clock.set(timedelta(seconds=30))
    renewed = await _open_qr(client, session_id)
    assert renewed["short_code"] != first["short_code"]
    assert _token_of(renewed) != _token_of(first)

    # 4min59s depois de emitido, o primeiro código ainda vale.
    await _login(client, UserRole.ALUNO)
    clock.set(timedelta(seconds=299))
    ok = await client.post(CHECKIN, json={"token": _token_of(first)})
    assert ok.status_code == 200, ok.text


async def test_renewal_is_not_audited_but_opening_is(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    await _open_qr(client, session_id)
    for seconds in (30, 60, 90):
        clock.set(timedelta(seconds=seconds))
        await _open_qr(client, session_id)

    opened = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "academic.qr_opened")
            )
        )
        .scalars()
        .all()
    )
    assert len(opened) == 1
    assert opened[0].metadata_json["ttl_seconds"] == 300


async def test_closing_qr_invalidates_previous_codes(
    client: AsyncClient, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)
    closed = await client.post(f"/api/v1/academic/sessions/{session_id}/qr/close")
    assert closed.status_code == 200
    reopened = await _open_qr(client, session_id)
    assert reopened["short_code"] != first["short_code"]

    await _login(client, UserRole.ALUNO)
    clock.set(timedelta(seconds=10))
    stale = await client.post(CHECKIN, json={"token": _token_of(first)})
    assert stale.status_code == 400
    fresh = await client.post(CHECKIN, json={"short_code": reopened["short_code"].lower()})
    assert fresh.status_code == 200, fresh.text


async def test_forged_and_future_tokens_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    clock: Clock,
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    token = _token_of(qr)
    session_hex, window, _mac = token.split(".")
    stored = await _load_session(db_session, session_id)

    future = attendance_service.qr_token_for_window(
        stored, secret=test_settings.jwt_secret_key, window=int(window) + 1
    )
    wrong_secret = attendance_service.qr_token_for_window(
        stored, secret="outra-chave-com-mais-de-32-caracteres-xx", window=int(window)
    )
    forged = [
        f"{session_hex}.{window}.{'A' * 43}",
        f"{uuid4().hex}.{window}.{_mac}",
        future,
        wrong_secret,
        token + "x",
        token.replace(".", "-"),
    ]

    await _login(client, UserRole.ALUNO)
    for candidate in forged:
        resp = await client.post(CHECKIN, json={"token": candidate})
        assert resp.status_code == 400, candidate


# --- Check-in não sobrescreve lançamento manual -------------------------------------


@pytest.mark.parametrize("manual_status", ["falta", "justificada"])
async def test_qr_checkin_does_not_override_manual_record(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: Clock,
    manual_status: str,
) -> None:
    aluno = await _login(client, UserRole.ALUNO)
    student_id = str(aluno["id"])
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    marked = await client.put(
        f"/api/v1/academic/sessions/{session_id}/attendance",
        json={"records": [{"student_user_id": student_id, "status": manual_status}]},
    )
    assert marked.status_code == 200, marked.text

    await _login(client, UserRole.ALUNO)
    by_code = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
    assert by_code.status_code == 409
    by_token = await client.post(CHECKIN, json={"token": _token_of(qr)})
    assert by_token.status_code == 409

    db_session.expire_all()
    record = (
        await db_session.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.session_id == UUID(session_id),
                AttendanceRecord.student_user_id == UUID(student_id),
            )
        )
    ).scalar_one()
    assert record.status == AttendanceStatus(manual_status)
    assert record.method == AttendanceMethod.MANUAL

    blocked = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "academic.qr_checkin_blocked")
            )
        )
        .scalars()
        .all()
    )
    assert len(blocked) == 2
    assert blocked[0].metadata_json["existing_status"] == manual_status


async def test_qr_checkin_keeps_manual_presence_and_is_idempotent(
    client: AsyncClient, clock: Clock
) -> None:
    aluno = await _login(client, UserRole.ALUNO)
    student_id = str(aluno["id"])
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    await client.put(
        f"/api/v1/academic/sessions/{session_id}/attendance",
        json={"records": [{"student_user_id": student_id, "status": "presente"}]},
    )

    await _login(client, UserRole.ALUNO)
    for _ in range(2):
        resp = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
        assert resp.status_code == 200, resp.text

    await _login(client, UserRole.MEMBRO)
    row = await _staff_row(client, session_id, student_id)
    assert row["status"] == "presente"
    assert row["method"] == "manual"


async def test_repeated_qr_checkin_keeps_single_qr_record(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    aluno = await _login(client, UserRole.ALUNO)
    student_id = str(aluno["id"])
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)

    await _login(client, UserRole.ALUNO)
    for _ in range(2):
        resp = await client.post(CHECKIN, json={"token": _token_of(qr)})
        assert resp.status_code == 200, resp.text

    db_session.expire_all()
    records = (
        (
            await db_session.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == UUID(session_id),
                    AttendanceRecord.student_user_id == UUID(student_id),
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(records) == 1
    assert records[0].method == AttendanceMethod.QR


# --- Limite de tentativas -----------------------------------------------------------


async def test_failed_checkins_are_rate_limited_per_student(
    client: AsyncClient, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)

    await _login(client, UserRole.ALUNO)
    wrong = "ZZZZZ2" if qr["short_code"] != "ZZZZZ2" else "ZZZZZ3"
    for _ in range(attendance_service.QR_CHECKIN_MAX_FAILURES):
        resp = await client.post(CHECKIN, json={"short_code": wrong})
        assert resp.status_code == 400

    blocked = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    blocked_token = await client.post(CHECKIN, json={"token": _token_of(qr)})
    assert blocked_token.status_code == 429


async def test_successful_checkins_do_not_consume_the_failure_limit(
    client: AsyncClient, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)

    await _login(client, UserRole.ALUNO)
    for _ in range(attendance_service.QR_CHECKIN_MAX_FAILURES + 2):
        resp = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
        assert resp.status_code == 200, resp.text


# --- Token no fragmento da URL (WEB-08) ---------------------------------------------


async def test_projected_qr_carries_token_in_url_fragment(
    client: AsyncClient, test_settings: Settings, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    token = _token_of(qr)

    fragment_url = f"{test_settings.frontend_url}/painel/presenca#token={token}"
    expected_svg = segno.make(fragment_url, error="m").svg_data_uri(
        scale=6, border=2, dark="#335c67", light="#f8f5ef"
    )
    assert qr["qr_svg_data_uri"] == expected_svg


def test_issue_session_qr_builds_fragment_url() -> None:
    session = ClassSession(
        id=uuid4(),
        course_id=uuid4(),
        topic="Aula",
        status=SessionStatus.ABERTA,
    )
    issued = attendance_service.issue_session_qr(
        session,
        secret="chave-de-teste-com-mais-de-32-caracteres",
        frontend_url="https://exemplo.test/",
        ttl_seconds=20 * 60,
        now=T0,
        new_secret=True,
    )
    assert issued.qr_url == f"https://exemplo.test/painel/presenca#token={issued.token}"
    assert "?" not in issued.qr_url
    assert issued.expires_at == T0 + timedelta(minutes=5)
    assert session.qr_expires_at == T0 + timedelta(minutes=5)


# --- Renovação automática separada da abertura ---------------------------------------


async def _renew_qr(client: AsyncClient, session_id: str):
    return await client.post(
        f"/api/v1/academic/sessions/{session_id}/qr/open",
        json={"ttl_minutes": 5, "renew": True},
    )


async def test_renewal_without_an_open_qr_returns_409_and_does_not_open_one(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)

    resp = await _renew_qr(client, session_id)
    assert resp.status_code == 409, resp.text

    stored = await _load_session(db_session, session_id)
    assert stored.qr_token_hash is None and stored.qr_short_code is None
    assert stored.qr_expires_at is None


async def test_renewal_after_the_qr_was_closed_cannot_reopen_it(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    """Outro aparelho (ou uma renovação em voo) não reativa um QR que a equipe desativou."""
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)
    closed = await client.post(f"/api/v1/academic/sessions/{session_id}/qr/close")
    assert closed.status_code == 200

    clock.set(timedelta(seconds=30))
    assert (await _renew_qr(client, session_id)).status_code == 409
    stored = await _load_session(db_session, session_id)
    assert stored.qr_token_hash is None and stored.qr_expires_at is None

    await _login(client, UserRole.ALUNO)
    assert (await client.post(CHECKIN, json={"short_code": first["short_code"]})).status_code == 400

    # Abrir manualmente (sem `renew`) continua funcionando depois de desativar.
    await _login(client, UserRole.MEMBRO)
    reopened = await _open_qr(client, session_id)
    assert reopened["short_code"] != first["short_code"]


async def test_renewal_of_an_active_qr_keeps_the_secret_and_the_audit_quiet(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)
    secret_before = (await _load_session(db_session, session_id)).qr_token_hash

    clock.set(timedelta(seconds=30))
    renewed = await _renew_qr(client, session_id)
    assert renewed.status_code == 200, renewed.text
    assert (await _load_session(db_session, session_id)).qr_token_hash == secret_before

    # O código emitido antes da renovação continua aceito.
    await _login(client, UserRole.ALUNO)
    scan = await client.post(CHECKIN, json={"short_code": first["short_code"]})
    assert scan.status_code == 200, scan.text
    opened = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "academic.qr_opened")
            )
        )
        .scalars()
        .all()
    )
    assert len(opened) == 1


async def test_renewal_recovers_a_qr_that_only_expired_during_a_network_outage(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    """Sem rede por mais de 5 minutos o QR vence, mas ninguém o desativou: a tela volta."""
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    first = await _open_qr(client, session_id)
    secret_before = (await _load_session(db_session, session_id)).qr_token_hash

    clock.set(timedelta(minutes=12))
    renewed = await _renew_qr(client, session_id)
    assert renewed.status_code == 200, renewed.text
    assert renewed.json()["short_code"] != first["short_code"]
    # Segredo novo: nenhum código de antes da queda volta a valer.
    assert (await _load_session(db_session, session_id)).qr_token_hash != secret_before

    await _login(client, UserRole.ALUNO)
    stale = await client.post(CHECKIN, json={"token": _token_of(first)})
    assert stale.status_code == 400
    fresh = await client.post(CHECKIN, json={"short_code": renewed.json()["short_code"]})
    assert fresh.status_code == 200, fresh.text


async def test_qr_response_tells_the_remaining_seconds_from_the_server_clock(
    client: AsyncClient, clock: Clock
) -> None:
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    now = T0 + timedelta(seconds=7)
    clock.set(timedelta(seconds=7))
    qr = await _open_qr(client, session_id)
    expires_at = datetime.fromisoformat(qr["expires_at"])
    assert qr["remaining_seconds"] == int((expires_at - now).total_seconds())
    assert 0 < qr["remaining_seconds"] <= 300


# --- Revisão: corrida no check-in e abuso do bloqueio ---------------------------------


async def test_simultaneous_checkin_of_same_student_returns_200(
    client: AsyncClient,
    db_session: AsyncSession,
    other_session: AsyncSession,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Outra requisição do mesmo aluno grava o registro entre a checagem e o commit.

    O rollback do IntegrityError expira o aluno carregado; sem recarregá-lo, a resposta
    falhava com erro 500 (IO fora do contexto assíncrono) em vez de 200.
    """
    aluno = await _login(client, UserRole.ALUNO)
    student_id = UUID(str(aluno["id"]))
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)

    original = academic_module.record_audit

    async def _racing(db: AsyncSession, **kwargs: object) -> object:
        if kwargs.get("action") == "academic.qr_checkin":
            other_session.add(
                AttendanceRecord(
                    session_id=UUID(session_id),
                    student_user_id=student_id,
                    status=AttendanceStatus.PRESENTE,
                    method=AttendanceMethod.QR,
                    recorded_by_id=student_id,
                )
            )
            await other_session.commit()
        return await original(db, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(academic_module, "record_audit", _racing)
    await _login(client, UserRole.ALUNO)
    resp = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
    assert resp.status_code == 200, resp.text

    db_session.expire_all()
    records = (
        (
            await db_session.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == UUID(session_id),
                    AttendanceRecord.student_user_id == student_id,
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(records) == 1


@pytest.mark.parametrize("staff_status", [AttendanceStatus.FALTA, AttendanceStatus.JUSTIFICADA])
async def test_checkin_racing_a_staff_entry_is_refused_with_409(
    client: AsyncClient,
    db_session: AsyncSession,
    other_session: AsyncSession,
    clock: Clock,
    monkeypatch: pytest.MonkeyPatch,
    staff_status: AttendanceStatus,
) -> None:
    """A equipe lança falta/justificada entre a consulta e o commit do check-in.

    O conflito na restrição única não pode virar "Presença confirmada": a resposta é 409,
    como no caminho normal, e o lançamento da equipe fica como está.
    """
    aluno = await _login(client, UserRole.ALUNO)
    student_id = UUID(str(aluno["id"]))
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)

    original = academic_module.record_audit

    async def _racing(db: AsyncSession, **kwargs: object) -> object:
        if kwargs.get("action") == "academic.qr_checkin":
            other_session.add(
                AttendanceRecord(
                    session_id=UUID(session_id),
                    student_user_id=student_id,
                    status=staff_status,
                    method=AttendanceMethod.MANUAL,
                )
            )
            await other_session.commit()
        return await original(db, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(academic_module, "record_audit", _racing)
    await _login(client, UserRole.ALUNO)
    resp = await client.post(CHECKIN, json={"short_code": qr["short_code"]})
    assert resp.status_code == 409, resp.text

    db_session.expire_all()
    records = (
        (
            await db_session.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.session_id == UUID(session_id),
                    AttendanceRecord.student_user_id == student_id,
                )
            )
        )
        .scalars()
        .all()
    )
    assert [(r.status, r.method) for r in records] == [(staff_status, AttendanceMethod.MANUAL)]
    actions = set(
        (await db_session.execute(select(AuditLog.action).where(AuditLog.actor_id == student_id)))
        .scalars()
        .all()
    )
    assert "academic.qr_checkin_blocked" in actions
    assert "academic.qr_checkin" not in actions


async def test_blocked_checkins_count_toward_the_attempt_limit(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    """Aluno com falta lançada que repete o check-in não enche a auditoria sem limite."""
    aluno = await _login(client, UserRole.ALUNO)
    student_id = str(aluno["id"])
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    marked = await client.put(
        f"/api/v1/academic/sessions/{session_id}/attendance",
        json={"records": [{"student_user_id": student_id, "status": "falta"}]},
    )
    assert marked.status_code == 200, marked.text

    await _login(client, UserRole.ALUNO)
    statuses = [
        (await client.post(CHECKIN, json={"short_code": qr["short_code"]})).status_code
        for _ in range(attendance_service.QR_CHECKIN_MAX_FAILURES + 5)
    ]
    assert statuses[: attendance_service.QR_CHECKIN_MAX_FAILURES] == [409] * (
        attendance_service.QR_CHECKIN_MAX_FAILURES
    )
    assert set(statuses[attendance_service.QR_CHECKIN_MAX_FAILURES :]) == {429}

    db_session.expire_all()
    blocked = (
        (
            await db_session.execute(
                select(AuditLog).where(AuditLog.action == "academic.qr_checkin_blocked")
            )
        )
        .scalars()
        .all()
    )
    assert len(blocked) == attendance_service.QR_CHECKIN_MAX_FAILURES


async def test_renewal_after_session_closed_returns_400_and_codes_stop_working(
    client: AsyncClient, clock: Clock
) -> None:
    """A tela da equipe para de renovar ao receber 400; os códigos antigos também morrem."""
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    qr = await _open_qr(client, session_id)
    closed = await client.post(f"/api/v1/academic/sessions/{session_id}/close")
    assert closed.status_code == 200, closed.text

    clock.set(timedelta(seconds=30))
    renewal = await client.post(
        f"/api/v1/academic/sessions/{session_id}/qr/open", json={"ttl_minutes": 5}
    )
    assert renewal.status_code == 400

    await _login(client, UserRole.ALUNO)
    assert (await client.post(CHECKIN, json={"short_code": qr["short_code"]})).status_code == 400
    assert (await client.post(CHECKIN, json={"token": _token_of(qr)})).status_code == 400


async def test_qr_active_before_the_deploy_keeps_working_after_renewal(
    client: AsyncClient, db_session: AsyncSession, clock: Clock
) -> None:
    """Aula com QR aberto pelo código antigo (hash SHA-256 na coluna) no momento do deploy."""
    await _login(client, UserRole.MEMBRO)
    session_id = await _open_calc_session_id(client)
    legacy_hash = "a" * 64
    stored = await _load_session(db_session, session_id)
    stored.qr_token_hash = legacy_hash
    stored.qr_short_code = "ABC234"
    stored.qr_expires_at = T0 + timedelta(minutes=10)
    await db_session.commit()

    qr = await _open_qr(client, session_id)
    assert (await _load_session(db_session, session_id)).qr_token_hash == legacy_hash

    await _login(client, UserRole.ALUNO)
    assert (await client.post(CHECKIN, json={"short_code": qr["short_code"]})).status_code == 200
