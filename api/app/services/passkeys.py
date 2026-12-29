"""Passkey (chave de acesso) que identifica o celular do aluno na chamada.

O celular cria um par de chaves para este site e só assina com a parte secreta depois que o
dono o desbloqueia. A API guarda a chave pública e confere a assinatura.

Cada desafio vai e volta dentro de um bilhete assinado, então nada fica guardado entre uma
requisição e outra. O bilhete vale para um uso só: ler o QR, cadastrar um celular ou
acompanhar a confirmação da equipe.
"""

import enum
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import jwt
from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    PublicKeyCredentialHint,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.core.config import Settings
from app.models.academic import StudentPhone
from app.models.user import User

_ISSUER = "axioma-chamada"
# Limite da especificação, e o que cabe na coluna.
MAX_CREDENTIAL_ID_BYTES = 1023


class Ticket(enum.StrEnum):
    LEITURA = "leitura"
    CADASTRO = "cadastro"
    RECIBO = "recibo"


_TICKET_LIFETIME = {
    # Quem lê o QR pela primeira vez ainda entra na conta e cadastra o celular.
    Ticket.LEITURA: timedelta(minutes=10),
    Ticket.CADASTRO: timedelta(minutes=10),
    Ticket.RECIBO: timedelta(minutes=30),
}


class InvalidPasskey(Exception):
    """A resposta do celular não confere com o que o site pediu."""


def sign_ticket(kind: Ticket, settings: Settings, **claims: str) -> str:
    payload = {
        **claims,
        "iss": _ISSUER,
        "aud": kind.value,
        "exp": datetime.now(UTC) + _TICKET_LIFETIME[kind],
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def read_ticket(kind: Ticket, ticket: str, settings: Settings) -> dict[str, Any] | None:
    try:
        return jwt.decode(
            ticket,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=_ISSUER,
            audience=kind.value,
        )
    except jwt.PyJWTError:
        return None


def _site(settings: Settings) -> tuple[str, str]:
    """O domínio a que as chaves ficam presas e a origem que as usa."""
    url = urlsplit(settings.frontend_url)
    return url.hostname or "", f"{url.scheme}://{url.netloc}"


def registration_options(
    student: User, known_credentials: list[str], settings: Settings
) -> tuple[dict[str, Any], str]:
    """O pedido para o celular criar a chave do aluno, e o desafio dele.

    O aparelho recusa o pedido se já guarda uma das `known_credentials`. É o que impede um
    mesmo celular de responder por dois colegas de turma.
    """
    domain, _ = _site(settings)
    options = generate_registration_options(
        rp_id=domain,
        rp_name="Projeto Axioma",
        user_id=student.id.bytes,
        user_name=student.full_name,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(known))
            for known in known_credentials
        ],
        hints=[PublicKeyCredentialHint.CLIENT_DEVICE],
    )
    return json.loads(options_to_json(options)), bytes_to_base64url(options.challenge)


def read_new_phone(
    credential: dict[str, Any], challenge: str, settings: Settings
) -> StudentPhone:
    """Confere a chave que o celular criou e devolve o cadastro, ainda sem o aluno."""
    domain, origin = _site(settings)
    try:
        verified = verify_registration_response(
            credential=credential,
            expected_challenge=base64url_to_bytes(challenge),
            expected_rp_id=domain,
            expected_origin=origin,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError) as exc:
        raise InvalidPasskey from exc
    if len(verified.credential_id) > MAX_CREDENTIAL_ID_BYTES:
        raise InvalidPasskey
    return StudentPhone(
        credential_id=bytes_to_base64url(verified.credential_id),
        public_key=verified.credential_public_key,
        sign_count=verified.sign_count,
    )


def checkin_options(settings: Settings) -> tuple[dict[str, Any], str]:
    """O pedido para o celular assinar a presença, e o desafio dele.

    Não diz qual chave usar: o próprio celular sabe de qual aluno ele é.
    """
    domain, _ = _site(settings)
    options = generate_authentication_options(
        rp_id=domain, user_verification=UserVerificationRequirement.REQUIRED
    )
    return json.loads(options_to_json(options)), bytes_to_base64url(options.challenge)


def verify_checkin(
    credential: dict[str, Any], challenge: str, phone: StudentPhone, settings: Settings
) -> None:
    domain, origin = _site(settings)
    try:
        verified = verify_authentication_response(
            credential=credential,
            expected_challenge=base64url_to_bytes(challenge),
            expected_rp_id=domain,
            expected_origin=origin,
            credential_public_key=phone.public_key,
            credential_current_sign_count=phone.sign_count,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError) as exc:
        raise InvalidPasskey from exc
    phone.sign_count = verified.new_sign_count


def phone_label(user_agent: str) -> str:
    """Tipo do aparelho, para o aluno e a equipe reconhecerem o cadastro."""
    for name in ("iPhone", "iPad", "Android"):
        if name in user_agent:
            return name
    return "Computador"
