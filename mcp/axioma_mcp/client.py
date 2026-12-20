import os
import re
import sys
from typing import Any
from urllib.parse import urlsplit

import httpx

from axioma_mcp import __version__

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "api", "host.docker.internal"})
_SAFE_PATH_SEGMENT = re.compile(r"[A-Za-z0-9_-]{1,64}")


def safe_path_segment(value: str, field_name: str) -> str:
    """Valida um identificador antes de colocá-lo no caminho de uma URL.

    Os identificadores chegam do modelo de linguagem, que pode ter sido induzido por
    texto malicioso lido em uma ferramenta. Sem esta checagem, um valor como
    `../../tasks` ou `x?y=1` mudaria a rota chamada com a chave do usuário.
    """
    cleaned = str(value).strip()
    if not _SAFE_PATH_SEGMENT.fullmatch(cleaned):
        raise ValueError(
            f"`{field_name}` inválido: use o identificador devolvido pela API "
            "(letras, números, hífen e sublinhado)."
        )
    return cleaned


def _warn_if_key_travels_in_clear(base_url: str) -> None:
    parts = urlsplit(base_url)
    if parts.scheme == "http" and (parts.hostname or "") not in _LOCAL_HOSTS:
        # stderr: no transporte stdio, o stdout é reservado às mensagens do protocolo.
        print(
            "AVISO axioma-mcp: AXIOMA_API_URL usa http:// fora da máquina local; "
            "a chave de API trafega sem criptografia. Use https://.",
            file=sys.stderr,
        )


class AxiomaApiClient:
    """Cliente HTTP assíncrono que conecta o servidor MCP exclusivamente à API REST."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        cleaned_url = base_url.strip().rstrip("/")
        if not cleaned_url:
            raise RuntimeError("AXIOMA_API_URL não pode estar vazio.")
        cleaned_key = api_key.strip()
        if not cleaned_key:
            raise RuntimeError(
                "Configure a variável AXIOMA_API_KEY com a sua chave pessoal (axm_...)."
            )
        self.base_url = cleaned_url
        self.api_key = cleaned_key
        self._transport = transport

    @classmethod
    def from_env(cls) -> "AxiomaApiClient":
        base_url = os.environ.get("AXIOMA_API_URL", "http://localhost:5001")
        api_key = os.environ.get("AXIOMA_API_KEY", "")
        _warn_if_key_travels_in_clear(base_url)
        return cls(base_url=base_url, api_key=api_key)

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        clean_params = {k: v for k, v in params.items() if v is not None} if params else None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            # Identifica o tráfego do agente no registro de uso da chave.
            "User-Agent": f"axioma-mcp/{__version__}",
        }
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=20.0,
            transport=self._transport,
            # Nunca seguir redirecionamentos: a chave não pode ser reenviada a outro host.
            follow_redirects=False,
        ) as http:
            response = await http.request(
                method=method.upper(),
                url=path,
                params=clean_params,
                json=json_body,
                headers=headers,
            )

        if response.status_code >= 400:
            detail: str
            try:
                payload = response.json()
                detail = str(payload.get("detail") or payload)
            except ValueError:
                detail = response.text or response.reason_phrase
            raise RuntimeError(f"Erro da API Axioma ({response.status_code}): {detail}")

        if response.status_code == 204 or not response.content:
            return {"status": "ok"}
        return response.json()

    async def get(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        return await self.request("GET", path, params=params)

    async def post(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        return await self.request("POST", path, json_body=json_body)

    async def patch(
        self,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        return await self.request("PATCH", path, json_body=json_body)
