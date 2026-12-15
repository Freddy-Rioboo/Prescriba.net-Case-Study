# Arquitectura del Sistema — Prescriba Case Study (Español)

## Topología Modular (Application Factory + Blueprints + Ports & Adapters)

La aplicación reemplaza el monolito inicial por una arquitectura modular simétrica donde cada especialidad clínica encapsula sus propios modelos, servicios matemáticos puros y rutas HTTP bajo un guardián RBAC (`@specialty_required`).

- **Núcleo (`app/__init__.py`, `app/core/`):** Patrón *Application Factory* (`create_app`), registro explícito de Blueprints, `ProxyFix` para despliegues tras Render/Cloudflare, endpoint `/health` y `/robots.txt` (`Disallow: /` en Sandbox).
- **Seguridad Transversal (`app/security/`):** Cifrado transparente en reposo **AES-256-GCM** con AAD por columna, rotación de claves `v1 → v2`, **Blind Index HMAC-SHA256** para búsquedas O(1) sobre DNI cifrado, sanitización HTML con `nh3` (`[SEC-01]`) y control de propiedad multitenant anti-IDOR (`require_patient_ownership`).
- **Módulos Clínicos:**
  - `app/pediatria/`: Edad neonatal en días, edad corregida AAP, motor OMS LMS (5 curvas) y calculadora posológica con *Dose Ceiling*.
  - `app/optometry/`: Cifrado integral `[SEC-04]`, validación en pasos de `0.25 D`, `ADD` positivo, alertas de PIO/glaucoma, órdenes de taller y separación de Receta Óptica vs. Informe Clínico.
  - `app/ginecobstetra/`: Tablas citadas estrictamente monótonas, interpolación lineal por días gestacionales (`24+6`) y parser de ecografías PDF seguro (`%PDF-`, timeout anti-DoS, sin cruces `CLAV`/`AORTA`).
- **Adaptadores Sandbox (`app/adapters/`):** `LocalSandboxStorage`, `SandboxOutboxAdapter` y `demo_reset.py` (auto-reset programado cada 4 horas con `APScheduler` bajo 1 solo worker multihilo).
