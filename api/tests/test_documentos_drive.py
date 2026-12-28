"""Documentos de matrícula: esperam no banco e seguem para uma pasta de drive compartilhado."""

import asyncio
import json
import sqlite3
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.audit import AuditLog
from app.models.edition import Edition
from app.models.selection import (
    Application,
    ApplicationStatus,
    EnrollmentDocType,
    EnrollmentDocument,
)
from app.models.user import UserRole
from app.services import enrollment_files as svc
from tests.application_payload import register_and_apply, waiting_files
from tests.fake_google import SA_EMAIL, install_fake_google
from tests.test_migracao_0011 import _alembic, _columns

FOLDER = "0AOvSNBDcOCSSUk9PVA"  # o código da raiz de um drive compartilhado tem 19 caracteres
FOLDER_URL = f"https://drive.google.com/drive/folders/{FOLDER}?usp=sharing"
ROUTE = "/api/v1/admin/enrollments/drive"
PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"


class FakeDrive:
    """Um drive compartilhado de mentira: pasta, ids reservados e arquivos."""

    def __init__(self) -> None:
        self.folder: dict[str, object] = {
            "mimeType": "application/vnd.google-apps.folder",
            "driveId": FOLDER,
            "trashed": False,
            "capabilities": {"canAddChildren": True},
        }
        self.permissions: list[dict[str, str]] = [{"type": "user"}]
        # id -> nome, tipo, pasta, conteúdo e se está na lixeira
        self.files: dict[str, dict[str, object]] = {}
        self.calls: list[tuple[str, str]] = []
        self.failures: dict[str, httpx.Response] = {}
        self.before_upload: object = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls.append((request.method, path))
        for part, response in self.failures.items():
            if part in path:
                return response
        assert request.headers["authorization"].startswith("Bearer token-")
        if path.endswith("/generateIds"):
            return httpx.Response(200, json={"ids": [f"arquivo-{uuid4().hex}"]})
        assert request.url.params["supportsAllDrives"] == "true"
        if path.startswith("/upload/"):
            return self._upload(request, path)
        if path.endswith("/permissions"):
            return httpx.Response(200, json={"permissions": self.permissions})
        if path.endswith(f"/{FOLDER}"):
            return httpx.Response(200, json=self.folder)
        file = self.files.get(path.rsplit("/", 1)[1])
        if file is None:
            return httpx.Response(404, json={"error": {"errors": [{"reason": "notFound"}]}})
        if request.url.params.get("alt") == "media":
            return httpx.Response(200, content=file["data"])
        return httpx.Response(200, json={"trashed": file["trashed"]})

    def _upload(self, request: httpx.Request, path: str) -> httpx.Response:
        boundary = request.headers["content-type"].split("boundary=")[1].encode()
        _, meta_part, data_part, end = request.content.split(b"--" + boundary)
        assert end == b"--\r\n"
        metadata = json.loads(meta_part.split(b"\r\n\r\n", 1)[1])
        head, data = data_part.split(b"\r\n\r\n", 1)
        assert f"Content-Type: {metadata['mimeType']}".encode() in head
        if request.method == "POST":
            file_id = metadata["id"]
            assert metadata["parents"] == [FOLDER] and file_id not in self.files
        else:
            file_id = path.rsplit("/", 1)[1]
            assert "parents" not in metadata and not self.files[file_id]["trashed"]
        self.files[file_id] = {
            "name": metadata["name"],
            "data": data.removesuffix(b"\r\n"),
            "trashed": False,
        }
        return httpx.Response(200, json={"id": file_id})

    @property
    def content(self) -> dict[object, object]:
        return {file["name"]: file["data"] for file in self.files.values() if not file["trashed"]}


@pytest.fixture
def drive(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> FakeDrive:
    fake = FakeDrive()
    install_fake_google(monkeypatch, test_settings, fake)
    return fake


# --- Apoio ----------------------------------------------------------------------------


async def _as(client: AsyncClient, role: UserRole) -> None:
    resp = await client.post("/api/v1/auth/dev-login", json={"role": role.value})
    assert resp.status_code == 200, resp.text


async def _convoked(client: AsyncClient, db: AsyncSession, email: str) -> None:
    """Candidato convocado, com o resultado publicado. Termina logado como ele."""
    created = await register_and_apply(client, email)
    await db.execute(
        update(Application)
        .where(Application.id == UUID(str(created["id"])))
        .values(status=ApplicationStatus.CONVOCADO)
    )
    await db.execute(update(Edition).values(results_published=True))
    await db.commit()


async def _login(client: AsyncClient, email: str) -> None:
    resp = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": "senha-candidato-123"}
    )
    assert resp.status_code == 200, resp.text


