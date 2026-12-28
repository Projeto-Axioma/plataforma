"""Arquivos de matrícula: entram pelo banco de dados e seguem para o Drive.

O arquivo é gravado no banco na mesma transação que registra o documento e vai depois para
a pasta vinculada à edição, em um drive compartilhado. A cópia do banco só sai quando o
Google confirma. Sem pasta vinculada, ou com o Google fora do ar, ele espera no banco.
"""

import asyncio
import logging
import time
from dataclasses import dataclass
from uuid import UUID

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.edition import Edition
from app.models.selection import (
    Application,
    EnrollmentDocType,
    EnrollmentDocument,
    EnrollmentDocumentFile,
)
from app.models.user import User
from app.services import google_drive
from app.services.audit import record_audit
from app.services.storage import EXTENSION_BY_MIME

logger = logging.getLogger(__name__)

_DOC_NAMES = {
    EnrollmentDocType.IDENTIDADE: "Documento de identidade",
    EnrollmentDocType.COMPROVANTE_ESCOLAR: "Comprovante escolar",
    EnrollmentDocType.TERMO_ACEITE: "Termo de aceite",
}

# O banco gratuito tem 0,5 GB. Se ele enche, o site inteiro para de gravar: bem antes disso,
# só os documentos param de entrar.
_MAX_WAITING_BYTES = 300 * 1024 * 1024

# Um arquivo por vez neste processo (a API roda com um único worker): a versão antiga de um
# documento não termina de subir depois da nova, e a memória não junta vários arquivos.
_send_lock = asyncio.Lock()


def reset_enrollment_files_state() -> None:
    """Troca a trava, que fica presa ao laço de eventos (usado nos testes)."""
    global _send_lock
    _send_lock = asyncio.Lock()


async def store_document_file(
    db: AsyncSession, document: EnrollmentDocument, data: bytes
) -> None:
    """Guarda o arquivo no banco, sem commit, no lugar do que ainda não tinha subido."""
    await db.execute(
        delete(EnrollmentDocumentFile).where(EnrollmentDocumentFile.document_id == document.id)
    )
    waiting_bytes = await db.scalar(select(func.sum(func.length(EnrollmentDocumentFile.data))))
    if (waiting_bytes or 0) + len(data) > _MAX_WAITING_BYTES:
        logger.error("Documentos de matrícula demais esperando no banco: %s bytes", waiting_bytes)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "O site está sem espaço para receber documentos agora. Avise a coordenação "
                "do projeto e tente de novo mais tarde."
            ),
        )
    db.add(EnrollmentDocumentFile(document_id=document.id, data=data))


async def read_document_file(
    db: AsyncSession, document: EnrollmentDocument, settings: Settings
) -> bytes:
    data = await db.scalar(
        select(EnrollmentDocumentFile.data).where(
            EnrollmentDocumentFile.document_id == document.id
        )
    )
    # Fecha a transação de leitura: a conversa com o Google leva segundos.
    await db.commit()
    if data is None and document.drive_file_id:
        data = await google_drive.download_file(document.drive_file_id, settings)
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="O arquivo não está mais guardado. É preciso enviá-lo de novo.",
        )
    return data


async def count_waiting_files(db: AsyncSession, edition_id: UUID) -> int:
    """Quantos arquivos da edição ainda não foram para o Drive."""
    return (
        await db.scalar(
            select(func.count())
            .select_from(EnrollmentDocumentFile)
            .join(EnrollmentDocument)
            .join(Application)
            .where(Application.edition_id == edition_id)
        )
        or 0
    )


@dataclass(frozen=True)
class _WaitingFile:
    id: UUID
    document_id: UUID
    drive_file_id: str
    name: str
    content_type: str
    data: bytes


async def _next_waiting_file(db: AsyncSession, edition_id: UUID) -> _WaitingFile | None:
    row = (
        await db.execute(
            select(EnrollmentDocumentFile, EnrollmentDocument, User.full_name)
            .join(EnrollmentDocument, EnrollmentDocumentFile.document_id == EnrollmentDocument.id)
            .join(Application, EnrollmentDocument.application_id == Application.id)
            .join(User, Application.user_id == User.id)
            .where(Application.edition_id == edition_id)
            .order_by(EnrollmentDocumentFile.created_at, EnrollmentDocumentFile.id)
            .limit(1)
            .execution_options(populate_existing=True)
        )
    ).first()
    await db.commit()
    if row is None:
        return None
    file, document, full_name = row
    return _WaitingFile(
        id=file.id,
        document_id=document.id,
        drive_file_id=document.drive_file_id,
        name=drive_file_name(full_name, document.doc_type, document.content_type),
        content_type=document.content_type,
        data=file.data,
    )


