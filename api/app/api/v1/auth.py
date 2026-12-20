import logging
from datetime import timedelta
from functools import lru_cache
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AppSettings,
    CurrentUser,
    DbSession,
    extract_bearer_or_cookie_token,
    resolve_session_user,
)
from app.core.client_info import get_client_ip
from app.core.config import Settings
from app.core.rate_limit import (
    login_failure_limiter,
    password_reset_limiter,
    register_limiter,
)
from app.core.security import (
    OAUTH_STATE_TTL_SECONDS,
    create_access_token,
    create_oauth_exchange_ticket,
    create_oauth_state,
    decode_oauth_exchange_ticket,
    ensure_utc,
    generate_oauth_browser_binding,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    oauth_browser_binding_matches,
    used_oauth_tickets,
    verify_oauth_state,
    verify_password,
)
from app.models.base import utc_now
from app.models.user import AuthProvider, PasswordResetToken, User, UserRole
from app.schemas.auth import (
    AuthConfigResponse,
    AuthSessionResponse,
    DevLoginRequest,
    LoginRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    RegisterRequest,
    SessionStatusResponse,
    UserPublic,
)
from app.services.audit import record_audit
from app.services.incident import get_session_epoch
from app.services.seed import DEV_SEED_ACCOUNTS, seed_dev_users

logger = logging.getLogger("axioma.auth")

router = APIRouter(prefix="/auth", tags=["autenticação"])

_GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"

# Cookie que amarra o login pelo Google ao navegador que o iniciou (AUT-03). É gravado
# em `/google/start` e conferido na troca do ticket, que acontece no mesmo domínio do
# site (pelo proxy `/api/backend`). O callback pode estar no domínio da API, onde esse
# cookie não chega; por isso a conferência obrigatória é a da troca.
OAUTH_BINDING_COOKIE_NAME = "axioma_oauth_binding"

# Limite de tentativas de registro (AUT-02). Por par (e-mail, IP), sempre ligado. Por IP,
# só as respostas "e-mail já cadastrado" contam (é o sinal de quem testa uma lista de
# e-mails), e só quando `TRUSTED_PROXY_HOPS` está configurado: sem ele, todos os
# visitantes aparecem com o IP do proxy e o limite travaria o registro de todo mundo.
# Com o proxy configurado, há também um teto de tentativas por IP (qualquer resultado),
# que impede criar contas descartáveis em massa com e-mails inéditos. Os contadores
# ficam em `register_limiter`, separados dos bloqueios de login.
REGISTER_MAX_ATTEMPTS_PER_EMAIL_IP = 5
REGISTER_MAX_CONFLICTS_PER_IP = 10
REGISTER_MAX_ATTEMPTS_PER_IP = 30


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        path="/",
        max_age=settings.jwt_expire_minutes * 60,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )


async def _issue_session(
    response: Response,
    user: User,
    db: AsyncSession,
    settings: Settings,
) -> None:
    """Emite o JWT já com a versão de sessão do usuário e a época global vigentes."""
    token = create_access_token(
        user.id,
        user.role,
        settings,
        session_version=user.session_version,
        session_epoch=await get_session_epoch(db),
    )
    _set_session_cookie(response, token, settings)


# Hash Argon2 de uma senha descartável: quando o e-mail não existe, a verificação é
# feita contra ele para que a resposta leve o mesmo tempo de um e-mail cadastrado.
_DUMMY_PASSWORD_HASH = hash_password("axioma-senha-inexistente-para-tempo-constante")


def _too_many_attempts(retry_after_seconds: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Muitas tentativas. Aguarde alguns minutos e tente novamente.",
        headers={"Retry-After": str(max(1, retry_after_seconds))},
    )


def _clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=settings.cookie_name,
        path="/",
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )


