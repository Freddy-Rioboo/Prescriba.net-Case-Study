"""Perinatology percentile & alert engine with linear gestational-day interpolation ([PERI-P05])."""
from __future__ import annotations

import re
from typing import Any, Optional

from .tables import DUCTUS_VENOSO_PI_P95, HADLOCK_EFW_GRAMS, UMBILICAL_PI_P95

_GA_PATTERN = re.compile(r"^\s*(\d{1,2})\s*(?:\+\s*([0-6]))?\s*(?:sem|w|wk)?\s*$", re.IGNORECASE)
_BAND_LABELS = (3.0, 5.0, 10.0, 50.0, 90.0, 95.0, 97.0)


def parse_ga_weeks_days(raw_ga: str) -> tuple[int, int]:
    """Parse gestational age strings like `'24+6'` or `'32'` into `(weeks, days)`."""
    match = _GA_PATTERN.match(str(raw_ga or ""))
    if not match:
        raise ValueError(f"Edad gestacional inválida: '{raw_ga}'. Usa el formato '24+6' o '32'.")
    weeks = int(match.group(1))
    days = int(match.group(2)) if match.group(2) is not None else 0
    if not (6 <= weeks <= 42):
        raise ValueError(f"Semanas gestacionales fuera de rango fisiológico (6-42): {weeks}")
    return weeks, days


def interpolate_efw_bands(weeks: int, days: int) -> tuple[float, ...]:
    """Linearly interpolate Hadlock EFW reference bands across gestational days ([PERI-P05]).

    Formula: Ref(s, d) = Ref(s) + (d / 7.0) * (Ref(s + 1) - Ref(s))
    """
    clamped_w = max(20, min(40, weeks))
    base = HADLOCK_EFW_GRAMS[clamped_w]
    if days == 0 or clamped_w >= 40:
        return base
    nxt = HADLOCK_EFW_GRAMS[clamped_w + 1]
    frac = days / 7.0
    return tuple(round(b + frac * (n - b), 2) for b, n in zip(base, nxt))


def interpolate_scalar_table(table: dict[int, float], weeks: int, days: int) -> float:
    """Linearly interpolate a scalar Doppler P95 threshold across gestational days."""
    min_w, max_w = min(table.keys()), max(table.keys())
    w = max(min_w, min(max_w, weeks))
    v0 = table[w]
    if days == 0 or w >= max_w:
        return v0
    v1 = table[w + 1]
    return round(v0 + (days / 7.0) * (v1 - v0), 3)


def estimate_percentile_from_bands(value: float, bands: tuple[float, ...]) -> float:
    """Piecewise-linear percentile estimation bounded strictly in [1.0, 99.0]."""
    if value <= bands[0]:
        return 1.0
    if value >= bands[-1]:
        return 99.0
    for idx in range(len(bands) - 1):
        low_v, high_v = bands[idx], bands[idx + 1]
        if low_v <= value <= high_v:
            low_p, high_p = _BAND_LABELS[idx], _BAND_LABELS[idx + 1]
            span = max(high_v - low_v, 1e-6)
            return round(low_p + ((value - low_v) / span) * (high_p - low_p), 1)
    return 50.0


def evaluate_perinatology_study(
    *,
    gestational_age_raw: str,
    efw_g: Optional[float] = None,
    atrium_mm: Optional[float] = None,
    umbilical_pi: Optional[float] = None,
    ductus_venosus_pi: Optional[float] = None,
) -> dict[str, Any]:
    """Compute interpolated fetal percentiles and structured clinical safety alerts."""
    weeks, days = parse_ga_weeks_days(gestational_age_raw)
    result: dict[str, Any] = {
        "ga_weeks": weeks,
        "ga_days": days,
        "ga_decimal": round(weeks + (days / 7.0), 2),
        "alerts": [],
    }

    if efw_g is not None and weeks >= 20:
        bands = interpolate_efw_bands(weeks, days)
        pct = estimate_percentile_from_bands(float(efw_g), bands)
        result["efw"] = {
            "value_g": round(float(efw_g), 1),
            "percentile": pct,
            "p10_ref_g": bands[2],
            "p50_ref_g": bands[3],
            "p90_ref_g": bands[4],
        }
        if pct < 10.0:
            result["alerts"].append(
                {"level": "danger", "code": "IUGR_RISK", "message": f"Peso fetal estimado < P10 (P{pct}): vigilar RCIU."}
            )
        elif pct > 90.0:
            result["alerts"].append(
                {"level": "warning", "code": "LGA_RISK", "message": f"Peso fetal estimado > P90 (P{pct}): sospecha macrosomía."}
            )

    if atrium_mm is not None and float(atrium_mm) > 10.0:
        result["alerts"].append(
            {
                "level": "danger",
                "code": "VENTRICULOMEGALY",
                "message": f"Atrio ventricular cerebral > 10 mm ({atrium_mm:.1f} mm): descartar ventriculomegalia.",
            }
        )

    if umbilical_pi is not None and weeks >= 20:
        ua_p95 = interpolate_scalar_table(UMBILICAL_PI_P95, weeks, days)
        result["umbilical_pi"] = {"value": float(umbilical_pi), "p95_ref": ua_p95}
        if float(umbilical_pi) > ua_p95:
            result["alerts"].append(
                {
                    "level": "danger",
                    "code": "UA_PI_HIGH",
                    "message": f"IP Arteria Umbilical ({umbilical_pi:.2f}) > P95 ({ua_p95:.2f}).",
                }
            )

    if ductus_venosus_pi is not None and weeks >= 20:
        dv_p95 = interpolate_scalar_table(DUCTUS_VENOSO_PI_P95, weeks, days)
        result["ductus_venosus_pi"] = {"value": float(ductus_venosus_pi), "p95_ref": dv_p95}
        if float(ductus_venosus_pi) > dv_p95:
            result["alerts"].append(
                {
                    "level": "danger",
                    "code": "DV_PI_HIGH",
                    "message": f"IP Ductus Venoso ({ductus_venosus_pi:.2f}) > P95 ({dv_p95:.2f}): evaluar bienestar fetal.",
                }
            )

    return result
