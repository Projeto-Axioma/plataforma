"""Presença pelo celular do aluno: ler o QR da sala, cadastrar o celular e marcar.

Ler o QR e marcar não pedem login: a passkey do celular diz quem é o aluno. A equipe confirma
cada celular na chamada (`academic.py`).
"""

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, false, or_, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AppSettings, DbSession, require_roles
from app.models.academic import (
    AttendanceRecord,
    AttendanceStatus,
    ClassSession,
    SessionStatus,
    StudentPhone,
)
from app.models.base import utc_now
from app.models.selection import Application, Course
from app.models.user import User, UserRole
from app.schemas.checkin import (
    CheckinResult,
    CheckinStatus,
    MyPhones,
    PhoneOptions,
    PhonePublic,
    ScanRequest,
    ScanResponse,
    SignedRequest,
    TicketRequest,
)
from app.services import passkeys
from app.services.attendance import check_in, is_current_code, lock_session, session_of_code
from app.services.audit import record_audit
from app.services.classes import assigned_courses, enrolled_in, is_enrolled
from app.services.passkeys import Ticket

router = APIRouter(prefix="/checkin", tags=["chamada"])

StudentUser = Annotated[User, Depends(require_roles(UserRole.ALUNO))]

_TEAM_DECIDED = (
    "A equipe já registrou sua situação nesta aula. Se houver engano, fale com a equipe."
)


def _require_open_roll(session: ClassSession | None) -> ClassSession:
    if session is None or session.status != SessionStatus.ABERTA:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A chamada desta aula já foi encerrada. Fale com a equipe.",
        )
    return session


def _read_ticket(kind: Ticket, ticket: str, settings: AppSettings) -> dict[str, Any]:
    claims = passkeys.read_ticket(kind, ticket, settings)
    if claims is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "O tempo acabou. Aponte a câmera para o QR Code da sala de novo.",
        )
    return claims


@router.post("/scan", response_model=ScanResponse)
async def scan_code(payload: ScanRequest, db: DbSession, settings: AppSettings) -> ScanResponse:
    """Troca o código do QR, que vale segundos, por um bilhete que dá tempo de marcar."""
    session_id = session_of_code(payload.code)
    session = await db.get(ClassSession, session_id) if session_id else None
    if session is not None:
        _require_open_roll(session)
    if session is None or not is_current_code(
        session, payload.code, secret=settings.jwt_secret_key, now=utc_now()
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Este código já mudou. Aponte a câmera para o QR Code da sala de novo.",
        )
    course = await db.get_one(Course, session.course_id)
    options, challenge = passkeys.checkin_options(settings)
    return ScanResponse(
        course_name=course.name,
        topic=session.topic,
        ticket=passkeys.sign_ticket(
            Ticket.LEITURA, settings, session=str(session.id), challenge=challenge
        ),
        options=options,
    )


async def _result(
    db: DbSession,
    phone: StudentPhone,
    session: ClassSession,
    checkin_status: CheckinStatus,
    settings: AppSettings,
) -> CheckinResult:
    student = await db.get_one(User, phone.student_user_id)
    course = await db.get_one(Course, session.course_id)
    return CheckinResult(
        status=checkin_status,
        student_name=student.full_name,
        course_name=course.name,
        receipt=passkeys.sign_ticket(
            Ticket.RECIBO, settings, phone=str(phone.id), session=str(session.id)
        ),
    )


async def _check_enrollment(db: DbSession, student_id: UUID, session: ClassSession) -> None:
    if not await is_enrolled(db, student_id, session.course_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Você não está matriculado nesta turma.")


async def _wait_for_team(
    db: DbSession, phone: StudentPhone, session: ClassSession, settings: AppSettings
) -> CheckinResult:
    """O aluno está na sala com um celular novo: a presença entra quando a equipe confirmar."""
    phone.waiting_session_id = session.id
    await db.commit()
    return await _result(db, phone, session, CheckinStatus.AGUARDANDO, settings)


@router.post("", response_model=CheckinResult)
async def check_in_by_phone(
    payload: SignedRequest, db: DbSession, settings: AppSettings
) -> CheckinResult:
    claims = _read_ticket(Ticket.LEITURA, payload.ticket, settings)
    session = _require_open_roll(await lock_session(db, UUID(claims["session"])))
    # Travado: se a equipe estiver confirmando este celular agora, espera o resultado.
    phone = await db.scalar(
        select(StudentPhone)
        .where(StudentPhone.credential_id == str(payload.credential.get("id")))
        .with_for_update()
    )
    if phone is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Este celular não está mais cadastrado. Cadastre-o de novo para marcar presença.",
        )
    try:
        passkeys.verify_checkin(payload.credential, claims["challenge"], phone, settings)
    except passkeys.InvalidPasskey:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Não deu para conferir o celular. Tente de novo."
        ) from None
    await _check_enrollment(db, phone.student_user_id, session)
    if phone.confirmed_at is None:
        return await _wait_for_team(db, phone, session, settings)
    marked = await check_in(db, session, phone.student_user_id, utc_now())
    await db.commit()
    if not marked:
        raise HTTPException(status.HTTP_409_CONFLICT, _TEAM_DECIDED)
    return await _result(db, phone, session, CheckinStatus.PRESENTE, settings)


