"""Registry mapping canonical specialty codes (PED, OPT, PERI) to consultation types."""
from __future__ import annotations

_REGISTRY: dict[str, list[dict[str, str]]] = {
    "PED": [
        {"key": "ped_control", "label": "Control Pediátrico & Antropometría OMS"},
        {"key": "ped_triage", "label": "Consulta Rápida / Triaje Pediátrico"},
    ],
    "OPT": [
        {"key": "opt_consult", "label": "Consulta Optométrica & Refracción"},
        {"key": "opt_work_order", "label": "Orden de Trabajo (Taller Óptico)"},
    ],
    "PERI": [
        {"key": "peri_t1", "label": "Perinatología · 1er Trimestre (T1)"},
        {"key": "peri_t2", "label": "Perinatología · 2do Trimestre (T2)"},
        {"key": "peri_t3", "label": "Perinatología · 3er Trimestre (T3)"},
    ],
}


def get_consultation_types(specialty_code: str) -> list[dict[str, str]]:
    code = (specialty_code or "PED").strip().upper()
    return list(_REGISTRY.get(code, _REGISTRY["PED"]))
