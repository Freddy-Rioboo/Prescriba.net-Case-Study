"""Data minimization and role-based redaction helpers (GDPR Art. 5.1.c)."""
from __future__ import annotations

from typing import Any


def redact_patient_for_role(patient: Any, role_value: str) -> dict[str, Any]:
    """Return a role-scoped patient dictionary, hiding sensitive clinical/ID fields from assistants."""
    base = {
        "id": patient.id,
        "full_name": f"{patient.name} {patient.last_name}".strip(),
        "age": patient.age or "",
        "gender": patient.gender or "",
    }
    if role_value == "assistant":
        return base

    base.update(
        {
            "patient_dni": patient.patient_dni or "",
            "phone": patient.phone or "",
            "email": patient.email or "",
            "birth_date": patient.birth_date.isoformat() if patient.birth_date else "",
        }
    )
    return base