@router.post("/status", response_model=CheckinResult)
async def follow_checkin(
    payload: TicketRequest, db: DbSession, settings: AppSettings
) -> CheckinResult:
    """Diz ao celular que espera se a equipe já o confirmou."""
    claims = _read_ticket(Ticket.RECIBO, payload.ticket, settings)
    phone = await db.get(StudentPhone, UUID(claims["phone"]))
    session = await db.get(ClassSession, UUID(claims["session"]))
    if phone is None or session is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "A equipe não confirmou este celular. Fale com ela."
        )
    if phone.confirmed_at is None:
        return await _result(db, phone, session, CheckinStatus.AGUARDANDO, settings)
    attendance = await db.scalar(
        select(AttendanceRecord.status).where(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_user_id == phone.student_user_id,
        )
    )
    if attendance != AttendanceStatus.PRESENTE:
        raise HTTPException(status.HTTP_409_CONFLICT, _TEAM_DECIDED)
    return await _result(db, phone, session, CheckinStatus.PRESENTE, settings)


# --- Cadastro do celular ---------------------------------------------------------------


async def _load_phones(db: DbSession, student: User) -> MyPhones:
    phones = MyPhones(confirmed=None, waiting=None)
    for phone in await db.scalars(
        select(StudentPhone).where(StudentPhone.student_user_id == student.id)
    ):
        public = PhonePublic(label=phone.label, registered_at=phone.created_at)
        if phone.confirmed_at is None:
            phones.waiting = public
        else:
            phones.confirmed = public
    return phones


@router.get("/phone", response_model=MyPhones)
async def get_my_phones(db: DbSession, student: StudentUser) -> MyPhones:
    return await _load_phones(db, student)


async def _known_credentials(db: DbSession, student: User) -> list[str]:
    """Chaves do aluno e dos colegas de turma dele."""
    applications = await db.scalars(
        select(Application).where(Application.user_id == student.id)
    )
    courses = [course for application in applications for course in assigned_courses(application)]
    classmates = select(Application.user_id).where(or_(false(), *map(enrolled_in, courses)))
    return list(
        await db.scalars(
            select(StudentPhone.credential_id).where(
                or_(
                    StudentPhone.student_user_id == student.id,
                    StudentPhone.student_user_id.in_(classmates),
                )
            )
        )
    )


@router.post("/phone/options", response_model=PhoneOptions)
async def start_phone_registration(
    db: DbSession, student: StudentUser, settings: AppSettings
) -> PhoneOptions:
    known = await _known_credentials(db, student)
    options, challenge = passkeys.registration_options(student, known, settings)
    return PhoneOptions(
        ticket=passkeys.sign_ticket(
            Ticket.CADASTRO, settings, student=str(student.id), challenge=challenge
        ),
        options=options,
    )


@router.post("/phone", response_model=MyPhones, status_code=status.HTTP_201_CREATED)
async def register_phone(
    payload: SignedRequest,
    request: Request,
    db: DbSession,
    student: StudentUser,
    settings: AppSettings,
) -> MyPhones:
    """Cadastra o celular, que só marca presença depois que a equipe o confirmar."""
    claims = _read_ticket(Ticket.CADASTRO, payload.ticket, settings)
    if claims["student"] != str(student.id):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Você trocou de conta. Comece o cadastro de novo."
        )
    try:
        phone = passkeys.read_new_phone(payload.credential, claims["challenge"], settings)
    except passkeys.InvalidPasskey:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Não deu para cadastrar o celular. Tente de novo."
        ) from None
    phone.student_user_id = student.id
    phone.label = passkeys.phone_label(request.headers.get("user-agent", ""))

    # Um cadastro de cada vez por aluno: o novo toma o lugar do que ainda esperava.
    await db.execute(
        select(User.id).where(User.id == student.id).with_for_update(key_share=True)
    )
    await db.execute(
        delete(StudentPhone).where(
            StudentPhone.student_user_id == student.id, StudentPhone.confirmed_at.is_(None)
        )
    )
    db.add(phone)
    await record_audit(
        db,
        actor_id=student.id,
        action="academic.phone_registered",
        target=str(student.id),
        metadata={"label": phone.label},
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Este celular já está cadastrado.") from None
    return await _load_phones(db, student)


@router.post("/phone/waiting", response_model=CheckinResult)
async def wait_with_new_phone(
    payload: TicketRequest, db: DbSession, student: StudentUser, settings: AppSettings
) -> CheckinResult:
    """Quem leu o QR e acabou de cadastrar o celular fica à espera da equipe nesta aula."""
    claims = _read_ticket(Ticket.LEITURA, payload.ticket, settings)
    session = _require_open_roll(await lock_session(db, UUID(claims["session"])))
    phone = await db.scalar(
        select(StudentPhone)
        .where(StudentPhone.student_user_id == student.id, StudentPhone.confirmed_at.is_(None))
        .with_for_update()
    )
    if phone is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Seu celular já está confirmado. Marque a presença com ele."
        )
    await _check_enrollment(db, student.id, session)
    return await _wait_for_team(db, phone, session, settings)