def drive_file_name(full_name: str, doc_type: EnrollmentDocType, content_type: str) -> str:
    """Nome do arquivo no Drive: "Ana Lima - Documento de identidade.pdf"."""
    student = "".join(ch if ch.isprintable() and ch not in "/\\" else " " for ch in full_name)
    return f"{' '.join(student.split())} - {_DOC_NAMES[doc_type]}{EXTENSION_BY_MIME[content_type]}"


async def _send(
    db: AsyncSession, waiting: _WaitingFile, folder_id: str, settings: Settings
) -> None:
    async def operation() -> None:
        async with google_drive.open_folder(folder_id, settings) as folder:
            file = (waiting.name, waiting.content_type, waiting.data)
            if waiting.drive_file_id and await folder.has(waiting.drive_file_id):
                await folder.replace(waiting.drive_file_id, *file)
                return
            new_id = await folder.reserve_id()
            await db.execute(
                update(EnrollmentDocument)
                .where(EnrollmentDocument.id == waiting.document_id)
                .values(drive_file_id=new_id)
            )
            await db.commit()
            await folder.create(new_id, *file)

    await google_drive.call_google(operation, service="Google Drive")
    # Pela linha, e não pelo documento: se chegou uma versão nova, ela continua na fila.
    await db.execute(
        delete(EnrollmentDocumentFile).where(EnrollmentDocumentFile.id == waiting.id)
    )
    await db.commit()


async def check_folder(folder_id: str, settings: Settings) -> bool:
    """Recusa a pasta que não serve. Devolve se deu para conferir quem tem acesso a ela."""

    async def operation() -> bool:
        async with google_drive.open_folder(folder_id, settings) as folder:
            return await folder.check()

    return await google_drive.call_google(operation, service="Google Drive")


async def send_waiting_files(
    db: AsyncSession, edition: Edition, settings: Settings, *, max_seconds: float | None = None
) -> int:
    """Envia ao Drive os arquivos que esperam no banco e devolve quantos foram.

    Para no primeiro erro, com o que já subiu confirmado, ou ao passar de `max_seconds`.
    """
    folder_id = edition.documents_drive_folder_id
    if not folder_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vincule primeiro a pasta dos documentos desta edição.",
        )
    await db.commit()
    await check_folder(folder_id, settings)
    started = time.monotonic()
    sent = 0
    while max_seconds is None or time.monotonic() - started < max_seconds:
        async with _send_lock:
            waiting = await _next_waiting_file(db, edition.id)
            if waiting is None:
                break
            await _send(db, waiting, folder_id, settings)
            sent += 1
    return sent


async def send_waiting_files_in_background(
    session_factory: async_sessionmaker[AsyncSession],
    edition_id: UUID,
    settings: Settings,
    *,
    actor_id: UUID | None,
) -> None:
    """Envia o que espera no banco depois que a resposta já saiu. Nunca levanta erro.

    Se falhar, os arquivos continuam no banco e vão no envio seguinte ou pelo painel.
    """
    try:
        async with session_factory() as db:
            edition = await db.get(Edition, edition_id)
            if edition is None or not edition.documents_drive_folder_id:
                return
            if sent := await send_waiting_files(db, edition, settings):
                await record_audit(
                    db,
                    actor_id=actor_id,
                    channel="sync",
                    action="enrollment.documents_auto_sent",
                    target=str(edition_id),
                    metadata={"edition_code": edition.code, "documents_count": sent},
                )
                await db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Falha ao enviar documentos ao Google Drive (edition_id=%s): %s", edition_id, exc
        )


def schedule_waiting_files(
    background_tasks: BackgroundTasks,
    db: AsyncSession,
    edition: Edition,
    settings: Settings,
    *,
    actor_id: UUID | None,
) -> None:
    """Agenda o envio para depois da resposta, se a edição tem pasta vinculada."""
    if not edition.documents_drive_folder_id or db.bind is None:
        return
    if not settings.google_sheets_enabled:
        return
    session_factory = async_sessionmaker(
        bind=db.bind, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    background_tasks.add_task(
        send_waiting_files_in_background,
        session_factory,
        edition.id,
        settings,
        actor_id=actor_id,
    )
