# AI-Orchestrated Engineering & Human-in-the-Loop Methodology (EN / ES)

## English — How This Platform Was Audited, Refactored & Hardened with AI Workflows

**Prescriba** began as a fast-moving production monolith built to serve real physicians. Rather than letting technical debt accumulate — or blindly accepting AI-generated code — I engineered a **structured, multi-stage Human-in-the-Loop AI Orchestration Pipeline**:

```mermaid
flowchart LR
    A["1. Multi-Stage Technical\n& Clinical Audit"] --> B["2. Risk & IP Matrix\n(Red / Yellow / Green)"]
    B --> C["3. Modular Specification\n(Factory + Blueprints + Ports)"]
    C --> D["4. Isolated Implementation\n(Zero-Risk Sandbox Branch)"]
    D --> E["5. Deterministic Verification\n(pytest + verify_zero_leak.py)"]
    E --> F["6. CI/CD & Live Demo\n(demo.prescriba.net)"]
```

### Key Engineering Outcomes Demonstrated in This Repository
1. **Performance Engineering (107s → <50ms):** Identified and eliminated synchronous per-cell DB audit writes inside SQLAlchemy `TypeDecorator` decryption, keeping full AES-256-GCM protection while decrypting 1,000 mixed rows in under 50 ms.
2. **Clinical Accuracy Remediation Across 3 Specialties:**
   - *Pediatrics:* Replaced `"0 meses"` neonatal display with exact days of life, implemented AAP corrected age for preterm infants ($\le 37$ weeks), WHO LMS continuous percentiles, and pharmacological **Dose Ceiling** safety limits.
   - *Optometry:* Encrypted all ophthalmic records at rest (`AES-256-GCM`), enforced `0.25 D` step validation, positive `ADD [+0.50, +4.00]`, glaucoma IOP alerts ($\ge 22\text{ mmHg}$), and separated the Optical Prescription PDF from sensitive clinical history.
   - *Perinatology:* Removed dangerous PDF parser cross-mappings (`CLAV` vs `atrium_mm`), fixed ophthalmic artery velocity averaging `(OD+OI)/2`, enforced strict monotonicity on reference tables via `pytest`, and added linear gestational-day interpolation (`24+6`).
3. **Deterministic Verification Gates:** Every AI-assisted change is constrained by automated tests (`pytest`), a custom hygiene/IP gate (`scripts/verify_zero_leak.py`), and GitHub Actions CI.

---

## Español — Cómo se Auditó, Refactorizó y Blindó Prescriba con Orquestación IA

**Prescriba** nació como una plataforma clínica real en producción. Para escalar su calidad al estándar europeo de ingeniería de software sanitario sin perder velocidad, diseñé un flujo de **Orquestación IA con control humano (*Human-in-the-Loop*)**:

1. **Auditoría Estructurada Multi-Etapa:** Evaluación separada de arquitectura, seguridad/RGPD Art. 9, precisión clínica por especialidad (Perinatología, Pediatría, Optometría) y despliegue.
2. **Separación Clean-Room (Propiedad Intelectual):** Clasificación estricta de qué pertenece al negocio privado (tarifas, pasarelas de pago, prompts internos, historial real) vs. qué demuestra el nivel técnico en un escaparate público mediante **Ports & Adapters**.
3. **Puertas Deterministas de Calidad:** Ningún código se publica sin superar la batería `pytest` (criptografía, RBAC anti-IDOR, XSS `nh3`, monotonicidad matemática y generación PDF) y el escáner automatizado `scripts/verify_zero_leak.py` en CI.