def _hosted_domain_from_id_token(id_token: object) -> str:
    """Lê `hd` do ID token que o endpoint de token do Google devolve (AUT-03).

    A documentação do Google põe `hd` no ID token e manda conferi-lo ali; o `userinfo`
    não o promete (não consta em `claims_supported`). O ID token vem direto do Google,
    por TLS, em resposta à troca do `code` com o segredo do cliente, por isso a assinatura
    não precisa ser conferida de novo. Token ausente ou malformado devolve texto vazio.
    """
    if not isinstance(id_token, str) or not id_token:
        return ""
    try:
        claims = jwt.decode(id_token, options={"verify_signature": False})
    except jwt.PyJWTError:
        return ""
    return str(claims.get("hd") or "").strip().lower()


def _set_oauth_binding_cookie(response: Response, raw_value: str, settings: Settings) -> None:
    # `SameSite=Lax` fixo: o cookie precisa acompanhar a navegação de volta do Google e
    # da API (redirecionamentos GET de outro site), o que `Strict` impediria.
    response.set_cookie(
        key=OAUTH_BINDING_COOKIE_NAME,
        value=raw_value,
        httponly=True,
        path="/",
        max_age=OAUTH_STATE_TTL_SECONDS,
        secure=settings.effective_cookie_secure,
        samesite="lax",
    )


def _clear_oauth_binding_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=OAUTH_BINDING_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
    )


_ROLE_PRECEDENCE: dict[UserRole, int] = {
    UserRole.PUBLICO: 0,
    UserRole.ALUNO: 1,
    UserRole.MEMBRO: 2,
    UserRole.SUPERVISOR: 3,
    UserRole.ADM: 4,
}


def _is_institutional_email(email: str, settings: Settings) -> bool:
    domain = settings.institutional_email_domain.strip().lower()
    return bool(domain) and email.strip().lower().endswith(f"@{domain}")


def _resolve_oauth_role(email: str, settings: Settings) -> UserRole | None:
    normalized = email.lower()
    if normalized in settings.adm_email_set:
        return UserRole.ADM
    if normalized in settings.supervisor_email_set:
        return UserRole.SUPERVISOR
    if normalized in settings.membro_email_set:
        return UserRole.MEMBRO
    return None


_PUBLIC_API_URL_MAX_LENGTH = 2048
_LOCAL_HOSTNAMES = frozenset({"localhost", "127.0.0.1", "::1"})


class _PublicApiUrlSource(BaseSettings):
    """Lê `PUBLIC_API_URL` do ambiente e de `.env.local`, do mesmo jeito que `Settings`.

    Fica aqui, e não em `Settings`, porque a T-16 não pode tocar `core/config.py`; ao
    integrar, o campo pode migrar para lá sem mudar o nome da variável.
    """

    model_config = SettingsConfigDict(
        env_file=".env.local", env_file_encoding="utf-8", extra="ignore"
    )

    public_api_url: str | None = None


def _clean_public_api_url(candidate: str) -> str | None:
    if (
        len(candidate) > _PUBLIC_API_URL_MAX_LENGTH
        or not candidate.isascii()
        or not candidate.isprintable()
        or " " in candidate
        or "\\" in candidate
    ):
        return None
    try:
        parts = urlsplit(candidate)
        hostname = parts.hostname
        _ = parts.port  # levanta ValueError para porta inválida
    except ValueError:
        return None
    secure_enough = parts.scheme == "https" or (
        parts.scheme == "http" and hostname in _LOCAL_HOSTNAMES
    )
    if (
        not hostname
        or not secure_enough
        or "@" in parts.netloc
        or parts.query
        or parts.fragment
    ):
        return None
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}"


@lru_cache(maxsize=16)
def _normalize_public_api_url(raw: str | None) -> str | None:
    """Devolve a URL pública da API pronta para exibir, ou `None` se não servir.

    Esse valor aparece na tela de chaves, dentro de um trecho de configuração que a
    pessoa copia para o cliente MCP. Por isso só passa `https://` (ou `http://` para a
    máquina local), sem usuário e senha, sem consulta e sem fragmento. Um valor ruim é
    ignorado com aviso: esta rota alimenta a tela de login e não pode falhar por isso.
    """
    if raw is None or not raw.strip():
        return None
    cleaned = _clean_public_api_url(raw.strip())
    if cleaned is None:
        # Sem o valor no registro: se alguém pôs usuário e senha na URL, não vazam.
        logger.warning("PUBLIC_API_URL ignorada: use uma URL https:// (ou http:// local).")
    return cleaned


