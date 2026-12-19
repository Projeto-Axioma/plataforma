import os
from typing import Any

import httpx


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
        return cls(base_url=base_url, api_key=api_key)

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> Any:
        clean_params = (
            {k: v for k, v in params.items() if v is not None} if params else None
        )
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=20.0,
            transport=self._transport,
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
