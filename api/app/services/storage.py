import io
import re
import zlib
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status
from PIL import Image, ImageOps

from app.core.config import Settings

_MAX_ORIGINAL_NAME_LEN = 160

# Imagens: acima disso o arquivo é recusado antes de ser decodificado (bomba de
# descompressão). 30 milhões de pixels cobrem fotos de celular e digitalizações A4 a 300 dpi.
_MAX_IMAGE_PIXELS = 30_000_000
_JPEG_QUALITY_STEPS = (90, 82, 74, 66)
_IMAGE_FORMATS_BY_MIME: dict[str, tuple[str, ...]] = {
    "image/png": ("PNG",),
    # Fotos de alguns celulares saem como MPO (JPEG com imagens extras): fica só a primeira.
    "image/jpeg": ("JPEG", "MPO"),
}

# PDF: limites da varredura dos fluxos comprimidos (ver `find_unsafe_pdf_feature`).
_PDF_SCAN_CHUNK_BYTES = 1024 * 1024
_PDF_SCAN_BUDGET_BYTES = 256 * 1024 * 1024
_PDF_MAX_STREAMS = 5000
_PDF_NAME_END = rb"(?![^\s/<>\[\]()%{}])"
_PDF_FORBIDDEN_NAMES = re.compile(
    rb"/(?:JavaScript|OpenAction|Launch|EmbeddedFiles?|RichMedia)" + _PDF_NAME_END
)
_PDF_ENCRYPT = re.compile(rb"/Encrypt" + _PDF_NAME_END)
_PDF_OBJECT_STREAM = re.compile(rb"/ObjStm" + _PDF_NAME_END)
_PDF_NAME_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")
_PDF_STREAM_START = re.compile(rb"(?<!end)stream(?:\r\n|\n)")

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


def _unescape_pdf_names(data: bytes) -> bytes:
    """Troca `#xx` pelo caractere correspondente: `/Java#53cript` é o nome `/JavaScript`."""
    return _PDF_NAME_ESCAPE.sub(lambda match: bytes([int(match.group(1), 16)]), data)


def _inflate_chunks(compressed: memoryview) -> Iterator[bytes]:
    """Descomprime um fluxo zlib em pedaços de no máximo `_PDF_SCAN_CHUNK_BYTES`.

    Para sem erro quando o fluxo não é zlib válido (imagens JPEG, por exemplo).
    """
    decompressor = zlib.decompressobj()
    pending: bytes | memoryview = compressed
    try:
        while True:
            before = len(pending)
            chunk = decompressor.decompress(pending, _PDF_SCAN_CHUNK_BYTES)
            if chunk:
                yield chunk
            pending = decompressor.unconsumed_tail
            if decompressor.eof:
                return
            # Pedaço cheio com a entrada toda consumida: ainda pode haver saída retida.
            drained = not pending and len(chunk) < _PDF_SCAN_CHUNK_BYTES
            if drained or (not chunk and len(pending) >= before):
                return
    except zlib.error:
        return


def find_unsafe_pdf_feature(data: bytes) -> str | None:
    """Procura em um PDF recursos que executam código ou escondem arquivos.

    Devolve `"active"` (scripts, ações automáticas, anexos), `"opaque"` (não deu para
    verificar: criptografia com fluxos de objetos, ou estrutura grande demais) ou `None`.

    É uma barreira, não um analisador completo: confere os nomes `/JavaScript`,
    `/OpenAction`, `/Launch`, `/EmbeddedFile(s)` e `/RichMedia` no texto do arquivo (com
    os escapes `#xx` desfeitos) e dentro de todo fluxo zlib, onde um PDF moderno guarda
    os objetos comprimidos. PDFs simples e válidos passam.
    """
    plain = _unescape_pdf_names(data)
    if _PDF_FORBIDDEN_NAMES.search(plain):
        return "active"
    # Com criptografia, os fluxos de objetos não podem ser lidos: não dá para garantir.
    if _PDF_ENCRYPT.search(plain) and _PDF_OBJECT_STREAM.search(plain):
        return "opaque"

    view = memoryview(data)
    scanned = 0
    streams = 0
    for start in _PDF_STREAM_START.finditer(data):
        header = data[start.end() : start.end() + 2]
        # Cabeçalho zlib: método 8 e soma de verificação múltipla de 31.
        if len(header) < 2 or header[0] & 0x0F != 8 or ((header[0] << 8) | header[1]) % 31:
            continue
        streams += 1
        if streams > _PDF_MAX_STREAMS:
            return "opaque"
        overlap = b""
        for chunk in _inflate_chunks(view[start.end() :]):
            scanned += len(chunk)
            if scanned > _PDF_SCAN_BUDGET_BYTES:
                return "opaque"
            if _PDF_FORBIDDEN_NAMES.search(_unescape_pdf_names(overlap + chunk)):
                return "active"
            overlap = chunk[-32:]
    return None