@router.get("/config", response_model=AuthConfigResponse, response_model_exclude_none=True)
async def get_auth_config(settings: AppSettings) -> AuthConfigResponse:
    return AuthConfigResponse(
        google_oauth_enabled=settings.google_oauth_enabled,
        dev_auth_bypass=settings.dev_bypass_enabled,
        institutional_domain=settings.institutional_email_domain,
        public_api_url=_normalize_public_api_url(_PublicApiUrlSource().public_api_url),
    )


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"E-mails institucionais (@{settings.institutional_email_domain}) "
                "são exclusivos da equipe. Use o botão 'Entrar com Google institucional'."
            ),
        )

    client_ip = get_client_ip(request, settings)
    window_seconds = settings.login_failure_window_minutes * 60
    ip_limit_enabled = settings.trusted_proxy_hops > 0
    conflict_key = f"register-conflict-ip:{client_ip}"
    if ip_limit_enabled:
        conflict_state = register_limiter.peek(
            conflict_key,
            limit=REGISTER_MAX_CONFLICTS_PER_IP,
            window_seconds=window_seconds,
        )
        if not conflict_state.allowed:
            raise _too_many_attempts(conflict_state.retry_after_seconds)
        ip_state = register_limiter.hit(
            f"register-ip:{client_ip}",
            limit=REGISTER_MAX_ATTEMPTS_PER_IP,
            window_seconds=window_seconds,
        )
        if not ip_state.allowed:
            raise _too_many_attempts(ip_state.retry_after_seconds)
    pair_state = register_limiter.hit(
        f"register:{payload.email}:{client_ip}",
        limit=REGISTER_MAX_ATTEMPTS_PER_EMAIL_IP,
        window_seconds=window_seconds,
    )
    if not pair_state.allowed:
        raise _too_many_attempts(pair_state.retry_after_seconds)

    # O 409 abaixo confirma que o e-mail tem conta (AUT-04). Ele fica até existir o envio
    # de e-mail de confirmação (T-21), quando o registro passará a responder sempre
    # "enviamos uma mensagem". Até lá, o limite acima só reduz a velocidade da varredura.
    def email_taken() -> HTTPException:
        if ip_limit_enabled:
            register_limiter.hit(
                conflict_key,
                limit=REGISTER_MAX_CONFLICTS_PER_IP,
                window_seconds=window_seconds,
            )
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este e-mail.",
        )

    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise email_taken()

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role=UserRole.PUBLICO,
        auth_provider=AuthProvider.LOCAL,
        is_active=True,
    )
    db.add(user)
    try:
        await db.flush()
        await record_audit(
            db,
            actor_id=user.id,
            action="auth.register",
            target=str(user.id),
            metadata={"role": user.role.value},
        )
        await db.commit()
    except IntegrityError:
        # Dois cadastros simultâneos do mesmo e-mail: o segundo esbarra no UNIQUE.
        await db.rollback()
        raise email_taken() from None
    await db.refresh(user)

    await _issue_session(response, user, db, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Contas institucionais (@{settings.institutional_email_domain}) "
                "entram apenas pelo botão 'Entrar com Google institucional', sem senha local."
            ),
        )

    # Limite de tentativas: por par (e-mail, IP) e, se configurado, por IP.
    client_ip = get_client_ip(request, settings)
    window_seconds = settings.login_failure_window_minutes * 60
    pair_key = f"login:{payload.email}:{client_ip}"
    ip_key = f"login-ip:{client_ip}"
    for limiter_key, limit in (
        (pair_key, settings.login_max_failures),
        (ip_key, settings.login_ip_max_failures),
    ):
        state = login_failure_limiter.peek(
            limiter_key, limit=limit, window_seconds=window_seconds
        )
        if not state.allowed:
            raise _too_many_attempts(state.retry_after_seconds)

    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    # A senha é sempre verificada (contra um hash descartável se a conta não existir
    # ou não tiver senha), e o estado da conta só é revelado a quem acertou a senha.
    password_hash = (
        user.password_hash if user is not None and user.password_hash else _DUMMY_PASSWORD_HASH
    )
    password_ok = verify_password(payload.password, password_hash)
    if user is None or user.password_hash is None or not password_ok:
        login_failure_limiter.hit(
            pair_key, limit=settings.login_max_failures, window_seconds=window_seconds
        )
        login_failure_limiter.hit(
            ip_key, limit=settings.login_ip_max_failures, window_seconds=window_seconds
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta desativada.",
        )

    login_failure_limiter.reset(pair_key)

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.login",
        target=str(user.id),
        metadata={"provider": AuthProvider.LOCAL.value},
    )
    await db.commit()

    await _issue_session(response, user, db, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    settings: AppSettings,
) -> MessageResponse:
    _clear_session_cookie(response, settings)
    return MessageResponse(message="Sessão encerrada com sucesso.")


