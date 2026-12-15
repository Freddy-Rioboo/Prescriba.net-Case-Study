# ADR-001: Application Factory & Symmetric Clinical Blueprints

- **Status:** Accepted
- **Context:** Prescriba's original MVP grew into a 21k-line monolithic `app.py` with global app instantiation and silent `try...except Exception: pass` blueprint registration.
- **Decision:** Adopt Flask's Application Factory (`create_app(config_name)`), decoupled `app/extensions.py`, explicit fail-fast blueprint registration, and symmetric clinical packages (`pediatria`, `optometry`, `ginecobstetra`).
- **Consequences:** Enables isolated `pytest` runs with in-memory SQLite, clear domain boundaries, and zero silent startup failures.
