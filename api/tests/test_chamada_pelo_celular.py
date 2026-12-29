"""Chamada pelo celular cadastrado: o QR de segundos, a passkey, a confirmação da equipe, os
lançamentos à mão na mesma lista e a contagem da sala."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
import segno
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import academic, checkin
from app.core.config import Settings
from app.models.academic import AttendanceRecord, ClassSession, StudentPhone
from app.models.audit import AuditLog
from app.models.selection import ApplicationStatus
from app.models.user import UserRole
from app.services import attendance, passkeys
from app.services.passkeys import Ticket
from tests.soft_phone import NOT_UNLOCKED, AlreadyRegistered, SoftPhone
from tests.sql_locks import capture_selects, locked_selects
from tests.turma import Person, School

API = "/api/v1"
TURMA = "calculo-probabilidade"
T0 = datetime(2027, 3, 13, 12, 0, 3, tzinfo=UTC)  # três segundos dentro de uma janela


@dataclass
class Room:
    """A sala de uma turma: a aula aberta, quem dá aula e o relógio."""

    client: AsyncClient
    db: AsyncSession
    settings: Settings
    school: School
    teacher: Person
    session: str
    now: datetime = T0

    async def call(self, person: Person | None, method: str, path: str, **kwargs) -> Response:
        headers = person.headers if person else {}
        return await self.client.request(method, API + path, headers=headers, **kwargs)

    async def ok(self, person: Person | None, method: str, path: str, **kwargs) -> dict:
        resp = await self.call(person, method, path, **kwargs)
        assert resp.is_success, resp.text
        return resp.json() if resp.content else {}

    async def new_session(self, turma: str = TURMA) -> str:
        path = f"/academic/courses/{self.school.courses[turma]}/sessions"
        body = {"session_date": "2027-03-13", "topic": "Aula de teste"}
        return (await self.ok(self.teacher, "POST", path, json=body))["id"]

    # Na tela da equipe
    async def show_qr(self, session: str | None = None, *, renew: bool = False) -> Response:
        path = f"/academic/sessions/{session or self.session}/qr/open"
        return await self.call(self.teacher, "POST", path, json={"renew": renew})

    async def code(self, session: str | None = None) -> str:
        """O código que está na tela agora."""
        found = await self.db.get(ClassSession, UUID(session or self.session))
        await self.db.refresh(found)
        window = attendance.qr_window(self.now)
        return attendance.qr_code_for_window(
            found, secret=self.settings.jwt_secret_key, window=window
        )

    async def roll(self, session: str | None = None) -> dict[str, dict]:
        path = f"/academic/sessions/{session or self.session}/attendance"
        rows = (await self.ok(self.teacher, "GET", path))["rows"]
        return {row["full_name"]: row for row in rows}

    async def mark(self, status: str, *people: Person) -> dict:
        path = f"/academic/sessions/{self.session}/attendance"
        records = [{"student_user_id": str(p.id), "status": status} for p in people]
        return await self.ok(self.teacher, "PUT", path, json={"records": records})

    async def close(self, **body: object) -> Response:
        path = f"/academic/sessions/{self.session}/close"
        return await self.call(self.teacher, "POST", path, json=body)

    async def confirm(self, name: str) -> None:
        phone = (await self.roll())[name]["waiting_phone"]
        await self.ok(self.teacher, "POST", f"/academic/phones/{phone['id']}/confirm")

    # No celular do aluno
    async def scan(self, session: str | None = None) -> dict:
        body = {"code": await self.code(session)}
        return await self.ok(None, "POST", "/checkin/scan", json=body)

    async def register(self, student: Person, phone: SoftPhone) -> dict:
        asked = await self.ok(student, "POST", "/checkin/phone/options")
        body = {"ticket": asked["ticket"], "credential": phone.create(asked["options"])}
        headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 14; Pixel 8)"}
        headers |= student.headers
        resp = await self.client.post(f"{API}/checkin/phone", json=body, headers=headers)
        assert resp.status_code == 201, resp.text
        return resp.json()

    async def arrive(self, phone: SoftPhone, session: str | None = None) -> Response:
        """Lê o QR e assina com o celular, sem login."""
        read = await self.scan(session)
        body = {"ticket": read["ticket"], "credential": phone.sign(read["options"])}
        return await self.call(None, "POST", "/checkin", json=body)

    async def with_phone(self, student: Person, name: str) -> SoftPhone:
        """Celular cadastrado e já confirmado em outra aula."""
        phone = SoftPhone()
        await self.register(student, phone)
        await self.confirm(name)
        return phone


@pytest.fixture
async def room(
    client: AsyncClient,
    db_session: AsyncSession,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> Room:
    school = await School.open(db_session, test_settings)
    teacher = await school.staff("Marina Prof")
    room = Room(client, db_session, test_settings, school, teacher, session="")
    for module in (academic, checkin):
        monkeypatch.setattr(module, "utc_now", lambda: room.now)
    room.session = await room.new_session()
    assert (await room.show_qr()).is_success
    return room


@pytest.fixture
def student(room: Room) -> Callable[[str], Awaitable[Person]]:
    async def enroll(name: str, *turmas: str) -> Person:
        return await room.school.student(name, *(turmas or (TURMA,)))

    return enroll


Enroll = Callable[..., Awaitable[Person]]


# --- O QR da tela -----------------------------------------------------------------------


async def test_a_code_lasts_twenty_seconds_after_leaving_the_screen(room: Room) -> None:
    code = await room.code()
    # A janela vai até 12:00:10, e o código, até 12:00:30.
    for seconds, accepted in ((0, True), (26, True), (27, False)):
        room.now = T0 + timedelta(seconds=seconds)
        resp = await room.call(None, "POST", "/checkin/scan", json={"code": code})
        assert resp.status_code == (200 if accepted else 400), seconds
    assert resp.json()["detail"].startswith("Este código já mudou.")


async def test_the_screen_gets_the_next_codes_at_once(
    room: Room, monkeypatch: pytest.MonkeyPatch
) -> None:
    urls: list[str] = []
    make = segno.make
    monkeypatch.setattr(segno, "make", lambda url, **kw: urls.append(url) or make(url, **kw))
    frames = (await room.show_qr(renew=True)).json()["frames"]

    assert [frame["seconds"] for frame in frames] == [7, *[10] * 8]
    assert all(frame["svg_data_uri"].startswith("data:image/svg+xml") for frame in frames)
    # O último ainda vale quando chega a vez dele, mesmo sem a tela conseguir renovar.
    room.now = T0 + timedelta(seconds=7 + 7 * 10)
    page, last = urls[-1].split("#")
    assert page == "http://localhost:5000/presenca"
    assert last == await room.code()
    await room.ok(None, "POST", "/checkin/scan", json={"code": last})


async def test_codes_that_were_not_on_the_screen_are_refused(room: Room) -> None:
    code = await room.code()
    other = await room.new_session()
    room.now = T0 + timedelta(seconds=10)
    from_the_future = await room.code()
    room.now = T0
    forged = code[:-1] + ("A" if code[-1] != "A" else "B")
    never_opened = await room.code(other)
    for bad in ("", "curto", forged, from_the_future, never_opened, code + "A", "é" * 38):
        resp = await room.call(None, "POST", "/checkin/scan", json={"code": bad})
        assert resp.status_code == 400, bad


async def test_closing_the_qr_stops_its_codes_and_the_other_screens(room: Room) -> None:
    code = await room.code()
    path = f"/academic/sessions/{room.session}/qr/close"
    assert (await room.ok(room.teacher, "POST", path))["qr_expires_at"] is None
    resp = await room.call(None, "POST", "/checkin/scan", json={"code": code})
    assert resp.status_code == 400
    assert (await room.show_qr(renew=True)).status_code == 409
    # Aberto de novo, o QR tem outro segredo: os códigos de antes não voltam a valer.
    assert (await room.show_qr()).is_success
    resp = await room.call(None, "POST", "/checkin/scan", json={"code": code})
    assert resp.status_code == 400


async def test_two_screens_show_the_same_code_and_opening_is_audited_once(room: Room) -> None:
    code = await room.code()
    assert (await room.show_qr()).is_success
    assert (await room.show_qr(renew=True)).is_success
    assert await room.code() == code
    opened = select(func.count()).where(AuditLog.action == "academic.qr_opened")
    assert await room.db.scalar(opened) == 1


async def test_a_screen_that_lost_the_network_comes_back(room: Room) -> None:
    room.now = T0 + timedelta(minutes=10)
    # Sem uma tela que o mostre, nem o código da vez vale.
    body = {"code": await room.code()}
    assert (await room.call(None, "POST", "/checkin/scan", json=body)).status_code == 400
    assert (await room.show_qr(renew=True)).is_success
    await room.scan()


async def test_a_closed_roll_has_no_qr(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    await room.register(ana, SoftPhone())
    code, read = await room.code(), await room.scan()
    assert (await room.close()).is_success
    assert (await room.show_qr()).status_code == 400
    ticket = {"ticket": read["ticket"]}
    for person, path, body in (
        (None, "/checkin/scan", {"code": code}),
        (None, "/checkin", {**ticket, "credential": {"id": "x"}}),
        (ana, "/checkin/phone/waiting", ticket),
    ):
        resp = await room.call(person, "POST", path, json=body)
        assert resp.status_code == 409
        assert "já foi encerrada" in resp.json()["detail"]


# --- Cadastro e presença ------------------------------------------------------------------


async def test_first_class_then_every_saturday(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    phone = SoftPhone()
    phones = await room.register(ana, phone)
    assert phones["confirmed"] is None
    assert phones["waiting"]["label"] == "Android"
    assert (await room.roll())["Ana"]["waiting_phone"]["scanned_here"] is False

    # Na sala, o celular novo espera a equipe, e nada entra na chamada.
    waiting = (await room.arrive(phone)).json()
    assert waiting["status"] == "aguardando"
    row = (await room.roll())["Ana"]
    assert (row["status"], row["waiting_phone"]["scanned_here"]) == (None, True)

    # A equipe confirma: a presença entra, e o celular fica sabendo.
    await room.confirm("Ana")
    row = (await room.roll())["Ana"]
    assert (row["status"], row["method"], row["waiting_phone"]) == ("presente", "qr", None)
    assert row["phone"]["label"] == "Android"
    follow = {"ticket": waiting["receipt"]}
    now = await room.ok(None, "POST", "/checkin/status", json=follow)
    assert (now["status"], now["student_name"]) == ("presente", "Ana")

    # No sábado seguinte basta ler o QR e desbloquear o celular.
    room.session = await room.new_session()
    assert (await room.show_qr()).is_success
    resp = await room.arrive(phone)
    assert resp.json()["status"] == "presente"
    assert (await room.roll())["Ana"]["status"] == "presente"
    # Ler de novo não muda nada nem enche a auditoria.
    assert (await room.arrive(phone)).json()["status"] == "presente"
    audited = select(func.count()).where(AuditLog.action == "academic.qr_checkin")
    assert await room.db.scalar(audited) == 2


async def test_registering_inside_the_class(room: Room, student: Enroll) -> None:
    """Primeira aula: lê o QR, entra na conta, cadastra o celular e já fica à espera."""
    ana = await student("Ana")
    read = await room.scan()
    await room.register(ana, SoftPhone())
    body = {"ticket": read["ticket"]}
    waiting = await room.ok(ana, "POST", "/checkin/phone/waiting", json=body)
    assert waiting["status"] == "aguardando"
    await room.confirm("Ana")
    assert (await room.roll())["Ana"]["status"] == "presente"
    # Depois de confirmado, só a assinatura do celular marca presença.
    resp = await room.call(ana, "POST", "/checkin/phone/waiting", json=body)
    assert resp.status_code == 409


async def test_one_phone_cannot_answer_for_two_classmates(room: Room, student: Enroll) -> None:
    ana, bia = await student("Ana"), await student("Bia")
    other_class = await student("Caio", "analise")
    phone = SoftPhone()
    await room.register(ana, phone)
    with pytest.raises(AlreadyRegistered):
        await room.register(bia, phone)
    with pytest.raises(AlreadyRegistered):
        await room.register(ana, phone)
    # Irmãos em turmas diferentes podem usar o mesmo aparelho.
    await room.register(other_class, phone)


async def test_the_phone_proves_itself(room: Room, student: Enroll) -> None:
    """Outro site, celular bloqueado, assinatura de outra leitura ou alterada: nada passa."""
    ana = await student("Ana")
    phone = await room.with_phone(ana, "Ana")
    read, other_read = await room.scan(), await room.scan()

    def signed(**changes: object) -> dict:
        for name, value in changes.items():
            setattr(phone, name, value)
        try:
            return phone.sign(read["options"])
        finally:
            phone.origin, phone.flags = SoftPhone().origin, SoftPhone().flags

    tampered = signed()
    tampered["response"]["signature"] = tampered["response"]["signature"][:-8] + "AAAAAAAA"
    broken = signed()
    broken["response"]["authenticatorData"] = "%%"
    for credential in (
        signed(origin="https://site-falso.example"),
        signed(flags=NOT_UNLOCKED),
        phone.sign(other_read["options"]),
        tampered,
        broken,
        {"id": signed()["id"]},
    ):
        body = {"ticket": read["ticket"], "credential": credential}
        assert (await room.call(None, "POST", "/checkin", json=body)).status_code == 400
    for unknown in ({}, {"id": "outro"}, {"id": ["lista"]}):
        body = {"ticket": read["ticket"], "credential": unknown}
        assert (await room.call(None, "POST", "/checkin", json=body)).status_code == 404
    assert (await room.roll())["Ana"]["status"] is None
    body = {"ticket": read["ticket"], "credential": signed()}
    await room.ok(None, "POST", "/checkin", json=body)


async def test_registration_belongs_to_the_account_that_asked(
    room: Room, student: Enroll
) -> None:
    ana, bia = await student("Ana"), await student("Bia")
    asked = await room.ok(ana, "POST", "/checkin/phone/options")
    credential = SoftPhone().create(asked["options"])
    body = {"ticket": asked["ticket"], "credential": credential}
    assert (await room.call(bia, "POST", "/checkin/phone", json=body)).status_code == 400
    locked = SoftPhone(flags=NOT_UNLOCKED).create(asked["options"])
    for bad in (locked, {**credential, "rawId": "AA"}, {"id": 1}, {}):
        resp = await room.call(
            ana, "POST", "/checkin/phone", json={"ticket": asked["ticket"], "credential": bad}
        )
        assert resp.status_code == 400
    await room.ok(ana, "POST", "/checkin/phone", json=body)
    # O mesmo pedido de novo, por uma falha de rede, não muda nada.
    await room.ok(ana, "POST", "/checkin/phone", json=body)
    await room.confirm("Ana")
    resp = await room.call(ana, "POST", "/checkin/phone", json=body)
    assert resp.status_code == 409


async def test_each_ticket_serves_one_purpose(
    room: Room, student: Enroll, monkeypatch: pytest.MonkeyPatch
) -> None:
    ana = await student("Ana")
    phone = await room.with_phone(ana, "Ana")
    read = await room.scan()
    receipt = (await room.arrive(phone)).json()["receipt"]
    login = ana.headers["Authorization"].removeprefix("Bearer ")
    for ticket in (receipt, login, "x", read["ticket"][:-2]):
        body = {"ticket": ticket, "credential": phone.sign(read["options"])}
        assert (await room.call(None, "POST", "/checkin", json=body)).status_code == 400
    for ticket in (read["ticket"], login):
        resp = await room.call(None, "POST", "/checkin/status", json={"ticket": ticket})
        assert resp.status_code == 400
    # E um bilhete não abre a conta de ninguém.
    for ticket in (read["ticket"], receipt):
        resp = await room.client.get(
            f"{API}/auth/me", headers={"Authorization": f"Bearer {ticket}"}
        )
        assert resp.status_code == 401

    monkeypatch.setitem(passkeys._TICKET_LIFETIME, Ticket.LEITURA, timedelta(seconds=-1))
    resp = await room.arrive(phone)
    assert resp.status_code == 400
    assert resp.json()["detail"].startswith("O tempo acabou.")


async def test_only_the_class_checks_in(room: Room, student: Enroll) -> None:
    caio = await student("Caio", "analise")
    left = await room.school.student("Dora", TURMA, status=ApplicationStatus.DESISTENTE)
    outside = await room.new_session("analise")
    phone = SoftPhone()
    await room.register(caio, phone)
    assert (await room.arrive(phone)).status_code == 403
    read = await room.scan()
    other = SoftPhone()
    await room.register(left, other)
    body = {"ticket": read["ticket"]}
    assert (await room.call(left, "POST", "/checkin/phone/waiting", json=body)).status_code == 403
    await room.show_qr(outside)
    assert (await room.arrive(phone, outside)).json()["status"] == "aguardando"


async def test_changing_phones(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    old = await room.with_phone(ana, "Ana")
    lost, new = SoftPhone(), SoftPhone()
    await room.register(ana, lost)
    phones = await room.register(ana, new)
    assert phones["confirmed"] is not None and phones["waiting"] is not None
    # O pedido novo toma o lugar do que esperava, e o celular de antes vale até a confirmação.
    assert (await room.arrive(lost)).status_code == 404
    assert (await room.arrive(old)).json()["status"] == "presente"

    room.session = await room.new_session()
    await room.show_qr()
    assert (await room.arrive(new)).json()["status"] == "aguardando"
    await room.confirm("Ana")
    assert (await room.roll())["Ana"]["status"] == "presente"
    assert (await room.arrive(old)).status_code == 404
    count = select(func.count()).select_from(StudentPhone)
    assert await room.db.scalar(count) == 1


async def test_the_team_refuses_and_removes_phones(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    phone = SoftPhone()
    await room.register(ana, phone)
    receipt = (await room.arrive(phone)).json()["receipt"]
    waiting = (await room.roll())["Ana"]["waiting_phone"]["id"]
    await room.ok(room.teacher, "DELETE", f"/academic/phones/{waiting}")
    resp = await room.call(None, "POST", "/checkin/status", json={"ticket": receipt})
    assert resp.status_code == 404
    # Quem clicar em confirmar numa lista antiga é avisado.
    resp = await room.call(room.teacher, "POST", f"/academic/phones/{waiting}/confirm")
    assert resp.status_code == 409

    phone = await room.with_phone(ana, "Ana")
    confirmed = (await room.roll())["Ana"]["phone"]["id"]
    # Dois cliques em confirmar não atrapalham.
    await room.ok(room.teacher, "POST", f"/academic/phones/{confirmed}/confirm")
    assert (await room.arrive(phone)).json()["status"] == "presente"
    await room.ok(room.teacher, "DELETE", f"/academic/phones/{confirmed}")
    await room.ok(room.teacher, "DELETE", f"/academic/phones/{confirmed}")
    assert (await room.arrive(phone)).status_code == 404


async def test_who_can_do_what(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    await room.register(ana, SoftPhone())
    phone = (await room.roll())["Ana"]["waiting_phone"]["id"]
    supervisor = await room.school.staff("Sílvia", UserRole.SUPERVISOR)
    for person, code in ((ana, 403), (supervisor, 403), (None, 401)):
        for method, path in (
            ("POST", f"/academic/phones/{phone}/confirm"),
            ("DELETE", f"/academic/phones/{phone}"),
            ("POST", f"/academic/sessions/{room.session}/qr/open"),
            ("POST", f"/academic/sessions/{room.session}/close"),
        ):
            assert (await room.call(person, method, path, json={})).status_code == code
    for person, code in ((room.teacher, 403), (None, 401)):
        for method, path in (("GET", "/checkin/phone"), ("POST", "/checkin/phone/options")):
            assert (await room.call(person, method, path)).status_code == code


# --- Celular e lançamento à mão na mesma chamada -------------------------------------------


async def test_a_hand_mark_and_a_phone_mark_are_the_same_presence(
    room: Room, student: Enroll
) -> None:
    ana, bia, caio = await student("Ana"), await student("Bia"), await student("Caio")
    phones = {"Ana": await room.with_phone(ana, "Ana"), "Bia": await room.with_phone(bia, "Bia")}
    await room.mark("presente", ana)
    assert (await room.arrive(phones["Ana"])).json()["status"] == "presente"
    assert (await room.arrive(phones["Bia"])).json()["status"] == "presente"
    # "Marcar todos presentes" completa quem falta, sem trocar quem já marcou pelo celular.
    await room.mark("presente", ana, bia, caio)
    roll = await room.roll()
    methods = {name: roll[name]["method"] for name in ("Ana", "Bia", "Caio")}
    assert methods == {"Ana": "manual", "Bia": "qr", "Caio": "manual"}
    count = select(func.count()).where(AttendanceRecord.session_id == UUID(room.session))
    assert await room.db.scalar(count) == 3
    last = await room.db.scalar(
        select(AuditLog.metadata_json)
        .where(AuditLog.action == "academic.attendance_updated")
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    )
    assert last["count"] == 1

    # O aluno vê a presença lançada à mão do mesmo jeito.
    mine = await room.ok(ana, "GET", "/academic/attendance/me")
    item = next(s for s in mine["courses"][0]["sessions"] if s["session_id"] == room.session)
    assert (item["attendance_status"], item["method"]) == ("presente", "manual")


async def test_the_team_has_the_last_word(room: Room, student: Enroll) -> None:
    """Falta lançada, aluno que chega atrasado e lê o QR: a chamada mostra, a equipe decide."""
    ana = await student("Ana")
    phone = await room.with_phone(ana, "Ana")
    await room.mark("falta", ana)
    marked_at = (await room.roll())["Ana"]["marked_at"]
    for _ in range(3):
        resp = await room.arrive(phone)
        assert resp.status_code == 409
        assert resp.json()["detail"].startswith("A equipe já registrou sua situação")
    row = (await room.roll())["Ana"]
    assert row["status"] == "falta" and row["refused_checkin_at"] is not None
    assert row["marked_at"] == marked_at
    blocked = select(func.count()).where(AuditLog.action == "academic.qr_checkin_blocked")
    assert await room.db.scalar(blocked) == 1

    # Repetir a falta a mantém e tira o aviso. Marcar presente também resolve.
    await room.mark("falta", ana)
    assert (await room.roll())["Ana"]["refused_checkin_at"] is None
    await room.arrive(phone)
    await room.mark("presente", ana)
    row = (await room.roll())["Ana"]
    assert (row["status"], row["method"], row["refused_checkin_at"]) == ("presente", "manual", None)
    assert row["marked_at"] != marked_at


async def test_confirming_a_phone_does_not_undo_an_absence(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    phone = SoftPhone()
    await room.register(ana, phone)
    receipt = (await room.arrive(phone)).json()["receipt"]
    await room.mark("falta", ana)
    await room.confirm("Ana")
    row = (await room.roll())["Ana"]
    assert row["status"] == "falta" and row["refused_checkin_at"] is not None
    resp = await room.call(None, "POST", "/checkin/status", json={"ticket": receipt})
    assert resp.status_code == 409


async def test_a_phone_confirmed_after_the_roll_closed(room: Room, student: Enroll) -> None:
    ana = await student("Ana")
    phone = SoftPhone()
    await room.register(ana, phone)
    await room.arrive(phone)
    assert (await room.close(head_count=0)).is_success
    await room.confirm("Ana")
    row = (await room.roll())["Ana"]
    assert (row["status"], row["phone"] is not None) == ("falta", True)
    # Quem leu o QR a tempo não aparece como quem tentou depois da falta.
    assert row["refused_checkin_at"] is None


async def test_a_phone_that_goes_to_another_class_while_being_confirmed(
    room: Room, student: Enroll, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Confirmar trava a aula em que o celular espera. Se ele muda de aula nesse meio-tempo,
    a equipe olha a lista de novo."""
    ana = await student("Ana")
    phone = SoftPhone()
    await room.register(ana, phone)
    await room.arrive(phone)
    waiting = (await room.roll())["Ana"]["waiting_phone"]["id"]
    other = await room.new_session()
    await room.show_qr(other)
    lock = attendance.lock_session

    async def lock_after_the_phone_moves(db: AsyncSession, session_id: UUID) -> ClassSession:
        monkeypatch.setattr(academic, "lock_session", lock)
        await room.arrive(phone, other)
        return await lock(db, session_id)

    monkeypatch.setattr(academic, "lock_session", lock_after_the_phone_moves)
    path = f"/academic/phones/{waiting}/confirm"
    assert (await room.call(room.teacher, "POST", path)).status_code == 409
    await room.ok(room.teacher, "POST", path)
    assert (await room.roll())["Ana"]["status"] is None
    assert (await room.roll(other))["Ana"]["status"] == "presente"


