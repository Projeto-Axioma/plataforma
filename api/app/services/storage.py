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
# Modos de PNG em que a transparência é uma cor (ou entradas da paleta) e pode ser
# regravada sem trocar o modo da imagem.
_PNG_MODES_WITH_KEYED_TRANSPARENCY = frozenset({"P", "L", "RGB"})
_IMAGE_FORMATS_BY_MIME: dict[str, tuple[str, ...]] = {
    "image/png": ("PNG",),
    # Fotos de alguns celulares saem como MPO (JPEG com imagens extras): fica só a primeira.
    "image/jpeg": ("JPEG", "MPO"),
}

# PDF: limites da varredura dos fluxos comprimidos (ver `find_unsafe_pdf_feature`).
# O orçamento cobre o que é descomprimido em todo o arquivo. Uma página A4 digitalizada
# a 300 dpi e impressa em PDF pelo navegador já ocupa cerca de 25 MiB descomprimida, então
# um orçamento menor recusaria digitalizações comuns de poucas páginas.
_PDF_SCAN_CHUNK_BYTES = 1024 * 1024
_PDF_SCAN_BUDGET_BYTES = 128 * 1024 * 1024
_PDF_MAX_STREAMS = 5000
# Texto repetido entre um pedaço e o seguinte da descompressão: maior que qualquer nome
# proibido escrito só com escapes `#xx` (`/EmbeddedFiles` assim ocupa 40 bytes).
_PDF_SCAN_OVERLAP_BYTES = 1024
# Fluxos de objetos (`/ObjStm`): o dicionário de cada um é conferido em uma janela curta.
_PDF_MAX_OBJECT_STREAMS = 1000
_PDF_OBJSTM_WINDOW_BYTES = 4096

_PDF_WS = rb"[\x00\t\n\x0c\r ]"
_PDF_NAME_END = rb"(?![^\s\x00/<>\[\]()%{}])"


def _pdf_char_escape(char: int) -> bytes:
    """Padrão do escape `#xx` de um caractere, com os dígitos em maiúscula ou minúscula."""
    return b"#" + b"".join(
        b"[" + bytes([d]) + bytes([d]).upper() + b"]" if d in b"abcdef" else bytes([d])
        for d in f"{char:02x}".encode()
    )


def _pdf_name(name: str) -> bytes:
    """Padrão de um nome de PDF, sem a barra, que aceita cada caractere como `#xx`.

    `/Java#53cript` é o nome `/JavaScript`. Casar o escape no próprio padrão evita
    reescrever o arquivo inteiro (uma troca por escape custava segundos em arquivos
    montados só com escapes).
    """
    return b"".join(
        b"(?:" + re.escape(bytes([char])) + b"|" + _pdf_char_escape(char) + b")"
        for char in name.encode("ascii")
    )


def _pdf_names(names: dict[str, bytes]) -> re.Pattern[bytes]:
    """Uma busca por vários nomes (cada um seguido do seu padrão), agrupados pela inicial.

    O agrupamento deixa o motor descartar cedo um nome que não começa com nenhuma das
    iniciais; sem ele, um arquivo cheio de barras custava três vezes mais para varrer.
    """
    by_first: dict[int, list[bytes]] = {}
    for name, suffix in names.items():
        first = name.encode("ascii")[0]
        by_first.setdefault(first, []).append(_pdf_name(name[1:]) + suffix)
    groups = []
    for first, rests in by_first.items():
        rest = b"(?:" + b"|".join(rests) + b")"
        groups.append(re.escape(bytes([first])) + rest)
        groups.append(_pdf_char_escape(first) + rest)
    return re.compile(b"/(?:" + b"|".join(groups) + b")")


# Nomes que, onde quer que apareçam, indicam conteúdo ativo: scripts, ações que abrem
# programas, arquivos ou endereços, envio de formulário, anexos e multimídia.
_PDF_FORBIDDEN_NAMES = _pdf_names(
    dict.fromkeys(
        (
            "JavaScript",
            "OpenAction",
            "Launch",
            "EmbeddedFiles",
            "EmbeddedFile",
            "RichMedia",
            "GoToR",
            "GoToE",
            "SubmitForm",
            "ImportData",
            "Rendition",
        ),
        _PDF_NAME_END,
    )
)

