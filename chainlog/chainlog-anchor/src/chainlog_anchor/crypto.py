from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption


SIGNING_EXCLUDED_FIELDS = {"signature", "anchor_hash"}


class AnchorError(Exception):
    """Base error for user-facing anchor failures."""


@dataclass(frozen=True)
class SigningIdentity:
    algorithm: str
    key_id: str
    public_key: Optional[str]


class Signer:
    identity: SigningIdentity

    def sign(self, payload: dict[str, Any]) -> str:
        raise NotImplementedError


class Ed25519Signer(Signer):
    def __init__(self, private_key: Ed25519PrivateKey, key_id: str):
        self._private_key = private_key
        public_bytes = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.identity = SigningIdentity("ed25519", key_id, b64url_encode(public_bytes))

    def sign(self, payload: dict[str, Any]) -> str:
        return b64url_encode(self._private_key.sign(canonical_bytes(payload)))


class HmacSigner(Signer):
    def __init__(self, secret: bytes, key_id: str):
        if not secret:
            raise AnchorError("HMAC secret must not be empty")
        self._secret = secret
        self.identity = SigningIdentity("hmac-sha256", key_id, None)

    def sign(self, payload: dict[str, Any]) -> str:
        digest = hmac.new(self._secret, canonical_bytes(payload), hashlib.sha256).digest()
        return b64url_encode(digest)


def b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def canonical_json(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_bytes(value: dict[str, Any]) -> bytes:
    return canonical_json(value).encode("utf-8")


def signing_payload(record: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in record.items() if key not in SIGNING_EXCLUDED_FIELDS}


def anchor_hash(record: dict[str, Any]) -> str:
    hashed = {key: value for key, value in record.items() if key != "anchor_hash"}
    return hashlib.sha256(canonical_bytes(hashed)).hexdigest()


def generate_ed25519_key(path: Path, key_id: str, overwrite: bool = False) -> dict[str, str]:
    if path.exists() and not overwrite:
        raise AnchorError(f"Key file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    private_bytes = private_key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    public_bytes = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    data = {
        "type": "ed25519",
        "key_id": key_id,
        "private_key": b64url_encode(private_bytes),
        "public_key": b64url_encode(public_bytes),
    }
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return {"key_id": key_id, "public_key": data["public_key"]}


def load_signer_from_key_file(path: Path, key_id_override: Optional[str] = None) -> Signer:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AnchorError(f"Key file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AnchorError(f"Key file is not valid JSON: {path}") from exc

    key_type = data.get("type")
    if key_type == "ed25519":
        private_value = data.get("private_key")
        key_id = key_id_override or data.get("key_id")
        if not private_value or not key_id:
            raise AnchorError("Ed25519 key file must contain private_key and key_id")
        private_key = Ed25519PrivateKey.from_private_bytes(b64url_decode(private_value))
        return Ed25519Signer(private_key, str(key_id))

    if key_type == "hmac-sha256":
        secret = data.get("secret")
        key_id = key_id_override or data.get("key_id")
        if not secret or not key_id:
            raise AnchorError("HMAC key file must contain secret and key_id")
        return HmacSigner(str(secret).encode("utf-8"), str(key_id))

    raise AnchorError(f"Unsupported key type in {path}: {key_type!r}")


def load_hmac_secret_file(path: Path) -> bytes:
    try:
        secret = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError as exc:
        raise AnchorError(f"HMAC secret file not found: {path}") from exc
    if not secret:
        raise AnchorError("HMAC secret file is empty")
    return secret.encode("utf-8")


def verify_signature(record: dict[str, Any], hmac_secret: Optional[bytes] = None) -> None:
    algorithm = record.get("signature_algorithm")
    signature = record.get("signature")
    if not isinstance(signature, str):
        raise AnchorError("Record is missing signature")
    payload = signing_payload(record)

    if algorithm == "ed25519":
        public_key_value = record.get("public_key")
        if not isinstance(public_key_value, str):
            raise AnchorError("Ed25519 record is missing public_key")
        public_key = Ed25519PublicKey.from_public_bytes(b64url_decode(public_key_value))
        try:
            public_key.verify(b64url_decode(signature), canonical_bytes(payload))
        except InvalidSignature as exc:
            raise AnchorError("Invalid Ed25519 signature") from exc
        return

    if algorithm == "hmac-sha256":
        if hmac_secret is None:
            raise AnchorError("HMAC verification requires --hmac-secret or --hmac-secret-file")
        expected = hmac.new(hmac_secret, canonical_bytes(payload), hashlib.sha256).digest()
        if not hmac.compare_digest(b64url_decode(signature), expected):
            raise AnchorError("Invalid HMAC signature")
        return

    raise AnchorError(f"Unsupported signature algorithm: {algorithm!r}")
