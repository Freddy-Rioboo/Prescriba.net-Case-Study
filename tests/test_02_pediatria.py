"""Pediatrics clinical accuracy tests (Audit 4): neonatal days, AAP prematurity, WHO LMS, Dose Ceiling."""
from __future__ import annotations

from datetime import date

from app.pediatria.services import (
    build_oms_reference_curves,
    calculate_chronological_age,
    calculate_corrected_age,
    calculate_pediatric_bmi,
    calculate_safe_pediatric_dose,
    evaluate_anthropometry,
    parse_height_cm,
    parse_weight_kg,
)


def test_neonatal_days_and_aap_corrected_age():
    assert calculate_chronological_age(date(2026, 11, 1), date(2026, 11, 15)) == "14 días"
    assert calculate_chronological_age(date(2026, 11, 1), date(2026, 11, 2)) == "1 día"
    assert calculate_chronological_age(date(2025, 9, 1), date(2026, 11, 1)) == "1 año y 2 meses"
    assert calculate_corrected_age(date(2026, 8, 1), date(2026, 11, 1), "32 sem") == "1 mes"
    assert calculate_corrected_age(date(2026, 8, 1), date(2026, 11, 1), 39) == ""


def test_who_lms_percentiles_and_bmi():
    assert parse_weight_kg("3500 g") == 3.5
    assert parse_height_cm("0,88 m") == 88.0
    assert calculate_pediatric_bmi(12.15, 87.82) == 15.75

    ev = evaluate_anthropometry(
        weight_raw="9,65 kg",
        height_raw="75.75 cm",
        birth_date=date(2025, 11, 10),
        consultation_date=date(2026, 11, 10),
        gender="Masculino",
    )
    assert 47.0 <= ev["percentiles"]["weight_for_age"]["p"] <= 53.0
    curves = build_oms_reference_curves("weight_for_age", "Femenino")
    assert set(curves.keys()) == {"x", "P3", "P15", "P50", "P85", "P97"}


def test_dose_ceiling_prevents_overdose_in_heavy_patients():
    res = calculate_safe_pediatric_dose(
        weight_kg=80.0,
        dose_mg_kg=15.0,
        presentation_mg=100.0,
        presentation_ml=1.0,
        interval_hours=6,
        drug_code="paracetamol",
    )
    assert res["ceiling_applied"] is True
    assert res["safe_single_dose_mg"] <= 1000.0


def test_pediatrics_pdf_generation(client):
    client.post("/demo-login/pediatrics", follow_redirects=True)
    resp = client.get("/pediatria/record/1/pdf")
    assert resp.status_code == 200
    assert resp.data.startswith(b"%PDF-")
