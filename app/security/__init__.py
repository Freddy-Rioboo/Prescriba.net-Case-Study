"""Security & GDPR Art. 9 compliance layer for Prescriba Case Study."""
from .encryption import (
    EncryptedJSON,
    EncryptedString,
    KeyManager,
    compute_dni_blind_index,
    envelope_decrypt,
    envelope_encrypt,
    normalize_dni_for_index,
    refresh_encryption_flags,
)
from .hardening import (
    InMemoryRateLimiter,
    auth_rate_limiter,
    generate_patient_token,
    hash_patient_token,
    require_patient_ownership,
    run_with_timeout,
    sanitize_clinical_html,
    specialty_required,
    user_has_specialty_access,
    validate_pdf_magic_bytes,
)
from .redaction import redact_patient_for_role

__all__ = [
    "EncryptedString",
    "EncryptedJSON",
    "KeyManager",
    "compute_dni_blind_index",
    "envelope_decrypt",
    "envelope_encrypt",
    "normalize_dni_for_index",
    "refresh_encryption_flags",
    "InMemoryRateLimiter",
    "auth_rate_limiter",
    "generate_patient_token",
    "hash_patient_token",
    "require_patient_ownership",
    "run_with_timeout",
    "sanitize_clinical_html",
    "specialty_required",
    "user_has_specialty_access",
    "validate_pdf_magic_bytes",
    "redact_patient_for_role",
]