@router.post("/logout-all", response_model=MessageResponse)
async def logout_all_devices(
    response: Response,
    current_user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
) -> MessageResponse:
    """Encerra todas as sessões do usuário, em qualquer aparelho (AUT-06).

    Incrementa `session_version`: todo JWT emitido antes deixa de valer na requisição
    seguinte. As chaves de API não são afetadas (têm revogação própria).
    """
    await db.execute(
        update(User)
        .where(User.id == current_user.id)
        .values(session_version=User.session_version + 1)
    )
    await record_audit(
        db,
        actor_id=current_user.id,
        action="auth.logout_all",
        target=str(current_user.id),
    )
    await db.commit()
    _clear_session_cookie(response, settings)
    return MessageResponse(message="Sessões encerradas em todos os aparelhos.")


@router.get("/me", response_model=AuthSessionResponse)
async def me(current_user: CurrentUser) -> AuthSessionResponse:
    return AuthSessionResponse(user=UserPublic.model_validate(current_user))


@router.get("/session", response_model=SessionStatusResponse)
async def session_status(
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> SessionStatusResponse:
    token = extract_bearer_or_cookie_token(request, settings)
    if not token:
        return SessionStatusResponse(authenticated=False, user=None)

    user, _status_code, _detail = await resolve_session_user(db, token, settings)
    if user is None:
        return SessionStatusResponse(authenticated=False, user=None)

    return SessionStatusResponse(
        authenticated=True,
        user=UserPublic.model_validate(user),
    )


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: DbSession,
    settings: AppSettings,
) -> PasswordResetRequestResponse:
    if _is_institutional_email(payload.email, settings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Contas institucionais (@{settings.institutional_email_domain}) "
                "são autenticadas pelo Google e não usam recuperação de senha local."
            ),
        )

    reset_state = password_reset_limiter.hit(
        f"reset:{payload.email}:{get_client_ip(request, settings)}",
        limit=settings.password_reset_max_requests,
        window_seconds=settings.login_failure_window_minutes * 60,
    )
    if not reset_state.allowed:
        raise _too_many_attempts(reset_state.retry_after_seconds)

    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    dev_token: str | None = None
    now = utc_now()

    if user is not None and user.is_active and user.auth_provider == AuthProvider.LOCAL:
        await db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        raw_token, token_digest = generate_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_digest,
                expires_at=now + timedelta(minutes=30),
            )
        )
        await record_audit(
            db,
            actor_id=user.id,
            action="auth.password_reset_request",
            target=str(user.id),
        )
        await db.commit()

        if settings.dev_bypass_enabled:
            dev_token = raw_token
            logger.info("Token de recuperação (dev) gerado para usuário %s.", user.id)

    return PasswordResetRequestResponse(
        message="Se o e-mail estiver cadastrado, enviaremos instruções para redefinir a senha.",
        dev_reset_token=dev_token,
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
async def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: DbSession,
) -> MessageResponse:
    token_digest = hash_reset_token(payload.token)
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_digest)
    )
    reset_entry = result.scalar_one_or_none()

    now = utc_now()
    if (
        reset_entry is None
        or reset_entry.used_at is not None
        or ensure_utc(reset_entry.expires_at) < now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de recuperação inválido ou expirado.",
        )

    user_result = await db.execute(select(User).where(User.id == reset_entry.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conta não disponível para redefinição de senha.",
        )

    user.password_hash = hash_password(payload.new_password)
    # Trocar a senha encerra as sessões já abertas (por exemplo, a de quem a roubou).
    user.session_version = user.session_version + 1
    reset_entry.used_at = now
    await record_audit(
        db,
        actor_id=user.id,
        action="auth.password_reset_confirm",
        target=str(user.id),
    )
    await db.commit()

    return MessageResponse(message="Senha atualizada com sucesso.")


@router.post("/dev-login", response_model=AuthSessionResponse)
async def dev_login(
    payload: DevLoginRequest,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> AuthSessionResponse:
    if not settings.dev_bypass_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found",
        )

    await seed_dev_users(db, settings)
    await db.flush()

    target_email = next(
        email for role, email, _ in DEV_SEED_ACCOUNTS if role == payload.role
    )
    result = await db.execute(select(User).where(User.email == target_email))
    user = result.scalar_one()

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.dev_login",
        target=str(user.id),
        metadata={"role": user.role.value},
    )
    await db.commit()

    await _issue_session(response, user, db, settings)
    return AuthSessionResponse(user=UserPublic.model_validate(user))