async def _send(client: AsyncClient, content: bytes, doc_type: str = "identidade") -> dict:
    resp = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": doc_type},
        files={"file": ("doc.pdf", content, "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _link(client: AsyncClient) -> dict:
    await _as(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"folder_id": FOLDER_URL})
    assert resp.status_code == 200, resp.text
    return resp.json()


async def _download(client: AsyncClient, doc: dict) -> httpx.Response:
    return await client.get(f"/api/v1/enrollments/documents/{doc['id']}/download")


def _google_error(status: int, reason: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"errors": [{"reason": reason}]}})


# --- Sem pasta vinculada --------------------------------------------------------------


async def test_without_a_folder_files_wait_in_the_database(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _convoked(client, db_session, "ana@exemplo.org")
    doc = await _send(client, PDF)
    assert drive.calls == []
    assert await waiting_files(db_session) == {UUID(doc["id"]): PDF}

    mine = await _download(client, doc)
    assert mine.content == PDF
    assert mine.headers["content-type"] == "application/pdf"
    assert mine.headers["x-content-type-options"] == "nosniff"
    assert mine.headers["cache-control"] == "private, no-store"
    assert mine.headers["content-disposition"] == "attachment; filename*=utf-8''doc.pdf"

    await _as(client, UserRole.ADM)
    status = (await client.get(ROUTE)).json()
    assert (status["url"], status["waiting_count"]) == (None, 1)
    assert status["service_account_email"] == SA_EMAIL
    assert (await client.post(f"{ROUTE}/push")).status_code == 400


async def test_waiting_files_cannot_fill_the_database(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _convoked(client, db_session, "ana@exemplo.org")
    monkeypatch.setattr(svc, "_MAX_WAITING_BYTES", len(PDF) + 10)
    doc = await _send(client, PDF)
    refused = await client.post(
        "/api/v1/enrollments/me/documents",
        data={"doc_type": "termo_aceite"},
        files={"file": ("termo.pdf", PDF, "application/pdf")},
    )
    assert refused.status_code == 503
    assert "coordenação" in refused.json()["detail"]
    # A recusa não deixa registro sem arquivo, e trocar o que já estava lá continua valendo.
    mine = (await client.get("/api/v1/enrollments/me")).json()
    assert [document["id"] for document in mine["documents"]] == [doc["id"]]
    await _send(client, PDF + b"corrigido")
    assert await waiting_files(db_session) == {UUID(doc["id"]): PDF + b"corrigido"}


# --- Vínculo --------------------------------------------------------------------------


async def test_only_the_coordination_sees_or_changes_the_folder(
    client: AsyncClient, drive: FakeDrive
) -> None:
    async def statuses() -> set[int]:
        return {
            (await client.get(ROUTE)).status_code,
            (await client.patch(ROUTE, json={"folder_id": FOLDER_URL})).status_code,
            (await client.post(f"{ROUTE}/push")).status_code,
        }

    assert await statuses() == {401}
    for role in (UserRole.PUBLICO, UserRole.ALUNO, UserRole.MEMBRO, UserRole.SUPERVISOR):
        await _as(client, role)
        assert await statuses() == {403}, role
    assert drive.calls == []


async def test_linking_sends_what_was_waiting(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _convoked(client, db_session, "ana@exemplo.org")
    doc = await _send(client, PDF)
    linked = await _link(client)
    assert linked["url"] == f"https://drive.google.com/drive/folders/{FOLDER}"
    assert linked["sharing_checked"] is True
    assert drive.content == {"Candidato ana@exemplo.org - Documento de identidade.pdf": PDF}
    # A cópia do banco sai, e o download passa a vir do Drive.
    assert await waiting_files(db_session) == {}
    assert (await client.get(ROUTE)).json()["waiting_count"] == 0
    assert (await _download(client, doc)).content == PDF

    unlinked = await client.patch(ROUTE, json={"folder_id": None})
    assert unlinked.json()["url"] is None
    # Sem vínculo, o que já foi continua legível, e o que chega espera no banco.
    assert (await _download(client, doc)).content == PDF
    await _login(client, "ana@exemplo.org")
    await _send(client, PDF + b"novo", "termo_aceite")
    assert len(await waiting_files(db_session)) == 1


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"driveId": None}, "drive compartilhado"),
        ({"mimeType": "application/pdf"}, "não é de uma pasta"),
        ({"trashed": True}, "não é de uma pasta"),
        ({"capabilities": {"canAddChildren": False}}, SA_EMAIL),
    ],
    ids=["meu-drive", "arquivo", "lixeira", "so-leitura"],
)
async def test_folder_that_does_not_fit_is_refused(
    client: AsyncClient, drive: FakeDrive, change: dict[str, object], message: str
) -> None:
    drive.folder.update(change)
    await _as(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"folder_id": FOLDER_URL})
    assert resp.status_code in (400, 403)
    assert message in resp.json()["detail"]
    assert (await client.get(ROUTE)).json()["url"] is None


