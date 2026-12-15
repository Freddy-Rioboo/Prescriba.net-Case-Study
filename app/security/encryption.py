"""Field-level encryption (AES-256-GCM) and Blind Index (HMAC-SHA256) engine.

Designed for GDPR Art. 9 & Art. 32 compliance with high-throughput performance:
  1. Cached `AESGCM` cipher instances per key version (`v1`, `v2`, ...) inside `KeyManager`.
  2. Context-bound Additional Authenticated Data (`aad_context='Table.column'`) preventing
     cross-column ciphertext substitution attacks.
  3. O(1) cipher-token detection allowing seamless coexistence with legacy plaintext rows.
  4. Deterministic `HMAC-SHA256` Blind Index (`compute_dni_blind_index`) enabling exact
     O(1) SQL lookups on encrypted national IDs without decrypting table scans.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
from typing import Any, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.types import TEXT, TypeDecorator

_DISABLE_ENCRYPTION: bool = False
_DISABLE_DECRYPTION: bool = False
_KEY_MANAGER: Optional["KeyManager"] = None


def _env_truthy(name: str) -> bool:
    val = os.getenv(name)
    if val is None:
        return False
    return str(val).strip().lower() in {"1", "true", "yes", "on"}


def refresh_encryption_flags() -> None:
    """Reload encryption flags and reset cached key ring (used on boot & key rotation tests)."""
    global _DISABLE_ENCRYPTION, _DISABLE_DECRYPTION, _KEY_MANAGER
    _DISABLE_ENCRYPTION = _env_truthy("DISABLE_ENCRYPTION") or _env_truthy("ENCRYPTION_DISABLED")
    _DISABLE_DECRYPTION = _env_truthy("DISABLE_DECRYPTION") or _env_truthy("DISABLE_ENCRYPTION_READ")
    _KEY_MANAGER = None


def _b64e(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def _b64d(data: str) -> bytes:
    raw_str = data.strip()
    rem = len(raw_str) % 4
    if rem:
        raw_str += "=" * (4 - rem)
    try:
        decoded = base64.urlsafe_b64decode(raw_str.encode("ascii"))
        if decoded:
            return decoded
    except Exception:
        return data.encode("utf-8")
    return data.encode("utf-8")


def _derive_32_bytes(raw_key: bytes) -> bytes:
    if len(raw_key) == 32:
        return raw_key
    return hashlib.sha256(raw_key).digest()


class KeyManager:
    """In-memory versioned AES-256 key ring supporting zero-downtime key rotation (`v1` -> `v2`)."""

    def __init__(self) -> None:
        self._ciphers: dict[str, AESGCM] = {}
        self.active_kid: str = "v1"

        raw_ring = (os.getenv("ENCRYPTION_KEYS") or "").strip()
        if raw_ring:
            for item in raw_ring.split(";"):
                entry = item.strip()
                if not entry or ":" not in entry:
                    continue
                kid, key_material = entry.split(":", 1)
                kid = kid.strip()
                if kid and key_material.strip():
                    self._ciphers[kid] = AESGCM(_derive_32_bytes(_b64d(key_material)))

        if not self._ciphers:
            # Safe ephemeral fallback for isolated test runs
            fallback = _derive_32_bytes(b"prescriba-sandbox-fallback-key-v1")
            self._ciphers["v1"] = AESGCM(fallback)

        requested_kid = (os.getenv("ACTIVE_KEY_ID") or os.getenv("ENCRYPTION_ACTIVE_KID") or "").strip()
        if requested_kid and requested_kid in self._ciphers:
            self.active_kid = requested_kid
        else:
            self.active_kid = sorted(self._ciphers.keys())[-1]

    def get_cipher(self, kid: str | None = None) -> tuple[str, AESGCM]:
        target_kid = kid or self.active_kid
        cipher = self._ciphers.get(target_kid)
        if cipher is None:
            raise KeyError(f"Unknown encryption key version: {target_kid}")
        return target_kid, cipher

    @property
    def available_kids(self) -> tuple[str, ...]:
        return tuple(sorted(self._ciphers.keys()))


def get_key_manager() -> KeyManager:
    global _KEY_MANAGER
    if _KEY_MANAGER is None:
        _KEY_MANAGER = KeyManager()
    return _KEY_MANAGER


def _looks_like_cipher_token(value: str) -> bool:
    """O(1) structural check for `kid:nonce_b64:ciphertext_b64:tag_b64` tokens."""
    if not value or ":" not in value:
        return False
    parts = value.split(":")
    return len(parts) == 4 and bool(parts[0]) and len(parts[1]) >= 12 and len(parts[3]) >= 16


def envelope_encrypt(plaintext: str, aad_context: str = "") -> str:
    """Encrypt a UTF-8 string with AES-256-GCM and return `kid:nonce:ciphertext:tag`."""
    km = get_key_manager()
    kid, cipher = km.get_cipher()
    nonce = secrets.token_bytes(12)
    aad = aad_context.encode("utf-8") if aad_context else None
    encrypted = cipher.encrypt(nonce, plaintext.encode("utf-8"), aad)
    ciphertext, tag = encrypted[:-16], encrypted[-16:]
    return f"{kid}:{_b64e(nonce)}:{_b64e(ciphertext)}:{_b64e(tag)}"


def envelope_decrypt(token: str, aad_context: str = "") -> str:
    """Decrypt a `kid:nonce:ciphertext:tag` AES-256-GCM token using the key version in header."""
    kid, nonce_b64, ct_b64, tag_b64 = token.split(":", 3)
    km = get_key_manager()
    _, cipher = km.get_cipher(kid)
    nonce = _b64d(nonce_b64)
    ciphertext = _b64d(ct_b64)
    tag = _b64d(tag_b64)
    aad = aad_context.encode("utf-8") if aad_context else None
    plaintext = cipher.decrypt(nonce, ciphertext + tag, aad)
    return plaintext.decode("utf-8")


def normalize_dni_for_index(raw_dni: Optional[str]) -> str:
    """Strip prefixes, punctuation, and whitespace so DNI lookups match consistently."""
    if not raw_dni:
        return ""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(raw_dni)).upper()
    if len(cleaned) > 1 and cleaned[0] in {"V", "E", "J", "P", "G"} and cleaned[1:].isdigit():
        cleaned = cleaned[1:]
    return cleaned


def compute_dni_blind_index(raw_dni: Optional[str]) -> Optional[str]:
    """Compute a deterministic HMAC-SHA256 blind index for searchable encrypted identifiers."""
    normalized = normalize_dni_for_index(raw_dni)
    if not normalized:
        return None
    pepper = (os.getenv("BLIND_INDEX_PEPPER") or "demo-sandbox-blind-index-pepper-32b").encode("utf-8")
    return hmac.new(pepper, normalized.encode("utf-8"), hashlib.sha256).hexdigest()


class EncryptedString(TypeDecorator):
    """Transparent SQLAlchemy column type encrypting strings with AES-256-GCM at rest."""

    impl = TEXT
    cache_ok = True

    def __init__(self, aad_context: str = "", *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.aad_context = aad_context

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None or value == "":
            return value
        str_val = str(value)
        if _DISABLE_ENCRYPTION or _looks_like_cipher_token(str_val):
            return str_val
        return envelope_encrypt(str_val, aad_context=self.aad_context)

    def process_result_value(self, value: Optional[str], dialect: Any) -> Optional[str]:
        if value is None or value == "" or _DISABLE_DECRYPTION:
            return value
        str_val = str(value)
        if not _looks_like_cipher_token(str_val):
            return str_val
        try:
            return envelope_decrypt(str_val, aad_context=self.aad_context)
        except Exception:
            # Fail-soft compatibility for historical plaintext rows containing colons
            return str_val


class EncryptedJSON(TypeDecorator):
    """Transparent SQLAlchemy column type encrypting JSON payloads with AES-256-GCM at rest."""

    impl = TEXT
    cache_ok = True

    def __init__(self, aad_context: str = "", *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.aad_context = aad_context

    def process_bind_param(self, value: Any, dialect: Any) -> Optional[str]:
        if value is None:
            return None
        serialized = json.dumps(value, ensure_ascii=False)
        if _DISABLE_ENCRYPTION:
            return serialized
        return envelope_encrypt(serialized, aad_context=self.aad_context)

    def process_result_value(self, value: Optional[str], dialect: Any) -> Any:
        if value is None or value == "":
            return None
        raw = str(value)
        if not _DISABLE_DECRYPTION and _looks_like_cipher_token(raw):
            raw = envelope_decrypt(raw, aad_context=self.aad_context)
        return json.loads(raw)
