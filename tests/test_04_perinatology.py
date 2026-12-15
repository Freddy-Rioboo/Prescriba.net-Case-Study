"""Perinatology clinical & parser tests (Audit 3): monotonicity, 24+6 interpolation, safe PDF parser."""
from __future__ import annotations

import pytest

from app.ginecobstetra.percentile import (
    evaluate_perinatology_study,
    interpolate_efw_bands,
    parse_ga_weeks_days,
)
from app.ginecobstetra.routes import build_sample_ultrasound_pdf_bytes
from app.ginecobstetra.synthetic_pdf_parser import parse_ultrasound_pdf
from app.ginecobstetra.tables import DUCTUS_VENOSO_PI_P95, HADLOCK_EFW_GRAMS, UMBILICAL_PI_P95


def test_tables_strict_monotonicity():
    """[PERI-P04] Ensure P3 < P5 < P10 < P50 < P90 < P95 < P97 for every gestational week."""
    for week, bands in HADLOCK_EFW_GRAMS.items():
        for i in range(len(bands) - 1):
            assert bands[i] < bands[i + 1], f"Non-monotonic EFW bands at week {week}"

    # Ductus Venosus P95 must decrease monotonically through week 40 (no week 39-40 spike)
    dv_weeks = sorted(DUCTUS_VENOSO_PI_P95.keys())
    for i in range(len(dv_weeks) - 1):
        assert DUCTUS_VENOSO_PI_P95[dv_weeks[i]] >= DUCTUS_VENOSO_PI_P95[dv_weeks[i + 1]]

    ua_weeks = sorted(UMBILICAL_PI_P95.keys())
    for i in range(len(ua_weeks) - 1):
        assert UMBILICAL_PI_P95[ua_weeks[i]] >= UMBILICAL_PI_P95[ua_weeks[i + 1]]


def test_gestational_day_linear_interpolation():
    """[PERI-P05] Week 24+6 must interpolate strictly between week 24+0 and week 25+0."""
    assert parse_ga_weeks_days("24+6") == (24, 6)
    b24 = interpolate_efw_bands(24, 0)
    b24_6 = interpolate_efw_bands(24, 6)
    b25 = interpolate_efw_bands(25, 0)
    assert b24[3] < b24_6[3] < b25[3]

    ev = evaluate_perinatology_study(gestational_age_raw="24+6", efw_g=765.0, ductus_venosus_pi=0.95)
    assert ev["ga_decimal"] == 24.86
    assert any(a["code"] == "DV_PI_HIGH" for a in ev["alerts"])


def test_safe_ultrasound_pdf_parser_remediations():
    """[PERI-P01 / PERI-P02 / PERI-P03] CLAV != atrium_mm, cm->mm conversion, ophthalmic mean (OD+OI)/2."""
    sample_pdf = build_sample_ultrasound_pdf_bytes()
    parsed = parse_ultrasound_pdf(sample_pdf)
    f = parsed["fields"]

    assert f["gestational_age_raw"] == "28+4"
    assert f["fl_mm"] == 54.0  # 5.4 cm converted to 54.0 mm
    assert f["clavicle_mm"] == 29.5
    assert f["atrium_mm"] == 6.8  # CLAV did NOT contaminate atrium_mm!
    assert f["ophthalmic_mean_vps"] == 33.0  # mean(32.0, 34.0) == 33.0, NOT sum 66.0!

    with pytest.raises(ValueError):
        parse_ultrasound_pdf(b"NOT A REAL PDF FILE")


def test_perinatology_pdf_endpoint(client):
    client.post("/demo-login/perinatology", follow_redirects=True)
    resp = client.get("/ginecobstetra/study/1/pdf")
    assert resp.status_code == 200
    assert resp.data.startswith(b"%PDF-")