@pytest.mark.parametrize("kind", ["anyone", "domain"])
async def test_open_folder_is_refused(client: AsyncClient, drive: FakeDrive, kind: str) -> None:
    drive.permissions.append({"type": kind})
    await _as(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"folder_id": FOLDER_URL})
    assert resp.status_code == 400
    assert "Restrito" in resp.json()["detail"]
    assert (await client.get(ROUTE)).json()["url"] is None


async def test_folder_opened_after_linking_stops_receiving(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _link(client)
    drive.permissions.append({"type": "domain"})
    await _convoked(client, db_session, "ana@exemplo.org")
    await _send(client, PDF)
    assert drive.files == {}
    assert len(await waiting_files(db_session)) == 1


@pytest.mark.parametrize("bad", ["pasta", "a" * 20 + "?x=1", "https://exemplo.org/pasta"])
async def test_malformed_folder_is_refused(
    client: AsyncClient, drive: FakeDrive, bad: str
) -> None:
    await _as(client, UserRole.ADM)
    assert (await client.patch(ROUTE, json={"folder_id": bad})).status_code == 422
    assert drive.calls == []


@pytest.mark.parametrize(
    ("response", "status", "message"),
    [
        (_google_error(404, "notFound"), 403, SA_EMAIL),
        (_google_error(403, "accessNotConfigured"), 502, "Google Drive API"),
        (_google_error(403, "userRateLimitExceeded"), 502, "alguns minutos"),
        (httpx.Response(500), 502, "alguns minutos"),
        (httpx.Response(401), 502, "401"),
    ],
    ids=["sem-acesso", "api-desligada", "limite", "erro", "token"],
)
async def test_google_errors_are_explained(
    client: AsyncClient, drive: FakeDrive, response: httpx.Response, status: int, message: str
) -> None:
    drive.failures[f"/{FOLDER}"] = response
    await _as(client, UserRole.ADM)
    resp = await client.patch(ROUTE, json={"folder_id": FOLDER_URL})
    assert resp.status_code == status
    assert message in resp.json()["detail"]


# --- Envio ----------------------------------------------------------------------------


async def test_new_version_replaces_the_same_drive_file(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _link(client)
    await _convoked(client, db_session, "ana@exemplo.org")
    doc = await _send(client, PDF)
    first_id = next(iter(drive.files))
    assert await waiting_files(db_session) == {}

    await _send(client, PDF + b"corrigido")
    assert list(drive.files) == [first_id]
    assert drive.files[first_id]["data"] == PDF + b"corrigido"
    assert (await _download(client, doc)).content == PDF + b"corrigido"

    # Alguém da coordenação mandou o arquivo para a lixeira: a versão nova vai em outro.
    drive.files[first_id]["trashed"] = True
    await _send(client, PDF + b"de novo")
    assert len(drive.files) == 2
    assert list(drive.content.values()) == [PDF + b"de novo"]


async def test_google_failure_keeps_the_file_and_the_next_push_recovers(
    client: AsyncClient,
    db_session: AsyncSession,
    db_session_factory: async_sessionmaker[AsyncSession],
    drive: FakeDrive,
) -> None:
    await _link(client)
    await _convoked(client, db_session, "ana@exemplo.org")
    drive.failures["/upload/"] = httpx.Response(503)
    doc = await _send(client, PDF)
    assert len(await waiting_files(db_session)) == 1
    assert (await _download(client, doc)).content == PDF
    async with db_session_factory() as session:
        reserved = await session.scalar(select(EnrollmentDocument.drive_file_id))
    assert reserved

    await _as(client, UserRole.ADM)
    failed = await client.post(f"{ROUTE}/push")
    assert failed.status_code == 502
    drive.failures.clear()
    pushed = (await client.post(f"{ROUTE}/push")).json()
    assert pushed["waiting_count"] == 0
    assert list(drive.content.values()) == [PDF]
    calls = len(drive.calls)
    assert (await client.post(f"{ROUTE}/push")).json()["waiting_count"] == 0
    assert not any(path.startswith("/upload/") for _, path in drive.calls[calls:])


async def test_lost_answer_does_not_duplicate_the_file(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    """O Drive criou o arquivo, mas a confirmação se perdeu no caminho."""
    await _link(client)
    await _convoked(client, db_session, "ana@exemplo.org")
    real_upload = drive._upload

    def upload_then_drop(request: httpx.Request, path: str) -> httpx.Response:
        real_upload(request, path)
        raise httpx.ReadTimeout("sem resposta", request=request)

    drive._upload = upload_then_drop  # type: ignore[method-assign]
    await _send(client, PDF)
    assert len(drive.files) == 1
    assert len(await waiting_files(db_session)) == 1

    drive._upload = real_upload  # type: ignore[method-assign]
    await _as(client, UserRole.ADM)
    assert (await client.post(f"{ROUTE}/push")).json()["waiting_count"] == 0
    assert len(drive.files) == 1


async def test_version_sent_during_an_upload_is_not_lost(
    client: AsyncClient,
    db_session: AsyncSession,
    db_session_factory: async_sessionmaker[AsyncSession],
    drive: FakeDrive,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _convoked(client, db_session, "ana@exemplo.org")
    doc = await _send(client, PDF)
    await db_session.execute(update(Edition).values(documents_drive_folder_id=FOLDER))
    await db_session.commit()
    real_call = svc.google_drive.call_google
    swapped = False

    async def call_then_swap(operation, *, service):  # type: ignore[no-untyped-def]
        nonlocal swapped
        result = await real_call(operation, service=service)
        if drive.files and not swapped:
            # A versão corrigida chega depois de a primeira subir e antes da confirmação.
            swapped = True
            async with db_session_factory() as session:
                document = await session.get_one(EnrollmentDocument, UUID(doc["id"]))
                await svc.store_document_file(session, document, PDF + b"corrigido")
                await session.commit()
        return result

    monkeypatch.setattr(svc.google_drive, "call_google", call_then_swap)
    async with db_session_factory() as session:
        edition = (await session.execute(select(Edition))).scalars().one()
        assert await svc.send_waiting_files(session, edition, test_settings) == 2
    assert list(drive.content.values()) == [PDF + b"corrigido"]
    assert await waiting_files(db_session) == {}


async def test_simultaneous_pushes_send_each_file_once(
    client: AsyncClient,
    db_session: AsyncSession,
    db_session_factory: async_sessionmaker[AsyncSession],
    drive: FakeDrive,
    test_settings: Settings,
) -> None:
    await _convoked(client, db_session, "ana@exemplo.org")
    for doc_type in EnrollmentDocType:
        await _send(client, PDF + doc_type.encode(), doc_type)
    await db_session.execute(update(Edition).values(documents_drive_folder_id=FOLDER))
    await db_session.commit()
    edition_id = await db_session.scalar(select(Edition.id))
    await asyncio.gather(
        *(
            svc.send_waiting_files_in_background(
                db_session_factory, edition_id, test_settings, actor_id=None
            )
            for _ in range(4)
        )
    )
    uploads = [path for _, path in drive.calls if path.startswith("/upload/")]
    assert len(uploads) == len(drive.files) == 3


async def test_file_deleted_from_drive_is_reported(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _link(client)
    await _convoked(client, db_session, "ana@exemplo.org")
    doc = await _send(client, PDF)
    drive.files.clear()
    gone = await _download(client, doc)
    assert gone.status_code == 404
    assert "enviá-lo de novo" in gone.json()["detail"]
    drive.failures["/files/"] = httpx.Response(503)
    assert (await _download(client, doc)).status_code == 502


async def test_audit_has_no_personal_data(
    client: AsyncClient, db_session: AsyncSession, drive: FakeDrive
) -> None:
    await _link(client)
    await _convoked(client, db_session, "ana@exemplo.org")
    await _send(client, PDF)
    await _as(client, UserRole.ADM)
    await client.post(f"{ROUTE}/push")
    rows = (
        (
            await db_session.execute(
                select(AuditLog).where(
                    AuditLog.action.in_(
                        (
                            "enrollment.drive_linked",
                            "enrollment.documents_auto_sent",
                            "enrollment.documents_sent",
                        )
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    assert len({row.action for row in rows}) == 3
    dumped = json.dumps([row.metadata_json for row in rows])
    assert "ana" not in dumped and "Candidato" not in dumped


def test_drive_file_name_is_clean() -> None:
    name = svc.drive_file_name(
        " Ana/Lima\x07  da\\Silva ", EnrollmentDocType.TERMO_ACEITE, "image/jpeg"
    )
    assert name == "Ana Lima da Silva - Termo de aceite.jpg"


# --- Migração -------------------------------------------------------------------------


def test_migration_0015_adds_the_waiting_table(tmp_path: Path) -> None:
    db_file = tmp_path / "migracao.db"
    _alembic(db_file, "upgrade", "0015_documentos_no_drive")
    with sqlite3.connect(db_file) as conn:
        assert "documents_drive_folder_id" in _columns(conn, "editions")
        assert {"document_id", "data"} <= _columns(conn, "enrollment_document_files")
    _alembic(db_file, "downgrade", "0014_planilha_inscricoes")
    with sqlite3.connect(db_file) as conn:
        assert "documents_drive_folder_id" not in _columns(conn, "editions")
        assert _columns(conn, "enrollment_document_files") == set()
    _alembic(db_file, "upgrade", "head")
