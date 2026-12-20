import logging
import math
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import health
from app.api.v1.router import api_router
from app.core.body_limit import BodySizeLimitMiddleware
from app.core.config import Settings, get_settings
from app.core.emergency import apply_security_headers, enforce_maintenance_mode
from app.db.session import AsyncSessionLocal
from app.services.audit import reset_audit_channel, restore_audit_channel
from app.services.seed import ensure_initial_data

logger = logging.getLogger("axioma.app")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    try:
        async with AsyncSessionLocal() as session:
            await ensure_initial_data(session, settings)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Seed inicial adiado na inicialização: %s", exc)
    yield


def _json_safe(value: Any) -> Any:
    """Troca NaN e ±Infinity por texto: o JSON da resposta não aceita esses números."""
    if isinstance(value, float) and not math.isfinite(value):
        if math.isnan(value):
            return "NaN"
        return "Infinity" if value > 0 else "-Infinity"
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(item) for item in value]
    return value


async def _request_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Igual ao 422 padrão do FastAPI, mas sem estourar 500 com NaN ou Infinity.

    O corpo JSON aceita `NaN` e `Infinity`; o erro de validação devolve o valor recebido
    em `input`, e o 422 padrão falharia ao serializá-lo (vira 500).
    """
    return JSONResponse(
        status_code=422,
        content={"detail": _json_safe(jsonable_encoder(exc.errors()))},
    )


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()

    # Swagger, ReDoc e o esquema OpenAPI só ficam expostos em development (ou com
    # ENABLE_API_DOCS=true): em produção eles seriam servidos na origem do site pelo
    # proxy /api/backend e entregariam o mapa completo da API a qualquer visitante.
    docs_enabled = settings.api_docs_enabled
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    if settings_override is not None:
        application.dependency_overrides[get_settings] = lambda: settings_override

    application.add_exception_handler(RequestValidationError, _request_validation_error)

    # Ordem dos middlewares: o último registrado é o mais externo. O modo de emergência
    # fica por dentro do CORS, para que a resposta 503 também leve os cabeçalhos CORS.
    @application.middleware("http")
    async def _emergency_mode(request: Request, call_next):
        blocked = await enforce_maintenance_mode(request, settings)
        if blocked is not None:
            return blocked
        return await call_next(request)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def _bind_audit_channel(request: Request, call_next):
        token = reset_audit_channel("web")
        try:
            return await call_next(request)
        finally:
            restore_audit_channel(token)

    @application.middleware("http")
    async def _security_headers(request: Request, call_next):
        response = await call_next(request)
        apply_security_headers(request, response, settings)
        return response

    # O mais externo de todos: recusa corpos grandes demais antes de qualquer leitura,
    # inclusive em rotas que exigem login (o corpo é processado antes da autenticação).
    application.add_middleware(
        BodySizeLimitMiddleware,
        max_bytes=settings.effective_max_request_body_bytes,
    )

    application.include_router(health.router)
    application.include_router(api_router)

    @application.get("/")
    async def root(
        active_settings: Annotated[Settings, Depends(get_settings)],
    ) -> dict[str, str]:
        # Sem o ambiente (INF-03): a rota é pública e não precisa dizer onde roda.
        info = {"service": active_settings.app_name}
        if active_settings.api_docs_enabled:
            info["docs"] = "/docs"
        return info

    return application


app = create_app()