@router.get("/google/start")
async def google_oauth_start(request: Request, settings: AppSettings) -> RedirectResponse:
    if not settings.google_oauth_enabled or not settings.google_oauth_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth institucional não configurado neste ambiente.",
        )

    redirect_uri = settings.google_oauth_redirect_uri or str(
        request.url_for("google_oauth_callback")
    )
    binding_value, binding_hash = generate_oauth_browser_binding()
    state = create_oauth_state(settings, browser_binding_hash=binding_hash)
    params = urlencode(
        {
            "client_id": settings.google_oauth_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
            "hd": settings.institutional_email_domain,
        }
    )
    redirect = RedirectResponse(
        url=f"{_GOOGLE_AUTH_ENDPOINT}?{params}",
        headers={"Cache-Control": "no-store"},
    )
    _set_oauth_binding_cookie(redirect, binding_value, settings)
    return redirect


@router.get("/google/callback", name="google_oauth_callback")
async def google_oauth_callback(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    code: str | None = None,
    state: str | None = None,
) -> RedirectResponse:
    base_frontend = settings.frontend_url.rstrip("/")

    if not settings.google_oauth_enabled or not code or not state:
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_indisponivel")

    binding_hash = verify_oauth_state(state, settings)
    if binding_hash is None:
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_estado_invalido")
    # Quando o callback roda no mesmo domínio em que o login começou, o cookie chega
    # aqui e já é conferido. Quando roda no domínio da API, ele não chega, e a conferência
    # obrigatória fica para a troca do ticket.
    callback_binding = request.cookies.get(OAUTH_BINDING_COOKIE_NAME)
    if callback_binding is not None and not oauth_browser_binding_matches(
        callback_binding, binding_hash
    ):
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_estado_invalido")

    redirect_uri = settings.google_oauth_redirect_uri or str(
        request.url_for("google_oauth_callback")
    )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            token_resp = await client.post(
                _GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.google_oauth_client_id,
                    "client_secret": settings.google_oauth_client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            token_payload = token_resp.json()
            access_token = token_payload.get("access_token")
            if not access_token:
                return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_token_invalido")

            userinfo_resp = await client.get(
                _GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            userinfo_resp.raise_for_status()
            userinfo = userinfo_resp.json()
            id_token_hosted_domain = _hosted_domain_from_id_token(token_payload.get("id_token"))
    except httpx.HTTPError:
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=oauth_falha_comunicacao")

    email = str(userinfo.get("email", "")).strip().lower()
    email_verified = bool(userinfo.get("email_verified"))
    google_sub = str(userinfo.get("sub", "")).strip()
    full_name = str(userinfo.get("name") or email.split("@")[0]).strip()

    # `hd` só vem em contas do Google Workspace do domínio. Uma conta Google pessoal
    # criada com um endereço @domínio tem `email_verified`, mas não tem `hd` (AUT-03).
    expected_domain = settings.institutional_email_domain.strip().lower()
    hosted_domain = id_token_hosted_domain or str(userinfo.get("hd") or "").strip().lower()
    expected_suffix = f"@{expected_domain}"
    if (
        not email_verified
        or not google_sub
        or not expected_domain
        or not email.endswith(expected_suffix)
        or hosted_domain != expected_domain
    ):
        return RedirectResponse(url=f"{base_frontend}/entrar?erro=dominio_nao_autorizado")

    configured_role = _resolve_oauth_role(email, settings)

    result = await db.execute(
        select(User).where((User.google_sub == google_sub) | (User.email == email))
    )
    user = result.scalar_one_or_none()

    if user is not None:
        if not user.is_active:
            return RedirectResponse(url=f"{base_frontend}/entrar?erro=conta_inativa")
        if user.role in {UserRole.PUBLICO, UserRole.ALUNO}:
            if configured_role is None:
                return RedirectResponse(url=f"{base_frontend}/entrar?erro=nao_autorizado")
            user.role = configured_role
        elif (
            configured_role is not None
            and _ROLE_PRECEDENCE[configured_role] > _ROLE_PRECEDENCE[user.role]
        ):
            user.role = configured_role
        user.google_sub = google_sub
        user.auth_provider = AuthProvider.GOOGLE
        user.password_hash = None
        if full_name:
            user.full_name = full_name
    else:
        if configured_role is None:
            return RedirectResponse(url=f"{base_frontend}/entrar?erro=nao_autorizado")
        user = User(
            email=email,
            full_name=full_name,
            password_hash=None,
            role=configured_role,
            auth_provider=AuthProvider.GOOGLE,
            google_sub=google_sub,
            is_active=True,
        )
        db.add(user)
        await db.flush()

    await record_audit(
        db,
        actor_id=user.id,
        action="auth.google_login",
        target=str(user.id),
        metadata={"role": user.role.value},
    )
    await db.commit()

    ticket = create_oauth_exchange_ticket(user.id, settings, browser_binding_hash=binding_hash)
    exchange_query = urlencode({"ticket": ticket})
    return RedirectResponse(
        url=f"{base_frontend}/api/backend/api/v1/auth/google/exchange?{exchange_query}",
        status_code=status.HTTP_302_FOUND,
        headers={"Cache-Control": "no-store"},
    )


@router.get("/google/exchange")
async def google_oauth_exchange(
    request: Request,
    db: DbSession,
    settings: AppSettings,
    ticket: str | None = None,
) -> RedirectResponse:
    base_frontend = settings.frontend_url.rstrip("/")
    decoded = decode_oauth_exchange_ticket(ticket, settings) if ticket else None
    # O ticket só vale no navegador que iniciou o login (cookie de vínculo) e uma única
    # vez (`jti`). A ordem importa: um ticket apresentado por outro navegador é recusado
    # sem ser gasto.
    if (
        decoded is None
        or not oauth_browser_binding_matches(
            request.cookies.get(OAUTH_BINDING_COOKIE_NAME), decoded.browser_binding_hash
        )
        or not used_oauth_tickets.consume(decoded.jti, expires_at=decoded.expires_at)
    ):
        return RedirectResponse(
            url=f"{base_frontend}/entrar?erro=oauth_estado_invalido",
            status_code=status.HTTP_302_FOUND,
            headers={"Cache-Control": "no-store"},
        )

    result = await db.execute(select(User).where(User.id == decoded.user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        return RedirectResponse(
            url=f"{base_frontend}/entrar?erro=conta_inativa",
            status_code=status.HTTP_302_FOUND,
            headers={"Cache-Control": "no-store"},
        )

    redirect = RedirectResponse(
        url=f"{base_frontend}/painel",
        status_code=status.HTTP_302_FOUND,
        headers={"Cache-Control": "no-store"},
    )
    await _issue_session(redirect, user, db, settings)
    _clear_oauth_binding_cookie(redirect, settings)
    return redirect
