# ADR-002: Field-Level AES-256-GCM Encryption & HMAC-SHA256 Blind Index

- **Status:** Accepted
- **Context:** Clinical health data falls under GDPR Art. 9 special categories. Disk encryption alone does not protect against leaked SQL dumps or application-level exfiltration.
- **Decision:** Encrypt all PII and clinical text columns transparently via SQLAlchemy `TypeDecorator` using AES-256-GCM with per-column AAD and versioned key rotation (`v1` -> `v2`), paired with `HMAC-SHA256` Blind Indexes for exact DNI lookups.
- **Consequences:** Full cryptographic confidentiality at rest with <50 ms decryption overhead per 1,000 rows and O(1) indexed identifier search.
