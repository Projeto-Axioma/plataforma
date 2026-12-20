from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import Settings

_MAX_ORIGINAL_NAME_LEN = 160

_EXTENSION_BY_MIME: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}


def detect_allowed_mime(data: bytes) -> str | None:
    """Detecta tipo real do arquivo pelos magic bytes (PDF, PNG ou JPEG)."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return None


def sanitize_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "documento").name
    cleaned = "".join(
        ch if (ch.isprintable() and ch not in {"/", "\\", "\x00"}) else "_"
        for ch in base
    ).strip()
    if not cleaned or cleaned in {".", ".."}:
        return "documento"
    return cleaned[:_MAX_ORIGINAL_NAME_LEN]


_ACCEPTED_SUFFIXES_BY_MIME: dict[str, frozenset[str]] = {
    "application/pdf": frozenset({".pdf"}),
    "image/png": frozenset({".png"}),
    "image/jpeg": frozenset({".jpg", ".jpeg"}),
}


def download_filename(original_filename: str | None, content_type: str) -> str:
    """Nome oferecido no download, sempre com a extensão do tipo real do arquivo.

    O tipo é detectado pelo conteúdo no envio, mas o nome original vem do usuário: um
    arquivo `RG.html` que começa com `%PDF-` seria baixado pela equipe como `.html`.
    Aqui a extensão do nome é trocada pela do tipo detectado.
    """
    safe_name = sanitize_filename(original_filename)
    accepted = _ACCEPTED_SUFFIXES_BY_MIME.get(content_type)
    if accepted is None:
        return "documento"
    suffix = Path(safe_name).suffix.lower()
    if suffix in accepted:
        return safe_name
    stem = Path(safe_name).stem.strip(". ") or "documento"
    return f"{stem}{_EXTENSION_BY_MIME[content_type]}"


def _enrollments_dir(settings: Settings) -> Path:
    root = Path(settings.upload_dir).resolve()
    target = (root / "enrollments").resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def save_enrollment_file(
    data: bytes,
    original_filename: str | None,
    settings: Settings,
) -> tuple[str, str, str, int]:
    """Valida e grava arquivo privado de matrícula fora de public/."""
    size_bytes = len(data)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo enviado está vazio.",
        )
    if size_bytes > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"O arquivo excede o limite máximo de {max_mb} MB.",
        )

    mime_type = detect_allowed_mime(data)
    if mime_type is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato inválido. Envie apenas PDF, PNG ou JPEG válidos.",
        )

    ext = _EXTENSION_BY_MIME[mime_type]
    safe_original = sanitize_filename(original_filename)
    storage_key = f"{uuid4().hex}{ext}"

    target_dir = _enrollments_dir(settings)
    destination = (target_dir / storage_key).resolve()
    if destination.parent != target_dir:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nome de arquivo inválido.",
        )

    destination.write_bytes(data)
    return storage_key, safe_original, mime_type, size_bytes


def resolve_enrollment_file(storage_key: str, settings: Settings) -> Path:
    target_dir = _enrollments_dir(settings)
    if not storage_key or Path(storage_key).name != storage_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo de matrícula não encontrado.",
        )
    candidate = (target_dir / storage_key).resolve()
    if candidate.parent != target_dir or not candidate.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo de matrícula não encontrado.",
        )
    return candidate


def delete_enrollment_file(storage_key: str, settings: Settings) -> None:
    target_dir = _enrollments_dir(settings)
    if not storage_key or Path(storage_key).name != storage_key:
        return
    candidate = (target_dir / storage_key).resolve()
    if candidate.parent == target_dir and candidate.is_file():
        candidate.unlink(missing_ok=True)
