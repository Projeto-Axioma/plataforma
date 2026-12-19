import hashlib
import secrets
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


def create_access_token(user_id: UUID, role: UserRole, settings: Settings) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "type": "session",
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


def hash_api_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    raw_key = f"{API_KEY_PREFIX}{secrets.token_urlsafe(32)}"
    prefix = raw_key[:12]
    return raw_key, prefix, hash_api_key(raw_key)
