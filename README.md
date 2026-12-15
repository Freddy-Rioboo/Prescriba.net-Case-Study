# Prescriba · Clinical Practice Management Platform (Public Case Study & Live Sandbox)

[![CI](https://github.com/Freddy-Rioboo/Prescriba.net-Case-Study/actions/workflows/ci.yml/badge.svg)](https://github.com/Freddy-Rioboo/Prescriba.net-Case-Study/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Flask 3.1](https://img.shields.io/badge/Flask-3.1-000000?logo=flask)
![SQLAlchemy 2.0](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![AES-256-GCM](https://img.shields.io/badge/Encryption-AES--256--GCM-16a34a)
![GDPR Art. 9](https://img.shields.io/badge/Privacy-GDPR%20Art.%209%20Design-0077B6)

> **EN:** Public architecture showcase & runnable sandbox of **[Prescriba.net](https://www.prescriba.net/)** — a multi-specialty clinical EHR platform built in Python/Flask serving Pediatrics, Optometry, and Perinatology. Engineered with **field-level AES-256-GCM encryption**, **HMAC-SHA256 Blind Indexes**, **Ports & Adapters** clean-room isolation, and **AI-Orchestrated Human-in-the-Loop Engineering**.
>
> **ES:** Caso de estudio público y sandbox ejecutable de **[Prescriba.net](https://www.prescriba.net/)** — plataforma clínica multi-especialidad en Python/Flask para Pediatría, Optometría y Perinatología. Construida con **cifrado a nivel de campo AES-256-GCM**, **Blind Index HMAC-SHA256**, desacoplamiento **Ports & Adapters** y **Desarrollo Orquestado con IA (Human-in-the-Loop)**.

---

## Live Demo & Zero-Config Quickstart / Demo en Vivo y Arranque en 60 Segundos

### Option A — Live Subdomain (No Installation Required)
- **URL:** `https://demo.prescriba.net` *(deployed directly from this repository on an isolated ephemeral SQLite container with automatic 4-hour reset)*
- **1-Click Recruiter Login:** Enter immediately as **Pediatrician**, **Optometrist**, **Perinatologist**, **Clinical Assistant**, or **Patient Portal**.

### Option B — Run Locally in 3 Commands (Zero External DB or Secrets Needed)

```bash
git clone https://github.com/Freddy-Rioboo/Prescriba.net-Case-Study.git
cd Prescriba.net-Case-Study
python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
python wsgi.py
```

Open `http://127.0.0.1:5000` — SQLite WAL (`instance/demo_sandbox.db`) initializes and seeds 100% synthetic clinical data automatically on first boot.

### Default Sandbox Credentials / Credenciales Demo

| Role / Rol | Email | Password | Highlights / Qué Probar |
| :--- | :--- | :--- | :--- |
| **Pediatrics (PED)** | `dra.martin@demo.prescriba.net` | `PrescribaDemo2026!` | Neonatal age in days (`14 días`), AAP prematurity, WHO LMS 5-curve charts, Dose Ceiling calculator + Rx PDF |
| **Optometry (OPT)** | `dr.mendoza@demo.prescriba.net` | `PrescribaDemo2026!` | 0.25 D RX validation, positive ADD `[+0.50, +4.00]`, IOP glaucoma alert (`24 mmHg`), transposition, Work Orders & Private Glasses PDF |
| **Perinatology (PERI)** | `dra.vega@demo.prescriba.net` | `PrescribaDemo2026!` | Linear GA interpolation (`24+6`), cited monotonic tables, **1-Click Live Ultrasound PDF Parser**, Perinatal Report PDF |
| **Clinical Assistant** | `asistente@demo.prescriba.net` | `PrescribaDemo2026!` | Waiting Room queue + role-based PII redaction (blocked from clinical records) |
| **Patient Portal** | Name: `Lucas` · Code: `PRESDEMO2026` | *(Token SHA-256)* | Expiring CSPRNG token, 5/min rate limit, 15-min idle timeout & Simulated Email Outbox |

---

## Production vs. Public Case Study (Clean-Room IP Protection)

| Subsystem | Production (`www.prescriba.net`) | Public Case Study (`demo.prescriba.net`) |
| :--- | :--- | :--- |
| **Database** | Managed PostgreSQL (Render) + Alembic | Ephemeral local **SQLite WAL** + automatic 4h reset |
| **WSGI Concurrency** | Gunicorn multi-worker (`-w 2..4 --threads 4`) | Gunicorn `-w 1 -k gthread --threads 4 --preload` (safe for SQLite WAL & single scheduler) |
| **Field Encryption** | AES-256-GCM + AAD + KMS/Env Key Rotation | **100% Real AES-256-GCM + Blind Index** with public demo-only keys |
| **Object Storage** | `Cloudflare R2` (`boto3` pre-signed URLs) | `StoragePort` → `LocalSandboxStorage` (in-memory) |
| **Email / Notifications** | Transactional SMTP | `MailPort` → `SandboxOutboxAdapter` (inspectable in browser) |
| **Billing & Commercial Logic** | PayPal & proprietary plan pricing | **Excluded 100%** (Clean-Room IP separation) |
| **Patient Data** | Real GDPR Art. 9 clinical records | **100% Synthetic fictional patients** |

---

## Documentation Index / Índice de Documentación (EN & ES)

- **AI-Orchestrated Engineering & Human-in-the-Loop Methodology:** [docs/AI_WORKFLOW_AND_ENGINEERING.md](docs/AI_WORKFLOW_AND_ENGINEERING.md)
- **System Architecture (English):** [docs/ARCHITECTURE.en.md](docs/ARCHITECTURE.en.md)
- **Arquitectura del Sistema (Español):** [docs/ARCHITECTURE.es.md](docs/ARCHITECTURE.es.md)
- **Security, AES-256-GCM & GDPR Art. 9 Design:** [docs/SECURITY_AND_GDPR.md](docs/SECURITY_AND_GDPR.md)
- **Deploy Guide for `demo.prescriba.net` (Render + Cloudflare):** [docs/DEPLOY_DEMO_SUBDOMAIN.md](docs/DEPLOY_DEMO_SUBDOMAIN.md)
- **Architecture Decision Records (ADRs):** [001 Factory & Blueprints](docs/adr/001-application-factory-and-blueprints.md) · [002 AES-GCM & Blind Index](docs/adr/002-field-level-aes-gcm-and-blind-index.md) · [003 Ephemeral SQLite Sandbox](docs/adr/003-ephemeral-sqlite-sandbox-architecture.md)

---

## Running Verification Gates / Ejecutar Pruebas y Auditoría Zero-Leak

```bash
# 1. Automated Zero-Leak & Hygiene Gate
python scripts/verify_zero_leak.py

# 2. Full Pytest Suite (Cryptography, RBAC, Pediatrics, Optometry, Perinatology, Sandbox Flows)
pytest -v
```

---

**Author / Autor:** Freddy Riobo — Python Backend & Full-Stack Developer | AI Workflows & Orchestrated Development (A Coruña, Spain)
