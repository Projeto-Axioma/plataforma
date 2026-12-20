"""Testes do varredor de segredos `scripts/scan_segredos.py` (usado no CI)."""

import importlib.util
import secrets
import sys
from pathlib import Path
from types import ModuleType

from app.core.security import generate_api_key

SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "scan_segredos.py"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("axioma_scan_segredos", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # As dataclasses do script consultam sys.modules para resolver as anotações.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scanner = _load_script()


def _kinds(line: str) -> list[str]:
    return [finding.kind for finding in scanner.scan_line(line, "arquivo:1")]


def test_scanner_and_api_agree_on_the_key_format() -> None:
    """O varredor reimplementa a soma de verificação; ela tem de bater com a da API."""
    for _ in range(50):
        raw_key, _prefix, _hash = generate_api_key()
        assert scanner.has_valid_axm_checksum(raw_key)
        assert _kinds(f'AXIOMA_API_KEY="{raw_key}"') == ["chave de API axm_"]
        assert _kinds(f"Authorization: Bearer {raw_key}") == ["chave de API axm_"]


def test_lookalikes_are_not_reported() -> None:
    raw_key, _prefix, _hash = generate_api_key()
    tampered = raw_key[:-1] + ("0" if raw_key[-1] != "0" else "1")
    for harmless in (
        f"chave adulterada {tampered}",
        "AXIOMA_API_KEY=axm_sua_chave_aqui",
        'api_key="axm_test_key_123"',
        "prefixo axm_ citado na documentação",
        f"identificador_maior_{raw_key}",
        r'"private_key": "-----BEGIN PRIVATE KEY-----\nFAKE\n-----END PRIVATE KEY-----\n"',
        "postgresql+psycopg://axioma:axioma_dev_password@localhost:5432/axioma_dev",
        "postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/axioma",
    ):
        assert _kinds(harmless) == [], harmless


def test_legacy_keys_and_other_providers_are_reported() -> None:
    legacy = "axm_" + secrets.token_urlsafe(32)
    assert _kinds(f"chave antiga: {legacy}") == ["chave de API axm_ (formato antigo)"]

    private_key = "-----BEGIN " + "PRIVATE KEY-----"
    assert _kinds(private_key) == ["chave privada (PEM)"]
    database_url = "postgresql://" + "app" + ":" + "s3nh4-de-verdade" + "@ep-x.neon.tech/axioma"
    assert _kinds(f"DATABASE_URL={database_url}") == ["URL de banco com senha"]
    hook = "https://api.render.com/deploy/srv-" + "abc123" + "?key=" + "Zx9_valor-qualquer"
    assert _kinds(hook) == ["deploy hook do Render"]


def test_allow_marker_and_masking() -> None:
    raw_key, _prefix, _hash = generate_api_key()
    assert _kinds(f"{raw_key}  # gitleaks:allow") == []

    finding = next(scanner.scan_line(raw_key, "config.json:3"))
    description = finding.describe()
    assert raw_key not in description
    assert description.startswith("config.json:3: chave de API axm_")
    assert scanner.mask(raw_key) == f"{raw_key[:8]}… (46 caracteres)"


def test_automatic_revocation_refuses_plain_http() -> None:
    raw_key, _prefix, _hash = generate_api_key()
    finding = next(scanner.scan_line(raw_key, "x:1"))
    # Nenhuma requisição é feita: a chave não pode sair por um canal sem criptografia.
    assert scanner.report_leaks("http://api.exemplo.invalid", [finding]) == 0
