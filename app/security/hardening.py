"""Cross-cutting OWASP & Healthcare Security Hardening controls ([SEC-01] to [SEC-11]).

Implements:
  - `sanitize_clinical_html`: Rust-backed `nh3` whitelist HTML sanitizer against Stored XSS ([SEC-01]).
  - `generate_patient_token` / `hash_patient_token`: Cryptographic `secrets` tokens stored as SHA-256 ([SEC-02]).
  - `InMemoryRateLimiter` / `auth_rate_limiter`: Sliding-window IP rate limiter ([SEC-02], [SEC-08]).
  - `validate_pdf_magic_bytes` & `run_with_timeout`: Binary `%PDF-` signature + anti-DoS timeout ([SEC-10], [SEC-11]).
  - `user_has_specialty_access`, `specialty_required` & `require_patient_ownership`: RBAC + anti-IDOR ([SEC-07], [CRIT-02]).
"""
from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from functools import wraps
import hashlib
import secrets
import string
import threading
import time
import unicodedata
from typing import Any, Callable, Optional

import nh3
from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user

# ==============================================================================
# [SEC-01] Stored XSS Sanitization with `nh3`
# ==============================================================================

_ALLOWED_HTML_TAGS = {
    "p",
    "br",
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "span",
    "div",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
    "blockquote",
    "hr",
    "sub",
    "sup",
    "small",
}

_ALLOWED_ATTRIBUTES: dict[str, set[str]] = {
    "*": {"class", "align"},
    "td": {"colspan", "rowspan", "width"},
    "th": {"colspan", "rowspan", "width", "scope"},
    "table": {"width", "border", "cellpadding", "cellspacing"},
}


def sanitize_clinical_html(raw_html: Optional[str]) -> str:
    """Sanitize rich clinical HTML with a strict whitelist, stripping scripts and event handlers."""
    if not raw_html:
        return ""
    return nh3.clean(
        str(raw_html),
        tags=_ALLOWED_HTML_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        strip_comments=True,
    )


# ==============================================================================
# [SEC-02] Cryptographic Patient Portal Tokens (secrets + SHA-256)
# ==============================================================================

_TOKEN_ALPHABET = string.ascii_uppercase + string.digits


def generate_patient_token(length: int = 12) -> str:
    """Generate a CSPRNG alphanumeric token (>= 62 bits of entropy for length=12)."""
    return "".join(secrets.choice(_TOKEN_ALPHABET) for _ in range(length))


def hash_patient_token(raw_token: str) -> str:
    """Return the hex SHA-256 digest of a patient portal token for safe DB storage."""
    normalized = (raw_token or "").strip().upper()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


# ==============================================================================
# [SEC-02 / SEC-08] Sliding-Window In-Memory Rate Limiter
# ==============================================================================


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by scope + client IP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def is_allowed(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


auth_rate_limiter = InMemoryRateLimiter()


# ==============================================================================
# [SEC-10 / SEC-11] PDF Binary Signature & Timeout Anti-DoS
# ==============================================================================


def validate_pdf_magic_bytes(raw_bytes: bytes) -> bool:
    """Verify binary `%PDF-` header signature before invoking `pdfplumber`."""
    if not raw_bytes or len(raw_bytes) < 5:
        return False
    return raw_bytes[:5] == b"%PDF-"


def run_with_timeout(fn: Callable[..., Any], timeout_seconds: float, *args: Any, **kwargs: Any) -> Any:
    """Execute a CPU-bound parser in a bounded worker thread to prevent request DoS."""
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=timeout_seconds)
        except FuturesTimeoutError as exc:
            future.cancel()
            raise TimeoutError(f"Operation exceeded {timeout_seconds:.1f}s timeout") from exc


# ==============================================================================
# [SEC-07 / CRIT-02] Specialty RBAC & Multitenant Ownership Guard
# ==============================================================================

_SPECIALTY_ALIASES: dict[str, set[str]] = {
    "pediatrics": {"ped", "peds", "pediatrics", "pediatria"},
    "optometry": {"opt", "optometry", "optometria"},
    "perinatology": {"peri", "perinatology", "perinatologia", "gyn", "ginecobstetra", "obstetrics"},
}


def _normalize_label(raw: Optional[str]) -> str:
    if not raw:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(raw).strip())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.lower()


def resolve_canonical_specialty(raw: Optional[str]) -> str:
    norm = _normalize_label(raw)
    for canonical, aliases in _SPECIALTY_ALIASES.items():
        if norm in aliases or any(alias in norm for alias in aliases):
            return canonical
    return norm


def user_has_specialty_access(user: Any, required_specialty: str) -> bool:
    """Check whether `user` (Doctor, Admin, or linked Assistant) is authorized for a specialty."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_admin", False):
        return True

    target = resolve_canonical_specialty(required_specialty)
    role_val = getattr(getattr(user, "rol", None), "value", "")

    if role_val == "assistant":
        parent = getattr(user, "doctor", None)
        if parent is None:
            return False
        return user_has_specialty_access(parent, target)

    candidates = [
        getattr(user, "specialty", ""),
        getattr(getattr(user, "specialty_rel", None), "code", ""),
        getattr(getattr(user, "specialty_rel", None), "name", ""),
    ]
    return any(resolve_canonical_specialty(c) == target for c in candidates if c)


def specialty_required(*allowed_specialties: str) -> Callable:
    """Decorator enforcing strict Need-to-Know specialty isolation ([SEC-07])."""

    def decorator(view_fn: Callable) -> Callable:
        @wraps(view_fn)
        def wrapper(*args: Any, **kwargs: Any):
            wants_json = (
                request.path.startswith("/api/")
                or request.is_json
                or request.headers.get("Accept", "").startswith("application/json")
            )
            if not getattr(current_user, "is_authenticated", False):
                if wants_json:
                    return jsonify({"ok": False, "error": "authentication_required"}), 401
                return redirect(url_for("core.login", next=request.path))

            if not any(user_has_specialty_access(current_user, sp) for sp in allowed_specialties):
                if wants_json:
                    return jsonify({"ok": False, "error": "forbidden_specialty"}), 403
                flash("Acceso restringido: esta sección pertenece a otra especialidad clínica.", "warning")
                abort(403)
            return view_fn(*args, **kwargs)

        return wrapper

    return decorator


def resolve_owner_doctor_id(user: Any) -> Optional[int]:
    """Return the owning doctor_id for either a Doctor or a linked Assistant."""
    if not user or not getattr(user, "is_authenticated", False):
        return None
    role_val = getattr(getattr(user, "rol", None), "value", "")
    if role_val == "assistant":
        return getattr(user, "doctor_id", None)
    return getattr(user, "id", None)


def require_patient_ownership(patient: Any, user: Any | None = None) -> None:
    """Prevent cross-tenant IDOR access ([CRIT-02]) by enforcing `patient.doctor_id` match."""
    actor = user if user is not None else current_user
    if getattr(actor, "is_admin", False):
        return
    owner_id = resolve_owner_doctor_id(actor)
    if patient is None or owner_id is None or patient.doctor_id != owner_id:
        abort(403)
