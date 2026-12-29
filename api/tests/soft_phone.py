"""Celular de mentira: cria e usa passkeys como um aparelho de verdade."""

import hashlib
import json
import secrets
import struct
from dataclasses import dataclass, field

import cbor2
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.hashes import SHA256
from webauthn.helpers import bytes_to_base64url as b64

UNLOCKED, NOT_UNLOCKED = 0x1D, 0x19  # presente, em nuvem, com e sem desbloqueio
HAS_NEW_KEY = 0x40


class AlreadyRegistered(Exception):
    """O aparelho já guarda uma das chaves que o site mandou recusar."""


@dataclass
class SoftPhone:
    origin: str = "http://localhost:5000"
    flags: int = UNLOCKED
    keys: dict[str, ec.EllipticCurvePrivateKey] = field(default_factory=dict)

    def create(self, options: dict) -> dict:
        """O que `navigator.credentials.create` devolve."""
        if any(known["id"] in self.keys for known in options["excludeCredentials"]):
            raise AlreadyRegistered
        key = ec.generate_private_key(ec.SECP256R1())
        numbers = key.public_key().public_numbers()
        credential_id = secrets.token_bytes(32)
        cose = {1: 2, 3: -7, -1: 1, -2: numbers.x.to_bytes(32), -3: numbers.y.to_bytes(32)}
        auth_data = (
            self._auth_data(options["rp"]["id"], self.flags | HAS_NEW_KEY)
            + bytes(16)
            + struct.pack(">H", len(credential_id))
            + credential_id
            + cbor2.dumps(cose)
        )
        self.keys = {**self.keys, b64(credential_id): key}
        return self._credential(
            b64(credential_id),
            clientDataJSON=b64(self._client_data("webauthn.create", options)),
            attestationObject=b64(
                cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
            ),
        )

    def sign(self, options: dict) -> dict:
        """O que `navigator.credentials.get` devolve, com a chave mais nova do aparelho."""
        credential_id, key = list(self.keys.items())[-1]
        client_data = self._client_data("webauthn.get", options)
        auth_data = self._auth_data(options["rpId"], self.flags)
        signed = auth_data + hashlib.sha256(client_data).digest()
        return self._credential(
            credential_id,
            clientDataJSON=b64(client_data),
            authenticatorData=b64(auth_data),
            signature=b64(key.sign(signed, ec.ECDSA(SHA256()))),
        )

    def _client_data(self, kind: str, options: dict) -> bytes:
        data = {"type": kind, "challenge": options["challenge"], "origin": self.origin}
        return json.dumps(data).encode()

    @staticmethod
    def _auth_data(domain: str, flags: int) -> bytes:
        return hashlib.sha256(domain.encode()).digest() + struct.pack(">BI", flags, 0)

    @staticmethod
    def _credential(credential_id: str, **response: str) -> dict:
        return {
            "id": credential_id,
            "rawId": credential_id,
            "type": "public-key",
            "response": response,
        }
