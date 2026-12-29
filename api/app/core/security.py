import hashlib
import hmac
import re
import secrets
import string
import time
import zlib
from collections import OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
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
    lifetime: timedelta | None = None,
) -> str:
    """Emite o JWT de sessão, que dura `lifetime` ou, sem ele, `jwt_expire_minutes`.

    `sv` (versão de sessão do usuário) e `se` (época global) permitem invalidar sessões
    sem trocar o segredo: `get_current_user` recusa tokens cujos valores não batem com
    o banco. Tokens antigos, sem esses campos, equivalem a `sv = 0` e `se = 0`.
    """
    now = datetime.now(UTC)
    lifetime = lifetime or timedelta(minutes=settings.jwt_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "type": "session",
        "sv": session_version,
        "se": session_epoch,
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + lifetime).timestamp()),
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


OAUTH_STATE_TTL_SECONDS = 10 * 60
OAUTH_EXCHANGE_TICKET_TTL_SECONDS = 60


def generate_oauth_browser_binding() -> tuple[str, str]:
    """Valor aleatório do cookie que amarra o fluxo do Google ao navegador, e o hash dele.

    O valor bruto vai só para o cookie `HttpOnly`; o `state` e o ticket de troca levam
    apenas o hash, para que quem vê a URL (logs, histórico) não consiga reconstruir o
    cookie.
    """
    raw_value = secrets.token_urlsafe(32)
    return raw_value, hash_oauth_browser_binding(raw_value)


def hash_oauth_browser_binding(raw_value: str) -> str:
    return hashlib.sha256(raw_value.encode("utf-8")).hexdigest()


def oauth_browser_binding_matches(raw_cookie: str | None, expected_hash: str) -> bool:
    """Confere, em tempo constante, se o cookie do navegador corresponde ao hash esperado."""
    if not raw_cookie or not expected_hash:
        return False
    candidate = hash_oauth_browser_binding(raw_cookie)
    return hmac.compare_digest(candidate.encode("ascii"), expected_hash.encode("ascii"))


def create_oauth_state(settings: Settings, *, browser_binding_hash: str) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "nonce": secrets.token_urlsafe(16),
        "type": "oauth_state",
        "bh": browser_binding_hash,
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=OAUTH_STATE_TTL_SECONDS)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_oauth_state(state: str, settings: Settings) -> str | None:
    """Valida o `state` e devolve o hash do vínculo com o navegador (ou `None`).

    Um `state` sem vínculo (emitido antes desta versão) é recusado: quem estiver no meio
    do login durante a implantação só precisa clicar no botão de novo.
    """
    try:
        payload = jwt.decode(
            state,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer="axioma-api",
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "oauth_state":
        return None
    binding_hash = payload.get("bh")
    if not isinstance(binding_hash, str) or not binding_hash:
        return None
    return binding_hash


@dataclass(frozen=True, slots=True)
class OAuthExchangeTicket:
    user_id: UUID
    jti: str
    browser_binding_hash: str
    expires_at: int


def create_oauth_exchange_ticket(
    user_id: UUID,
    settings: Settings,
    *,
    browser_binding_hash: str,
) -> str:
    """Emite ticket assinado de curta duração (60s) para gravar o cookie no domínio do site.

    O ticket carrega um `jti` (aceito uma única vez) e o hash do vínculo com o navegador
    que iniciou o login: só esse navegador consegue trocá-lo por uma sessão.
    """
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "oauth_exchange",
        "jti": secrets.token_urlsafe(16),
        "bh": browser_binding_hash,
        "iss": "axioma-api",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=OAUTH_EXCHANGE_TICKET_TTL_SECONDS)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_oauth_exchange_ticket(ticket: str, settings: Settings) -> OAuthExchangeTicket | None:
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
    jti = payload.get("jti")
    binding_hash = payload.get("bh")
    expires_at = payload.get("exp")
    if (
        not isinstance(jti, str)
        or not jti
        or not isinstance(binding_hash, str)
        or not binding_hash
        or not isinstance(expires_at, int)
    ):
        return None
    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError:
        return None
    return OAuthExchangeTicket(
        user_id=user_id,
        jti=jti,
        browser_binding_hash=binding_hash,
        expires_at=expires_at,
    )


class UsedTicketRegistry:
    """Guarda os `jti` já usados até expirarem, para aceitar cada ticket uma só vez.

    Vive na memória do processo, como o limitador de taxa (`app/core/rate_limit.py`):
    basta enquanto a API roda em um único processo (hoje, uma instância no Render, sem
    `--workers`). Com mais processos, troque por uma tabela mantendo a interface. Um
    reinício esquece os `jti`, mas os tickets vivem só 60 segundos.
    """

    def __init__(self, *, max_entries: int = 50_000) -> None:
        self._used: OrderedDict[str, float] = OrderedDict()
        self._max_entries = max_entries
        self._lock = Lock()

    def consume(self, jti: str, *, expires_at: float, now: float | None = None) -> bool:
        """Marca o `jti` como usado. Devolve `False` se ele já tinha sido usado.

        Com o registro cheio de tickets ainda válidos, o ticket novo é recusado: tirar
        da memória um `jti` que não expirou deixaria esse ticket valer de novo.
        """
        current = time.time() if now is None else now
        with self._lock:
            expired = [key for key, exp in self._used.items() if exp <= current]
            for key in expired:
                del self._used[key]
            if jti in self._used:
                return False
            if len(self._used) >= self._max_entries:
                return False
            self._used[jti] = expires_at
            return True

    def reset(self) -> None:
        with self._lock:
            self._used.clear()


used_oauth_tickets = UsedTicketRegistry()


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