# Nomes curtos (`/AA`, `/JS`, `/XFA`) aparecem por acaso em dados binários (imagens), então
# só contam seguidos de um valor do tipo certo. Comentário entre o nome e o valor: só os
# curtos, para a busca não ficar quadrática.
_PDF_GAPS = rb"(?:[\x00\t\n\x0c\r ]|%[^\r\n]{0,32}[\r\n])*+"
_PDF_AFTER_GAP = rb"(?<=[\x00\t\n\x0c\r ])"
_PDF_REF = (
    _PDF_AFTER_GAP + rb"\d++" + _PDF_GAPS + _PDF_AFTER_GAP + rb"\d++" + _PDF_GAPS
    + _PDF_AFTER_GAP + rb"R" + _PDF_NAME_END
)
_PDF_SHORT_NAMES = _pdf_names(
    {
        # Ações adicionais: dicionário ou referência a ele.
        "AA": _PDF_GAPS + rb"(?:<<|" + _PDF_REF + rb")",
        # Formulário XFA: lista ou referência a um fluxo.
        "XFA": _PDF_GAPS + rb"(?:\[|" + _PDF_REF + rb")",
        # Código JavaScript: texto que começa como código, texto hexadecimal ou referência.
        "JS": _PDF_GAPS
        + rb"(?:\([\x00\t\n\x0c\r ]*+(?:\xfe\xff|\xef\xbb\xbf|[A-Za-z_$][A-Za-z0-9_$.]{2})"
        + rb"|<[0-9A-Fa-f\x00\t\n\x0c\r ]*+>|"
        + _PDF_REF
        + rb")",
    }
)
# Fim de um nome curto, para saber se o valor dele pode ter ficado para o próximo pedaço.
_PDF_SHORT_NAME_AT_END = re.compile(
    b"/(?:" + b"|".join(_pdf_name(n) for n in ("AA", "XFA", "JS")) + rb")\Z"
)
# Fim de pedaço que ainda pode ser o começo do valor de um nome curto.
_PDF_PENDING_VALUE_CHARS = b"\x00\t\n\x0c\r 0123456789<(["
_PDF_SPACE_RUN = re.compile(rb"[\x00\t\x0c ]+")
_PDF_LINE_BREAK_RUN = re.compile(rb"[ \r\n]*[\r\n][ \r\n]*")

_PDF_ENCRYPT = re.compile(b"/" + _pdf_name("Encrypt") + _PDF_NAME_END)
_PDF_OBJECT_STREAM = re.compile(b"/" + _pdf_name("ObjStm") + _PDF_NAME_END)
_PDF_STREAM_START = re.compile(rb"(?<!end)stream(?:\r\n|\n)")

