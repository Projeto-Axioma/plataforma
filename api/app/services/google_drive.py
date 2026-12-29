"""Acesso ao Google pela conta de serviço da plataforma: token, erros e arquivos do Drive.

Só chega ao que foi compartilhado com a conta. Contas de serviço não têm espaço próprio:
elas editam arquivos de um Meu Drive, mas só criam arquivos em drive compartilhado.
"""

import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings
from app.services.extension_hours_sheets import (
    _TOKEN_TTL_SECONDS,
    _CachedToken,
    _credential_key,
    _GoogleTokenRejected,
)
from app.services.sheets_sync import get_sheets_access_token

GoogleTokenRejected = _GoogleTokenRejected

_SCOPES = (
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
)
_FILES_URL = "https://www.googleapis.com/drive/v3/files"
_UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
_SHARED_DRIVES = {"supportsAllDrives": "true"}
_FOLDER_TYPE = "application/vnd.google-apps.folder"

# Estado só deste processo (a API roda com um único worker).
_token_cache: dict[str, _CachedToken] = {}


def reset_google_drive_state() -> None:
    """Esquece o token (usado nos testes)."""
    _token_cache.clear()


def http_client(timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout)


async def access_token(settings: Settings) -> tuple[str, str]:
    """Token da conta de serviço e o e-mail dela, reaproveitados até perto de vencer."""
    key = _credential_key(settings)
    cached = _token_cache.get(key)
    if cached is not None and cached.expires_at > time.monotonic():
        return cached.token, cached.service_account_email
    token, sa_email = await get_sheets_access_token(settings, _SCOPES)
    _token_cache.clear()
    _token_cache[key] = _CachedToken(token, sa_email, time.monotonic() + _TOKEN_TTL_SECONDS)
    return token, sa_email


async def call_google[T](operation: Callable[[], Awaitable[T]], *, service: str) -> T:
    """Roda a operação. Token recusado: descarta e tenta uma vez com um novo."""
    try:
        try:
            return await operation()
        except GoogleTokenRejected:
            _token_cache.clear()
        return await operation()
    except GoogleTokenRejected as exc:
        _token_cache.clear()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"O {service} recusou o acesso da conta do site (401).",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Falha de rede ao falar com o {service}. Tente de novo em alguns minutos.",
        ) from exc


async def is_restricted(
    http: httpx.AsyncClient, file_id: str, headers: dict[str, str]
) -> bool | None:
    """O arquivo ou a pasta só está aberto a pessoas e grupos escolhidos?

    `None` quando não deu para conferir (por exemplo, API do Drive desligada no projeto do
    Google): quem chama segue e pede que a coordenação confira à mão.
    """
    try:
        resp = await http.get(
            f"{_FILES_URL}/{file_id}/permissions",
            params={
                "fields": "nextPageToken,permissions(type)",
                "pageSize": "100",
                **_SHARED_DRIVES,
            },
            headers=headers,
        )
    except httpx.HTTPError:
        return None
    if resp.status_code == 401:
        raise GoogleTokenRejected
    if resp.status_code != 200:
        return None
    body = resp.json()
    kinds = {permission.get("type") for permission in body.get("permissions", [])}
    if kinds & {"anyone", "domain"}:
        return False
    return None if body.get("nextPageToken") else True


