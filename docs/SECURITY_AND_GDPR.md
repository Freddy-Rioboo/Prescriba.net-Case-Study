# Security, Cryptography & GDPR Art. 9 Architecture (EN / ES)

## 1. Field-Level Encryption at Rest (`AES-256-GCM`)
- Implemented in `app/security/encryption.py` via custom SQLAlchemy `TypeDecorator` classes (`EncryptedString`, `EncryptedJSON`).
- Token format: `<kid>:<base64(12B_nonce)>:<base64(ciphertext)>:<base64(16B_tag)>`.
- **Additional Authenticated Data (AAD):** Every column binds its ciphertext to `TableName.column_name`, preventing cross-column ciphertext swapping.
- **Zero-Downtime Key Rotation:** `KeyManager` loads multiple key versions (`v1:...;v2:...`), encrypting new writes with `ACTIVE_KEY_ID` while transparently decrypting historical rows.

## 2. Searchable Encrypted PII (`HMAC-SHA256` Blind Index)
- Patient national IDs (`patient_dni`) are stored encrypted with AES-256-GCM, while an automatic SQLAlchemy `before_insert`/`before_update` listener computes `dni_bhash = HMAC-SHA256(pepper, normalized_dni)`.
- Enables instant O(1) indexed SQL lookups without storing plaintext identifiers.

## 3. OWASP & Healthcare Hardening Controls
| Control ID | Threat Mitigated | Implementation |
| :--- | :--- | :--- |
| `[SEC-01]` | Stored XSS in clinical reports | `nh3.clean()` strict tag/attribute whitelist before persistence |
| `[SEC-02]` | Brute-force / token leakage | 12-char CSPRNG (`secrets`), stored as SHA-256 hash, 7d expiry, 5/min rate limit |
| `[SEC-04]` | Unencrypted ophthalmic data | 100% of `OptMedicalRecord` clinical columns migrated to `EncryptedString`/`EncryptedJSON` |
| `[SEC-06]` | Unattended clinic terminals | 12h max session + 30-min server-side idle timeout |
| `[SEC-07]` | Cross-specialty access | `@specialty_required(...)` RBAC decorator + assistant redaction |
| `[SEC-10/11]` | Malicious PDF upload / DoS | Binary `%PDF-` magic-bytes check + bounded `ThreadPoolExecutor` timeout |
| `[CRIT-02]` | Multitenant IDOR | Mandatory `require_patient_ownership(patient)` guard on all clinical routes |
