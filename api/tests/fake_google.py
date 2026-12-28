"""Troca o Google por um de mentira nos testes que falam com o Drive e o Sheets."""

import base64
import json
from collections.abc import Callable

import httpx
import pytest

from app.core.config import Settings
from app.services import google_drive

SA_EMAIL = "conta-do-site@axioma-test.iam.gserviceaccount.com"


def install_fake_google(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    handler: Callable[[httpx.Request], httpx.Response],
) -> list[str]:
    """Devolve a lista de tokens emitidos, que cresce a cada renovação."""
    issued: list[str] = []

    async def fake_token(_settings: Settings, _scopes: object) -> tuple[str, str]:
        issued.append(f"token-{len(issued) + 1}")
        return issued[-1], SA_EMAIL

    settings.google_service_account_json_b64 = base64.b64encode(
        json.dumps({"client_email": SA_EMAIL, "private_key": "FAKE"}).encode()
    ).decode()
    monkeypatch.setattr(google_drive, "get_sheets_access_token", fake_token)
    monkeypatch.setattr(
        google_drive,
        "http_client",
        lambda _timeout: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return issued
