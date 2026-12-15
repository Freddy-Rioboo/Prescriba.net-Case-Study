# System Architecture — Prescriba Case Study (English)

## High-Level Modular Topology

```mermaid
flowchart TD
    Client["Browser / Recruiter / Tech Lead"] --> Proxy["Cloudflare / Render TLS Proxy"]
    Proxy --> WSGI["Gunicorn WSGI (-w 1 --threads 4 --preload)"]
    WSGI --> Factory["Flask Application Factory (create_app)"]
    Factory --> Security["Security Layer: ProxyFix · Talisman CSP · CSRF · RateLimiter · Idle Timeout"]
    Security --> Core["core_bp (Auth · 1-Click Demo · Dashboard · Patients)"]
    Security --> WR["waiting_room_bp (Queue · Specialty Prefill)"]
    Security --> PED["pediatria_bp (WHO LMS · Dose Ceiling · Rx PDF)"]
    Security --> OPT["optometry_bp (0.25D RX · IOP · Work Orders · Dual PDF)"]
    Security --> PERI["ginecobstetra_bp (Linear GA · Safe PDF Parser · Report PDF)"]
    Security --> PORTAL["patient_portal_bp (SHA-256 Expiring Tokens)"]
    Security --> REP["medical_report_bp (nh3 Anti-XSS Editor)"]

    Core & WR & PED & OPT & PERI & PORTAL & REP --> Crypto["AES-256-GCM + HMAC-SHA256 Blind Index"]
    Crypto --> DB[("SQLite WAL (Sandbox)\nPostgreSQL (Production)")]
    PERI & PED & OPT --> PDF["Shared ReportLab PDF Engine"]
    PORTAL --> Outbox["MailPort -> SandboxOutboxAdapter"]
```

## Key Architectural Patterns
- **Application Factory (`app/__init__.py`):** Eliminates global state, enables isolated `pytest` fixtures, and registers all Blueprints explicitly without silent exception swallowing.
- **Composite Flask-Login Identity:** `BaseUser.get_id()` emits `doctor:<id>` or `assistant:<id>`, preventing primary-key collisions between separate user tables.
- **Ports & Adapters (`app/adapters/`):** Decouples cloud object storage (`StoragePort`) and transactional email (`MailPort`) from clinical domain logic.
- **SQLite WAL Concurrency Tuning:** On every SQLite connection, SQLAlchemy executes `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL`, `PRAGMA busy_timeout=5000`, and `PRAGMA foreign_keys=ON`.