# Gramática mínima de um dicionário de PDF, usada no de cada fluxo de objetos: nomes,
# números, referências, palavras-chave, textos simples, textos hexadecimais e comentários.
# Cada item é atômico: uma falha não faz o motor tentar outras divisões do mesmo texto.
_PDF_DICT_TOKEN = (
    rb"(?>" + _PDF_WS + rb"++"
    rb"|/[^\x00\t\n\x0c\r ()<>\[\]{}/%]*+"
    rb"|[+-]?(?:\d++\.?\d*+|\.\d++)"
    rb"|<<|>>|\[|\]"
    rb"|(?:R|true|false|null)" + _PDF_NAME_END
    + rb"|\((?:[^()\\]|\\.)*+\)"
    rb"|<[0-9A-Fa-f\x00\t\n\x0c\r ]*+>"
    rb"|%[^\r\n]*+)"
)
_PDF_OBJ_KEYWORD = re.compile(
    rb"(?<!\d)\d++" + _PDF_WS + rb"++\d++" + _PDF_WS + rb"++obj" + _PDF_NAME_END
)
_PDF_DICT_HEAD = re.compile(_PDF_DICT_TOKEN + rb"*", re.DOTALL)
_PDF_DICT_TAIL = re.compile(
    _PDF_DICT_TOKEN + rb"*?>>" + _PDF_WS + rb"*stream(?:\r\n|\n)", re.DOTALL
)
_PDF_DICT_NAME = re.compile(rb"/[^\x00\t\n\x0c\r ()<>\[\]{}/%]*")
# `/Filter 5 0 R`: o filtro de verdade fica em outro objeto, fora da conferência.
_PDF_INDIRECT_FILTER = re.compile(
    b"/(?:" + _pdf_name("Filter") + b"|" + _pdf_name("DecodeParms") + b")"
    + _PDF_NAME_END
    + b"(?>" + _PDF_WS + b"|%[^\\r\\n]*+)*+\\d"
)
_PDF_ESCAPE = re.compile(rb"#([0-9A-Fa-f]{2})")
_PDF_FLATE_NAMES = frozenset({b"/FlateDecode", b"/Fl"})
# Filtros que a varredura não decodifica: um fluxo de objetos com qualquer um deles (ou
# com preditor) esconderia os nomes proibidos.
_PDF_UNSCANNABLE_FILTER_NAMES = frozenset(
    {
        b"/ASCIIHexDecode",
        b"/AHx",
        b"/ASCII85Decode",
        b"/A85",
        b"/LZWDecode",
        b"/LZW",
        b"/RunLengthDecode",
        b"/RL",
        b"/CCITTFaxDecode",
        b"/CCF",
        b"/JBIG2Decode",
        b"/DCTDecode",
        b"/DCT",
        b"/JPXDecode",
        b"/Crypt",
        b"/Predictor",
    }
)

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


def _unescape_pdf_name(name: bytes) -> bytes:
    """Troca `#xx` pelo caractere correspondente em um nome só."""
    return _PDF_ESCAPE.sub(lambda match: bytes([int(match.group(1), 16)]), name)


def _collapse_pdf_whitespace(data: bytes) -> bytes:
    """Agrupa cada sequência de espaços em um espaço só, ou em uma quebra de linha.

    Para o PDF, qualquer quantidade de espaço separa as palavras do mesmo jeito. A quebra
    de linha fica porque ela encerra comentários.
    """
    # Primeiro os espaços: depois deles não sobra sequência longa sem quebra de linha.
    return _PDF_LINE_BREAK_RUN.sub(b"\n", _PDF_SPACE_RUN.sub(b" ", data))


def _has_active_names(text: bytes) -> bool:
    return bool(_PDF_FORBIDDEN_NAMES.search(text) or _PDF_SHORT_NAMES.search(text))


def _scan_overlap(text: bytes) -> bytes:
    """O que repetir no começo do próximo pedaço da descompressão.

    Os últimos bytes, para um nome cortado ao meio. Se o pedaço termina em espaços ou no
    começo de um valor (`/AA` + muitos espaços + `12`), esse final é agrupado antes: um nome
    curto e o seu valor não escapam por terem caído em pedaços diferentes.
    """
    kept = text.rstrip(_PDF_PENDING_VALUE_CHARS)
    pending = text[len(kept) :]
    if len(pending) <= _PDF_SCAN_OVERLAP_BYTES or not _PDF_SHORT_NAME_AT_END.search(
        kept[-16:]
    ):
        return text[-_PDF_SCAN_OVERLAP_BYTES:]
    return kept[-_PDF_SCAN_OVERLAP_BYTES:] + _collapse_pdf_whitespace(pending)[
        -_PDF_SCAN_OVERLAP_BYTES:
    ]


def _is_zlib_header(header: bytes | memoryview) -> bool:
    """Cabeçalho zlib: método 8 e soma de verificação múltipla de 31."""
    return len(header) >= 2 and header[0] & 0x0F == 8 and not ((header[0] << 8) | header[1]) % 31


