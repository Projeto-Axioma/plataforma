#!/usr/bin/env python3
"""Varredura de segredos do repositório, com atenção às chaves de API `axm_`.

Só usa a biblioteca padrão, para rodar em qualquer máquina e no CI sem instalar nada.

    python3 scripts/scan_segredos.py              # arquivos versionados
    python3 scripts/scan_segredos.py --historico  # todo o histórico do git
    python3 scripts/scan_segredos.py --revogar-em https://<api>  # revoga as chaves achadas

O valor encontrado nunca é impresso inteiro. Com `--revogar-em`, cada chave `axm_`
achada é enviada a `POST /api/v1/api-keys/report-leak`, que a revoga na hora (a rota
não exige login: quem tem a chave em mãos só pode reduzir o dano ao revogá-la).

Sai com código 1 se achar algo, 0 se o repositório estiver limpo.
"""

from __future__ import annotations

import argparse
import json
import re
import string
import subprocess
import sys
import urllib.error
import urllib.request
import zlib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

_BASE62 = string.digits + string.ascii_uppercase + string.ascii_lowercase
_AXM_BODY = 36
_AXM_CHECKSUM = 6

# Formato atual: axm_ + 36 base62 + 6 base62 de CRC32. O limite de palavra evita casar
# um pedaço de um identificador maior.
AXM_CURRENT = re.compile(r"(?<![0-9A-Za-z_])axm_[0-9A-Za-z]{42}(?![0-9A-Za-z])")
# Formato antigo: axm_ + secrets.token_urlsafe(32), 43 caracteres com `-` e `_`.
AXM_LEGACY = re.compile(r"(?<![0-9A-Za-z_])axm_[0-9A-Za-z_-]{43}(?![0-9A-Za-z_-])")

OTHER_PATTERNS: dict[str, re.Pattern[str]] = {
    "chave privada (PEM)": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?!\\n(?:FAKE|MOCK)\\n)"),
    "chave de API do Google": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "segredo de cliente OAuth do Google": re.compile(r"GOCSPX-[A-Za-z0-9_\-]{20,}"),
    "token de atualização do Google": re.compile(r"1//[0-9A-Za-z_\-]{40,}"),
    "token do GitHub": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{60,})"),
    "chave da AWS": re.compile(r"AKIA[0-9A-Z]{16}"),
    "chave de API do Render": re.compile(r"rnd_[A-Za-z0-9]{24,}"),
    "deploy hook do Render": re.compile(
        r"api\.render\.com/deploy/srv-[a-z0-9]+\?key=[A-Za-z0-9_\-]+"
    ),
    "token do npm": re.compile(r"npm_[A-Za-z0-9]{36}"),
    "token do Slack": re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}"),
    "JWT": re.compile(r"eyJ[A-Za-z0-9_\-]{15,}\.eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{10,}"),
    "URL de banco com senha": re.compile(
        r"postgres(?:ql)?(?:\+psycopg)?://[^:@/\s\"'<>]+:(?!axioma_dev_password@)"
        r"[^@/\s\"'<>${}]{6,}@(?!localhost|127\.0\.0\.1|db[:/])[^\s\"'<>]+"
    ),
}

SKIPPED_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".pdf", ".woff", ".woff2", ".lock",
)  # fmt: skip
SKIPPED_FILES = {"package-lock.json"}


@dataclass(frozen=True)
class Finding:
    kind: str
    location: str
    masked: str
    secret: str

    def describe(self) -> str:
        return f"{self.location}: {self.kind} ({self.masked})"


def _base62(number: int, width: int) -> str:
    digits: list[str] = []
    while number:
        number, remainder = divmod(number, 62)
        digits.append(_BASE62[remainder])
    return "".join(reversed(digits)).rjust(width, _BASE62[0])


def has_valid_axm_checksum(candidate: str) -> bool:
    """Confere a soma de verificação: separa chave de verdade de texto parecido."""
    payload = candidate[len("axm_") :]
    if len(payload) != _AXM_BODY + _AXM_CHECKSUM:
        return False
    body, checksum = payload[:_AXM_BODY], payload[_AXM_BODY:]
    return _base62(zlib.crc32(body.encode("ascii")), _AXM_CHECKSUM) == checksum


