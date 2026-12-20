"""Limite de tamanho do corpo das requisições, aplicado antes de qualquer rota.

Sem ele, o corpo é lido e gravado por inteiro antes de a autenticação rodar: o
FastAPI processa o formulário multipart antes das dependências da rota, então um
visitante sem login conseguia fazer o servidor receber arquivos de vários gigabytes.
Aqui a requisição é recusada com 413 pelo `Content-Length` declarado ou, se ele faltar
ou mentir, assim que os bytes recebidos passam do limite.
"""

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send


class _BodyTooLargeError(Exception):
    pass


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def _reject(self, send: Send) -> None:
        body = json.dumps(
            {"detail": "Requisição grande demais. O limite por envio é de alguns megabytes."},
            ensure_ascii=False,
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(body)).encode("ascii")),
                    (b"connection", b"close"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.max_bytes <= 0:
            await self.app(scope, receive, send)
            return

        for name, value in scope.get("headers", []):
            if name == b"content-length":
                declared = value.decode("latin-1").strip()
                if declared.isdigit() and int(declared) > self.max_bytes:
                    await self._reject(send)
                    return
                break

        received = 0
        too_large = False
        rejected = False
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    too_large = True
                    raise _BodyTooLargeError
            return message

        async def guarded_send(message: Message) -> None:
            nonlocal response_started, rejected
            if too_large:
                # A aplicação pode ter convertido a interrupção da leitura em outro
                # erro (por exemplo, 400). A resposta correta é sempre 413.
                if not response_started and not rejected:
                    rejected = True
                    await self._reject(send)
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except _BodyTooLargeError:
            if not response_started and not rejected:
                await self._reject(send)