class DriveFolder:
    """Pasta de um drive compartilhado onde a conta de serviço guarda arquivos."""

    def __init__(
        self, http: httpx.AsyncClient, folder_id: str, *, token: str, sa_email: str
    ) -> None:
        self._http = http
        self._id = folder_id
        self._sa_email = sa_email
        self._headers = {"Authorization": f"Bearer {token}"}

    async def check(self) -> bool:
        """Recusa a pasta que não serve. Devolve se deu para conferir quem tem acesso."""
        resp = await self._http.get(
            f"{_FILES_URL}/{self._id}",
            params={
                "fields": "mimeType,driveId,trashed,capabilities(canAddChildren)",
                **_SHARED_DRIVES,
            },
            headers=self._headers,
        )
        self._raise_for_status(resp)
        folder = resp.json()
        if folder.get("mimeType") != _FOLDER_TYPE or folder.get("trashed"):
            raise _bad_request("Este endereço não é de uma pasta do Drive em uso.")
        if not folder.get("driveId"):
            raise _bad_request(
                "Esta pasta fica em um Meu Drive, e o Google só deixa a conta do site guardar "
                "arquivos em um drive compartilhado. Use uma pasta de um drive compartilhado."
            )
        if not folder.get("capabilities", {}).get("canAddChildren"):
            raise self._no_access()
        restricted = await is_restricted(self._http, self._id, self._headers)
        if restricted is False:
            raise _bad_request(
                "Esta pasta está aberta a todo o domínio ou a qualquer pessoa com o link, e os "
                "documentos são de menores. Deixe o acesso geral como Restrito e tente de novo."
            )
        return restricted is True

    async def reserve_id(self) -> str:
        """Id para um arquivo que ainda vai ser criado.

        Com ele gravado antes do envio, uma nova tentativa acha o arquivo e não o duplica.
        """
        resp = await self._http.get(
            f"{_FILES_URL}/generateIds",
            params={"count": "1", "space": "drive", "type": "files"},
            headers=self._headers,
        )
        self._raise_for_status(resp)
        return str(resp.json()["ids"][0])

    async def has(self, file_id: str) -> bool:
        """O arquivo existe e não está na lixeira?"""
        resp = await self._http.get(
            f"{_FILES_URL}/{file_id}",
            params={"fields": "trashed", **_SHARED_DRIVES},
            headers=self._headers,
        )
        if resp.status_code == 404:
            return False
        self._raise_for_status(resp)
        return not resp.json().get("trashed", False)

    async def create(self, file_id: str, name: str, mime_type: str, data: bytes) -> None:
        metadata = {"id": file_id, "name": name, "mimeType": mime_type, "parents": [self._id]}
        await self._upload("POST", _UPLOAD_URL, metadata, mime_type, data)

    async def replace(self, file_id: str, name: str, mime_type: str, data: bytes) -> None:
        """Troca o conteúdo mantendo o arquivo, para o endereço no Drive não mudar."""
        metadata = {"name": name, "mimeType": mime_type}
        await self._upload("PATCH", f"{_UPLOAD_URL}/{file_id}", metadata, mime_type, data)

    async def _upload(
        self, method: str, url: str, metadata: dict[str, Any], mime_type: str, data: bytes
    ) -> None:
        boundary = uuid4().hex
        body = b"".join(
            (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode(),
                json.dumps(metadata).encode(),
                f"\r\n--{boundary}\r\nContent-Type: {mime_type}\r\n\r\n".encode(),
                data,
                f"\r\n--{boundary}--\r\n".encode(),
            )
        )
        resp = await self._http.request(
            method,
            url,
            params={"uploadType": "multipart", "fields": "id", **_SHARED_DRIVES},
            headers={
                **self._headers,
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            content=body,
        )
        self._raise_for_status(resp)

    def _no_access(self) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "A conta do site não consegue gravar nesta pasta. No drive compartilhado, "
                f"adicione {self._sa_email} como Colaborador e tente de novo."
            ),
        )

    def _raise_for_status(self, resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        if resp.status_code == 401:
            raise GoogleTokenRejected
        reason = _error_reason(resp)
        if reason == "accessNotConfigured":
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    "A Google Drive API está desligada no projeto do Google Cloud da "
                    "plataforma. Ative-a e tente de novo."
                ),
            )
        if resp.status_code in (403, 404) and "ateLimitExceeded" not in reason:
            raise self._no_access()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                f"O Google Drive respondeu com erro ({resp.status_code}). "
                "Tente de novo em alguns minutos."
            ),
        )


@asynccontextmanager
async def open_folder(folder_id: str, settings: Settings) -> AsyncIterator[DriveFolder]:
    token, sa_email = await access_token(settings)
    async with http_client(60.0) as http:
        yield DriveFolder(http, folder_id, token=token, sa_email=sa_email)


async def download_file(file_id: str, settings: Settings) -> bytes | None:
    """Conteúdo de um arquivo do Drive, ou `None` se ele não existe mais."""

    async def operation() -> bytes | None:
        token, _ = await access_token(settings)
        async with http_client(30.0) as http:
            resp = await http.get(
                f"{_FILES_URL}/{file_id}",
                params={"alt": "media", **_SHARED_DRIVES},
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.status_code == 401:
            raise GoogleTokenRejected
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Não foi possível buscar o arquivo no Drive agora. Tente de novo.",
            )
        return resp.content

    return await call_google(operation, service="Google Drive")


def _error_reason(resp: httpx.Response) -> str:
    try:
        return str(resp.json()["error"]["errors"][0]["reason"])
    except (ValueError, KeyError, IndexError, TypeError):
        return ""


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