async def test_everyone_who_changes_the_roll_waits_in_line(room: Room, student: Enroll) -> None:
    """Sem a trava, uma presença do celular no meio de um lançamento o derrubaria."""
    ana, bia = await student("Ana"), await student("Bia")
    phone = await room.with_phone(ana, "Ana")
    waiting = SoftPhone()
    await room.register(bia, waiting)
    await room.arrive(waiting)
    read = await room.scan()
    body = {"ticket": read["ticket"], "credential": phone.sign(read["options"])}

    async def locks(action: Awaitable[object]) -> list[str]:
        with capture_selects() as captured:
            await action
        return locked_selects(captured, "class_sessions")

    assert await locks(room.ok(None, "POST", "/checkin", json=body))
    assert await locks(room.mark("presente", ana))
    assert await locks(room.confirm("Bia"))
    assert await locks(room.close())


# --- Contagem da sala -----------------------------------------------------------------------


async def test_the_head_count_must_match_before_closing(room: Room, student: Enroll) -> None:
    ana, bia, _caio = await student("Ana"), await student("Bia"), await student("Caio")
    await room.mark("presente", ana, bia)
    resp = await room.close(head_count=1)
    assert resp.status_code == 409
    assert resp.json()["detail"] == (
        "A contagem não bate: 2 na chamada e 1 na sala. Confira pelo nome antes de encerrar."
    )
    assert (await room.roll())["Caio"]["status"] is None

    await room.mark("falta", bia)
    closed = (await room.close(head_count=1)).json()
    assert (closed["session"]["head_count"], closed["session"]["status"]) == (1, "encerrada")
    roll = await room.roll()
    assert roll["Caio"]["status"] == "falta"


async def test_closing_without_counting_or_despite_the_difference(
    room: Room, student: Enroll
) -> None:
    ana = await student("Ana")
    await room.mark("presente", ana)
    closed = (await room.close(head_count=5, despite_difference=True)).json()
    assert closed["session"]["head_count"] == 5
    # Encerrar de novo, em uma tela que ficou aberta, não apaga a contagem.
    assert (await room.close()).json()["session"]["head_count"] == 5
    room.session = await room.new_session()
    closed = (await room.close()).json()
    assert closed["session"]["head_count"] is None
    details = await room.db.scalar(
        select(AuditLog.metadata_json)
        .where(AuditLog.action == "academic.session_closed")
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    )
    assert (details["present"], details["head_count"]) == (0, None)