def _reject_unsafe_pdf(data: bytes) -> None:
    problem = find_unsafe_pdf_feature(data)
    if problem == "active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "O PDF contém scripts, ações automáticas ou arquivos anexos, que não são "
                "aceitos. Gere um PDF simples (por exemplo, imprimindo o documento em PDF) "
                "ou envie uma foto ou digitalização."
            ),
        )
    if problem == "opaque":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Não foi possível verificar este PDF (proteção por senha ou estrutura "
                "complexa demais). Envie um PDF sem proteção ou uma foto do documento."
            ),
        )


def _invalid_format() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Formato inválido. Envie apenas PDF, PNG ou JPEG válidos.",
    )


def _too_large(settings: Settings) -> HTTPException:
    max_mb = settings.max_upload_bytes // (1024 * 1024)
    return HTTPException(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
        detail=f"O arquivo excede o limite máximo de {max_mb} MB.",
    )


def sanitize_image(data: bytes, mime_type: str, settings: Settings) -> bytes:
    """Decodifica e regrava um PNG ou JPEG só com os pixels.

    Some tudo o que não é imagem: EXIF (local e aparelho), perfis de cor, comentários,
    textos do PNG e bytes colados depois do fim do arquivo (arquivo que também é outro
    formato). A rotação do EXIF é aplicada antes, para a foto não girar.
    """
    try:
        with Image.open(io.BytesIO(data), formats=_IMAGE_FORMATS_BY_MIME[mime_type]) as image:
            width, height = image.size
            if width * height > _MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        "A imagem tem resolução alta demais. Reduza o tamanho da foto "
                        "e envie novamente."
                    ),
                )
            image.load()
            ImageOps.exif_transpose(image, in_place=True)
            return _encode_clean_image(image, mime_type, settings)
    except HTTPException:
        raise
    except Exception as exc:  # o Pillow levanta vários tipos de erro para arquivos corrompidos
        raise _invalid_format() from exc


def _encode_clean_image(image: Image.Image, mime_type: str, settings: Settings) -> bytes:
    if mime_type == "image/jpeg":
        if image.mode not in ("L", "RGB"):
            image = image.convert("RGB")
        image.info = {}
        for quality in _JPEG_QUALITY_STEPS:
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=quality, optimize=True)
            if output.tell() <= settings.max_upload_bytes:
                return output.getvalue()
        raise _too_large(settings)

    if "transparency" in image.info:
        # A transparência de PNG com paleta ou cor-chave mora fora dos pixels e se
        # perderia ao limpar os metadados: vira canal alfa.
        image = image.convert("RGBA")
    image.info = {}
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    if output.tell() > settings.max_upload_bytes:
        raise _too_large(settings)
    return output.getvalue()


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
    """Valida e grava arquivo privado de matrícula fora de public/.

    O tipo vem do conteúdo (PDF, PNG ou JPEG). PNG e JPEG são regravados sem metadados
    (`sanitize_image`) e PDFs com scripts ou anexos são recusados. O tamanho devolvido é
    o do arquivo gravado, que pode diferir do enviado.
    """
    size_bytes = len(data)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O arquivo enviado está vazio.",
        )
    if size_bytes > settings.max_upload_bytes:
        raise _too_large(settings)

    mime_type = detect_allowed_mime(data)
    if mime_type is None:
        raise _invalid_format()

    if mime_type == "application/pdf":
        _reject_unsafe_pdf(data)
    else:
        # Imagens são regravadas só com os pixels; o arquivo guardado é o regravado.
        data = sanitize_image(data, mime_type, settings)
        size_bytes = len(data)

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
