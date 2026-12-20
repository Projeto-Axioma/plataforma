import hashlib
import hmac
import re
import secrets
import string
import zlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import Settings
from app.models.user import UserRole

_password_hasher = PasswordHasher()


def ensure_utc(dt: datetime) -> datetime:
    """Normaliza datetimes naive (ex.: SQLite em testes) para UTC aware."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_access_token(
    user_id: UUID,
    role: UserRole,
    settings: Settings,
    *,
    session_version: int = 0,
    session_epoch: int = 0,
) -> str:
    """Emite o JWT de sessão.

    `sv` (versão de sessão do usuário) e `se` (época global) permitem invalidar sessões
    sem trocar o segredo: `get_current_user` recusa tokens cujos valores não batem com
    o banco. Tokens antigos, sem esses campos, equivalem a `sv = 0` e `se = 0`.
    """
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "type": "session",
        "sv": session_version,
        "se": session_epoch,
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer="axioma-api",
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "session" or not payload.get("sub"):
        return None
    return payload


def generate_reset_token() -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_reset_token(raw_token)


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_oauth_state(settings: Settings) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "nonce": secrets.token_urlsafe(16),
        "type": "oauth_state",
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_oauth_state(state: str, settings: Settings) -> bool:
    try:
        payload = jwt.decode(
            state,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer="axioma-api",
        )
    except jwt.PyJWTError:
        return False
    return payload.get("type") == "oauth_state"


def create_oauth_exchange_ticket(user_id: UUID, settings: Settings) -> str:
    """Emite ticket assinado de curta duração (60s) para gravar o cookie no domínio do site."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "oauth_exchange",
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=60)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_oauth_exchange_ticket(ticket: str, settings: Settings) -> UUID | None:
    try:
        payload = jwt.decode(
            ticket,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer="axioma-api",
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "oauth_exchange" or not payload.get("sub"):
        return None
    try:
        return UUID(str(payload["sub"]))
    except ValueError:
        return None


API_KEY_PREFIX = "axm_"

# Formato atual das chaves: `axm_` + 36 caracteres base62 aleatórios (~214 bits) + 6
# caracteres base62 com o CRC32 do corpo. Segue a recomendação do GitHub para tokens
# (prefixo identificável, só [A-Za-z0-9] no corpo e soma de verificação), o que permite
# a varredores de segredo achar chaves vazadas quase sem falso positivo. Chaves emitidas
# no formato antigo (`axm_` + token_urlsafe) continuam válidas: a autenticação compara
# apenas o hash.
_BASE62_ALPHABET = string.digits + string.ascii_uppercase + string.ascii_lowercase
_API_KEY_BODY_LENGTH = 36
_API_KEY_CHECKSUM_LENGTH = 6
API_KEY_PATTERN = re.compile(
    rf"{API_KEY_PREFIX}[0-9A-Za-z]{{{_API_KEY_BODY_LENGTH + _API_KEY_CHECKSUM_LENGTH}}}"
)
# Chaves antigas tinham 43 caracteres de `secrets.token_urlsafe(32)` (inclui `-` e `_`).
LEGACY_API_KEY_PATTERN = re.compile(rf"{API_KEY_PREFIX}[0-9A-Za-z_-]{{43}}")


def _base62_encode(number: int, width: int) -> str:
    digits: list[str] = []
    while number:
        number, remainder = divmod(number, 62)
        digits.append(_BASE62_ALPHABET[remainder])
    return "".join(reversed(digits)).rjust(width, _BASE62_ALPHABET[0])


def api_key_checksum(body: str) -> str:
    return _base62_encode(zlib.crc32(body.encode("ascii")), _API_KEY_CHECKSUM_LENGTH)


def is_well_formed_api_key(raw_key: str) -> bool:
    """Confere formato e soma de verificação de uma chave no formato atual (sem banco)."""
    if not API_KEY_PATTERN.fullmatch(raw_key):
        return False
    payload = raw_key[len(API_KEY_PREFIX) :]
    body, checksum = payload[:_API_KEY_BODY_LENGTH], payload[_API_KEY_BODY_LENGTH:]
    return hmac.compare_digest(api_key_checksum(body), checksum)


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def api_key_hash_matches(stored_hash: str, candidate_hash: str) -> bool:
    """Comparação em tempo constante entre o hash guardado e o hash apresentado."""
    return hmac.compare_digest(stored_hash.encode("ascii"), candidate_hash.encode("ascii"))


def generate_api_key() -> tuple[str, str, str]:
    body = "".join(secrets.choice(_BASE62_ALPHABET) for _ in range(_API_KEY_BODY_LENGTH))
    raw_key = f"{API_KEY_PREFIX}{body}{api_key_checksum(body)}"
    prefix = raw_key[:12]
    return raw_key, prefix, hash_api_key(raw_key)
