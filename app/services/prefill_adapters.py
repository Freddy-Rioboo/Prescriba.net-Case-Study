"""Prefill adapters routing Waiting Room entries into the matching specialty form."""
from __future__ import annotations

from flask import url_for


def resolve_consultation_redirect(consultation_type: str, patient_id: int) -> str:
    """Resolve destination URL for a waiting-room consultation type."""
    mapping = {
        "ped_control": ("pediatria.new_consultation", {"patient_id": patient_id}),
        "ped_triage": ("pediatria.new_consultation", {"patient_id": patient_id, "mode": "triage"}),
        "opt_consult": ("optometry.new_consultation", {"patient_id": patient_id}),
        "opt_work_order": ("optometry.new_work_order", {"patient_id": patient_id}),
        "peri_t1": ("ginecobstetra.new_study", {"patient_id": patient_id, "trimester": "T1"}),
        "peri_t2": ("ginecobstetra.new_study", {"patient_id": patient_id, "trimester": "T2"}),
        "peri_t3": ("ginecobstetra.new_study", {"patient_id": patient_id, "trimester": "T3"}),
    }
    endpoint, kwargs = mapping.get(consultation_type, ("pediatria.new_consultation", {"patient_id": patient_id}))
    return url_for(endpoint, **kwargs)
