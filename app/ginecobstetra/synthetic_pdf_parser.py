"""Safe Ultrasound PDF Ingestion Parser (Audit 3 Remediations Applied).

Security & Clinical Safety Guarantees:
  1. Validates binary `%PDF-` magic bytes ([SEC-11]) and executes under a strict timeout ([SEC-10]).
  2. Eliminates dangerous cross-mappings ([PERI-P01]):
       - `CLAV` (fetal clavicle) is parsed as `clavicle_mm`, NEVER mapped to cerebral `atrium_mm`.
       - Fetal `AORTA ASC/DES` is NEVER mapped to maternal ophthalmic arteries.
  3. Averages maternal ophthalmic artery velocities `(OD + OI) / 2` instead of summing ([PERI-P03]).
  4. Explicit unit conversion (`cm` -> `mm`) and transparent `warnings[]` whenever an ambiguous
     or out-of-range value is rejected (zero silent discards).
"""
from __future__ import annotations

import io
import re
from typing import Any

import pdfplumber

from ..security.hardening import run_with_timeout, validate_pdf_magic_bytes

_PATTERNS: dict[str, tuple[re.Pattern[str], str, tuple[float, float]]] = {
    "bpd_mm": (re.compile(r"\b(?:BPD|DBP)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (15.0, 115.0)),
    "hc_mm": (re.compile(r"\b(?:HC|CC)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (50.0, 400.0)),
    "ac_mm": (re.compile(r"\b(?:AC|CA)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (40.0, 420.0)),
    "fl_mm": (re.compile(r"\b(?:FL|LF|FEMUR)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (10.0, 90.0)),
    "clavicle_mm": (re.compile(r"\b(?:CLAV|CLAVICULA)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (10.0, 50.0)),
    "atrium_mm": (re.compile(r"\b(?:ATRIUM|ATRIO\s+VENTRICULAR|VP)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(cm|mm)?", re.I), "mm", (2.0, 30.0)),
    "efw_g": (re.compile(r"\b(?:EFW|PFE|PESO\s+FETAL)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*(kg|g|gr)?", re.I), "g", (100.0, 5500.0)),
    "umbilical_pi": (re.compile(r"\b(?:UA[\s-]*PI|IP\s*UMBILICAL)\s*[:=]?\s*(\d+(?:[.,]\d+)?)", re.I), "index", (0.3, 4.0)),
    "ductus_venosus_pi": (re.compile(r"\b(?:DV[\s-]*PI|IP\s*DUCTUS)\s*[:=]?\s*(\d+(?:[.,]\d+)?)", re.I), "index", (0.2, 2.5)),
}

_GA_RE = re.compile(r"\b(?:GA|EG|EDAD\s+GESTACIONAL)\s*[:=]?\s*(\d{1,2}\s*(?:\+\s*[0-6])?)", re.I)
_OPHTH_OD_RE = re.compile(r"\b(?:OFTALMICA\s+OD|OPHTHALMIC\s+OD)\s*[:=]?\s*(\d+(?:[.,]\d+)?)", re.I)
_OPHTH_OI_RE = re.compile(r"\b(?:OFTALMICA\s+OI|OPHTHALMIC\s+OI)\s*[:=]?\s*(\d+(?:[.,]\d+)?)", re.I)


def _to_float(raw: str) -> float:
    return float(raw.replace(",", "."))


def _convert_unit(value: float, detected_unit: str | None, target_unit: str, field_name: str, warnings: list[str]) -> float:
    unit = (detected_unit or "").strip().lower()
    if target_unit == "mm":
        if unit == "cm":
            return round(value * 10.0, 2)
        if not unit and field_name in {"fl_mm", "bpd_mm"} and value < 12.0:
            warnings.append(
                f"Unidad ausente en '{field_name}' ({value}): posible valor en cm — verificar manualmente antes de guardar."
            )
        return round(value, 2)
    if target_unit == "g":
        if unit == "kg":
            return round(value * 1000.0, 1)
        return round(value, 1)
    return round(value, 3)


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    pages_text: list[str] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages[:10]:
            text = page.extract_text() or ""
            if text:
                pages_text.append(text)
    return "\n".join(pages_text)


def parse_ultrasound_pdf(pdf_bytes: bytes, timeout_seconds: float = 8.0) -> dict[str, Any]:
    """Validate and extract fetal biometry from an ultrasound PDF with explicit warnings."""
    if not validate_pdf_magic_bytes(pdf_bytes):
        raise ValueError("Firma binaria inválida: el archivo no comienza con '%PDF-'.")

    raw_text = run_with_timeout(_extract_pdf_text, timeout_seconds, pdf_bytes)
    fields: dict[str, Any] = {}
    warnings: list[str] = []

    ga_match = _GA_RE.search(raw_text)
    if ga_match:
        fields["gestational_age_raw"] = ga_match.group(1).replace(" ", "")

    for field_name, (pattern, target_unit, (min_v, max_v)) in _PATTERNS.items():
        match = pattern.search(raw_text)
        if not match:
            continue
        raw_val = _to_float(match.group(1))
        unit = match.group(2) if match.lastindex and match.lastindex >= 2 else None
        converted = _convert_unit(raw_val, unit, target_unit, field_name, warnings)
        if not (min_v <= converted <= max_v):
            warnings.append(
                f"Campo '{field_name}' ({converted} {target_unit}) descartado por estar fuera de rango [{min_v}, {max_v}]."
            )
            continue
        fields[field_name] = converted

    # Maternal ophthalmic artery VPS: arithmetic mean (OD + OI) / 2 ([PERI-P03])
    od_m = _OPHTH_OD_RE.search(raw_text)
    oi_m = _OPHTH_OI_RE.search(raw_text)
    ophth_parts = []
    if od_m:
        ophth_parts.append(_to_float(od_m.group(1)))
    if oi_m:
        ophth_parts.append(_to_float(oi_m.group(1)))
    if ophth_parts:
        fields["ophthalmic_mean_vps"] = round(sum(ophth_parts) / len(ophth_parts), 2)

    if not fields:
        warnings.append("No se detectaron campos biométricos legibles en el PDF proporcionado.")

    return {
        "fields": fields,
        "warnings": warnings,
        "text_length": len(raw_text),
    }