def _object_stream_is_opaque(data: bytes, name_start: int, name_end: int) -> bool:
    """Confere o dicionário de um fluxo de objetos (`/Type /ObjStm`).

    A varredura só lê fluxos zlib puros. Um fluxo de objetos com outro filtro, com mais de
    um filtro, com preditor, com o filtro em outro objeto ou com dicionário fora do comum
    não pode ser conferido: o PDF é recusado como "opaco".
    """
    window_start = max(0, name_start - _PDF_OBJSTM_WINDOW_BYTES)
    head_window = data[window_start:name_start]
    # O último "N G obj" antes do nome abre o objeto do fluxo.
    obj_keyword = next(reversed(list(_PDF_OBJ_KEYWORD.finditer(head_window))), None)
    if obj_keyword is None:
        return True
    head = head_window[obj_keyword.end() :]
    if _PDF_DICT_HEAD.fullmatch(head) is None:
        return True
    tail = _PDF_DICT_TAIL.match(data, name_end, name_end + _PDF_OBJSTM_WINDOW_BYTES)
    if tail is None:
        return True

    dictionary = head + data[name_start : tail.end()]
    if _PDF_INDIRECT_FILTER.search(dictionary):
        return True
    names = [_unescape_pdf_name(name) for name in _PDF_DICT_NAME.findall(dictionary)]
    if any(name in _PDF_UNSCANNABLE_FILTER_NAMES for name in names):
        return True
    flate_count = sum(1 for name in names if name in _PDF_FLATE_NAMES)
    if flate_count > 1:
        return True
    # Sem filtro, os objetos estão em texto puro e já foram conferidos com o arquivo.
    return flate_count == 1 and not _is_zlib_header(data[tail.end() : tail.end() + 2])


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
    verificar: criptografia com fluxos de objetos, fluxo de objetos com filtro que a
    varredura não lê, ou estrutura grande demais) ou `None`.

    É uma barreira, não um analisador completo: procura os nomes proibidos (inclusive
    escritos com escapes `#xx`) no texto do arquivo e dentro de todo fluxo zlib, onde um
    PDF moderno guarda os objetos comprimidos. PDFs simples e válidos passam.
    """
    if _has_active_names(data):
        return "active"
    object_streams = list(_PDF_OBJECT_STREAM.finditer(data))
    # Com criptografia, os fluxos de objetos não podem ser lidos: não dá para garantir.
    if object_streams and _PDF_ENCRYPT.search(data):
        return "opaque"
    if len(object_streams) > _PDF_MAX_OBJECT_STREAMS:
        return "opaque"
    for match in object_streams:
        if _object_stream_is_opaque(data, match.start(), match.end()):
            return "opaque"

    view = memoryview(data)
    scanned = 0
    streams = 0
    for start in _PDF_STREAM_START.finditer(data):
        if not _is_zlib_header(data[start.end() : start.end() + 2]):
            continue
        streams += 1
        if streams > _PDF_MAX_STREAMS:
            return "opaque"
        overlap = b""
        for chunk in _inflate_chunks(view[start.end() :]):
            scanned += len(chunk)
            if scanned > _PDF_SCAN_BUDGET_BYTES:
                return "opaque"
            text = overlap + chunk
            if _has_active_names(text):
                return "active"
            overlap = _scan_overlap(text)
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

    # A transparência de PNG com paleta ou cor-chave mora fora dos pixels e se perderia
    # ao limpar os metadados. Ela é regravada à parte, no mesmo modo: virar canal alfa
    # (RGBA) quadruplica os bytes de uma imagem com paleta e estourava o limite.
    transparency = image.info.get("transparency")
    image.info = {}
    attempts: list[tuple[Image.Image, dict[str, object]]] = []
    if transparency is None:
        attempts.append((image, {}))
    else:
        if image.mode in _PNG_MODES_WITH_KEYED_TRANSPARENCY:
            attempts.append((image, {"transparency": transparency}))
        attempts.append((image.convert("RGBA"), {}))

    for candidate, extra in attempts:
        output = io.BytesIO()
        try:
            candidate.save(output, format="PNG", optimize=True, **extra)
        except (OSError, TypeError, ValueError):
            # Transparência em formato que o Pillow não regrava: tenta a próxima forma.
            continue
        if output.tell() <= settings.max_upload_bytes:
            return output.getvalue()
    raise _too_large(settings)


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
