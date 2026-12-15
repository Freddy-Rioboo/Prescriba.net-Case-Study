"""Security, Cryptography (AES-256-GCM + Key Rotation + Blind Index), OWASP & RBAC tests."""
from __future__ import annotations

import os
import time

from sqlalchemy import text

from app.config import ProductionConfig
from app.extensions import db
from app.models import Patients
from app.security.encryption import (
    EncryptedString,
    compute_dni_blind_index,
    envelope_decrypt,
    envelope_encrypt,
    refresh_encryption_flags,
)
from app.security.hardening import (
    auth_rate_limiter,
    generate_patient_token,
    hash_patient_token,
    sanitize_clinical_html,
    validate_pdf_magic_bytes,
)


def test_aes_256_gcm_benchmark_under_80ms_for_1000_cells():
    """Decrypting 1,000 mixed cells (500 AES-GCM + 500 legacy plaintext) must run in < 80 ms."""
    enc = EncryptedString(aad_context="Benchmark.diagnosis")
    cipher_rows = [enc.process_bind_param(f"Diagnóstico #{i}", None) for i in range(500)]
    plain_rows = [f"Legacy plaintext row #{i}" for i in range(500)]
    dataset = cipher_rows + plain_rows

    t0 = time.perf_counter()
    decoded = [enc.process_result_value(v, None) for v in dataset]
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert decoded[0] == "Diagnóstico #0"
    assert decoded[-1] == "Legacy plaintext row #499"
    assert elapsed_ms < 80.0


def test_key_rotation_v1_to_v2_transparent_decryption():
    """Rows encrypted with v1 remain decryptable after rotating ACTIVE_KEY_ID to v2."""
    os.environ["ACTIVE_KEY_ID"] = "v1"
    refresh_encryption_flags()
    token_v1 = envelope_encrypt("Dato clínico v1", aad_context="Test.col")
    assert token_v1.startswith("v1:")

    os.environ["ACTIVE_KEY_ID"] = "v2"
    refresh_encryption_flags()
    token_v2 = envelope_encrypt("Dato clínico v2", aad_context="Test.col")
    assert token_v2.startswith("v2:")

    assert envelope_decrypt(token_v1, aad_context="Test.col") == "Dato clínico v1"
    assert envelope_decrypt(token_v2, aad_context="Test.col") == "Dato clínico v2"


def test_patient_pii_encrypted_on_disk_and_blind_index_synced(app_instance):
    """Verify SQLite stores ciphertext (not plaintext) and keeps `dni_bhash` synchronized."""
    with app_instance.app_context():
        pat = Patients.query.filter_by(name="Mateo").first()
        assert pat is not None
        assert pat.patient_dni == "PED-1001"
        assert pat.dni_bhash == compute_dni_blind_index("PED-1001")

        raw_val = db.session.execute(
            text("SELECT patient_dni FROM patients WHERE id = :pid"),
            {"pid": pat.id},
        ).scalar_one()
        assert raw_val != "PED-1001"
        assert raw_val.startswith("v2:")


def test_nh3_strips_stored_xss_vectors():
    """[SEC-01] `sanitize_clinical_html` removes scripts, iframes, and event handlers."""
    payload = '<p>Normal <strong>text</strong></p><script>alert(1)</script><img src=x onerror="fetch(1)">'
    cleaned = sanitize_clinical_html(payload)
    assert "<script>" not in cleaned
    assert "onerror" not in cleaned
    assert "<strong>text</strong>" in cleaned


def test_pdf_magic_bytes_and_cryptographic_tokens():
    """[SEC-02 / SEC-11] Verify CSPRNG tokens, SHA-256 hashing, and `%PDF-` signature checks."""
    tok = generate_patient_token(12)
    assert len(tok) == 12
    assert len(hash_patient_token(tok)) == 64
    assert validate_pdf_magic_bytes(b"%PDF-1.7\n...") is True
    assert validate_pdf_magic_bytes(b"#!/bin/sh\nrm -rf /") is False


def test_rate_limiter_enforces_window():
    auth_rate_limiter.reset()
    for _ in range(3):
        allowed, _ = auth_rate_limiter.is_allowed("test:127.0.0.1", limit=3, window_seconds=60)
        assert allowed is True
    allowed, retry_after = auth_rate_limiter.is_allowed("test:127.0.0.1", limit=3, window_seconds=60)
    assert allowed is False
    assert retry_after >= 1


def test_rbac_specialty_isolation_and_anti_idor(client):
    """[SEC-07 / CRIT-02] Optometrist cannot access Pediatrics or Perinatology routes."""
    resp = client.post("/demo-login/optometry", follow_redirects=True)
    assert resp.status_code == 200

    assert client.get("/optometry/").status_code == 200
    assert client.get("/pediatria/").status_code == 403
    assert client.get("/ginecobstetra/").status_code == 403


def test_production_config_forbids_silent_sqlite_fallback(monkeypatch):
    """[ALTA-07] ProductionConfig must raise if DATABASE_URL is missing."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    try:
        ProductionConfig.resolve_database_uri()
        assert False, "Expected RuntimeError when DATABASE_URL is unset"
    except RuntimeError as exc:
        assert "DATABASE_URL" in str(exc)