def mask(secret: str) -> str:
    return f"{secret[:8]}… ({len(secret)} caracteres)"


# Marcador para valores fictícios de teste (o mesmo que o gitleaks reconhece).
ALLOW_MARKER = "gitleaks:allow"


def scan_line(line: str, location: str) -> Iterator[Finding]:
    if ALLOW_MARKER in line:
        return
    for match in AXM_CURRENT.finditer(line):
        if has_valid_axm_checksum(match.group(0)):
            yield Finding("chave de API axm_", location, mask(match.group(0)), match.group(0))
    for match in AXM_LEGACY.finditer(line):
        yield Finding(
            "chave de API axm_ (formato antigo)", location, mask(match.group(0)), match.group(0)
        )
    for kind, pattern in OTHER_PATTERNS.items():
        for match in pattern.finditer(line):
            yield Finding(kind, location, mask(match.group(0)), match.group(0))


def _git(*args: str) -> str:
    return subprocess.run(  # noqa: S603 - comando fixo, sem entrada externa
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        errors="replace",
        check=True,
    ).stdout


def _should_skip(path: str) -> bool:
    return path.lower().endswith(SKIPPED_SUFFIXES) or Path(path).name in SKIPPED_FILES


def scan_tracked_files() -> Iterator[Finding]:
    for path in _git("ls-files").splitlines():
        if _should_skip(path):
            continue
        try:
            text = (REPO_ROOT / path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            yield from scan_line(line, f"{path}:{number}")


def scan_history() -> Iterator[Finding]:
    commit = "?"
    path = "?"
    for line in _git("log", "--all", "-p", "--no-color", "--no-ext-diff").splitlines():
        if line.startswith("commit "):
            commit = line.split()[1][:10]
        elif line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("+") and not line.startswith("+++") and not _should_skip(path):
            yield from scan_line(line[1:], f"{path} (commit {commit})")


def report_leaks(api_url: str, findings: Iterable[Finding]) -> int:
    """Pede à API a revogação imediata de cada chave `axm_` encontrada."""
    endpoint = api_url.rstrip("/") + "/api/v1/api-keys/report-leak"
    if not endpoint.startswith("https://") and "//localhost" not in endpoint:
        if "//127.0.0.1" not in endpoint:
            print("A revogação automática exige https:// (ou localhost).", file=sys.stderr)
            return 0
    reported = 0
    for secret in sorted({f.secret for f in findings if f.kind.startswith("chave de API axm_")}):
        request = urllib.request.Request(  # noqa: S310 - esquema conferido acima
            endpoint,
            data=json.dumps({"key": secret}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "axioma-scan-segredos"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
                if response.status == 200:
                    reported += 1
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"Falha ao avisar a API sobre {mask(secret)}: {exc}", file=sys.stderr)
    return reported


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Varredura de segredos do repositório Axioma.")
    parser.add_argument(
        "--historico", action="store_true", help="varre também todo o histórico do git"
    )
    parser.add_argument(
        "--revogar-em",
        metavar="URL_DA_API",
        default="",
        help="revoga na API as chaves axm_ encontradas (ex.: https://<api>.onrender.com)",
    )
    args = parser.parse_args(argv)

    findings = list(scan_tracked_files())
    if args.historico:
        findings.extend(scan_history())

    unique: dict[tuple[str, str], Finding] = {}
    for finding in findings:
        unique.setdefault((finding.kind, finding.secret), finding)

    if not unique:
        print("Nenhum segredo encontrado.")
        return 0

    print(f"ATENÇÃO: {len(unique)} possível(is) segredo(s) encontrado(s):")
    for finding in unique.values():
        print(f"  - {finding.describe()}")
    if args.revogar_em:
        reported = report_leaks(args.revogar_em, unique.values())
        print(f"Chaves axm_ enviadas à API para revogação: {reported}")
    print("Trate todo segredo listado como comprometido: revogue e emita outro.")
    print("Passo a passo em docs/seguranca/resposta-a-incidente.md.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
