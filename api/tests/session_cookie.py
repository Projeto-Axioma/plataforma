"""Quanto dura o login que a API mandou no cookie."""

import jwt
from httpx import AsyncClient

from app.core.config import Settings


def login_minutes(client: AsyncClient, settings: Settings) -> int | None:
    """Duração do login guardado em `client`, em minutos, ou nulo se não há nenhum."""
    cookie = next((c for c in client.cookies.jar if c.name == settings.cookie_name), None)
    if cookie is None:
        return None
    claims = jwt.decode(cookie.value, options={"verify_signature": False})
    minutes = round((claims["exp"] - claims["iat"]) / 60)
    # O navegador guarda o cookie pelo mesmo tempo que o token vale.
    assert round((cookie.expires - claims["iat"]) / 60) == minutes
    return minutes
