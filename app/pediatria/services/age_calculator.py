"""Cálculo cronobiológico pediátrico y neonatal (Auditoría 4 — Secciones 3.1 y 3.2).

Resuelve dos hallazgos clínicos críticos:
  1. Elimina el rótulo inválido `"0 meses"` en recién nacidos (< 1 mes calendario), expresando
     la edad neonatal en días exactos de vida (`"0 días"`, `"1 día"`, `"14 días"`).
  2. Incorpora en el backend Python el cálculo de edad corregida para prematuros (<= 37 semanas
     gestacionales al nacer) hasta los 24 meses de edad corregida, conforme a las guías de la AAP.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import re
from typing import Optional, Union


DateLike = Union[date, datetime, str, None]


def _coerce_date(value: DateLike) -> Optional[date]:
    """Convierte objetos `date`, `datetime` o cadenas (`YYYY-MM-DD`, `DD/MM/YYYY`) en `datetime.date`."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    if not s:
        return None
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%Y/%m/%d'):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None


def parse_gestational_weeks(raw_weeks: Union[int, float, str, None]) -> Optional[int]:
    """Extrae las semanas gestacionales enteras al nacer desde entradas libres (ej. `'34'`, `'35 sem'`, `'36+4'`)."""
    if raw_weeks is None:
        return None
    if isinstance(raw_weeks, (int, float)):
        w = int(round(float(raw_weeks)))
        return w if 20 <= w <= 45 else None
    m = re.search(r'(\d{2})', str(raw_weeks))
    if not m:
        return None
    w = int(m.group(1))
    return w if 20 <= w <= 45 else None


def age_in_exact_months(birth_date: DateLike, ref_date: DateLike) -> Optional[float]:
    """Calcula la edad exacta en meses continuos usando el año solar medio OMS (30.4375 días/mes)."""
    b = _coerce_date(birth_date)
    r = _coerce_date(ref_date)
    if not b or not r or r < b:
        return None
    days = (r - b).days
    return round(days / 30.4375, 4)


def calculate_chronological_age(birth_date: DateLike, ref_date: DateLike) -> str:
    """Formatea la edad cronológica pediátrica con precisión neonatal en días para menores de 1 mes.

    Reglas clínicas:
      - Menos de 1 mes calendario (`months == 0`): `"0 días"`, `"1 día"` o `"N días"`.
      - De 1 a 11 meses: `"1 mes"` o `"N meses"`.
      - 12 meses o más: `"X año(s)"` y, si hay meses residuales, `"X año(s) y Y mes(es)"`.
    """
    b = _coerce_date(birth_date)
    r = _coerce_date(ref_date)
    if not b or not r or r < b:
        return ''

    months = (r.year - b.year) * 12 + (r.month - b.month)
    if r.day < b.day:
        months -= 1

    if months <= 0:
        days = (r - b).days
        if days < 0:
            return ''
        return '1 día' if days == 1 else f'{days} días'

    if months < 12:
        return '1 mes' if months == 1 else f'{months} meses'

    years = months // 12
    rem = months % 12
    year_part = '1 año' if years == 1 else f'{years} años'
    if rem == 0:
        return year_part
    month_part = '1 mes' if rem == 1 else f'{rem} meses'
    return f'{year_part} y {month_part}'


# Alias semántico retrocompatible con `_format_age_str`
format_pediatric_age = calculate_chronological_age


def calculate_corrected_age(
    birth_date: DateLike,
    ref_date: DateLike,
    gestational_weeks_at_birth: Union[int, float, str, None],
) -> str:
    """Calcula la edad corregida para pacientes prematuros según la Academia Americana de Pediatría (AAP).

    Reglas AAP:
      - Solo aplica cuando las semanas gestacionales al nacer son `<= 37` (rango válido 20..37).
      - Semanas de prematuridad = `40 - semanas_al_nacer`.
      - Fecha de nacimiento corregida = `birth_date + (semanas_prematuridad * 7 días)`.
      - Deja de aplicarse una vez alcanzados los 24 meses de edad corregida (devuelve `''`).
      - Si el lactante aún no alcanza las 40 semanas postmenstruales (`ref_date < corrected_birth`),
        devuelve la edad postmenstrual en semanas (ej. `"38 semanas EPM"`).
    """
    b = _coerce_date(birth_date)
    r = _coerce_date(ref_date)
    weeks = parse_gestational_weeks(gestational_weeks_at_birth)
    if not b or not r or weeks is None or r < b:
        return ''
    if weeks > 37:
        return ''

    prematurity_days = (40 - weeks) * 7
    corrected_birth = b + timedelta(days=prematurity_days)

    if r < corrected_birth:
        # Aún antes del término equivalente (40 semanas): expresar edad postmenstrual (EPM)
        elapsed_days = (r - b).days
        epm_total_days = weeks * 7 + elapsed_days
        epm_w = epm_total_days // 7
        epm_d = epm_total_days % 7
        return f'{epm_w}+{epm_d} sem EPM' if epm_d else f'{epm_w} sem EPM'

    corr_months = (r.year - corrected_birth.year) * 12 + (r.month - corrected_birth.month)
    if r.day < corrected_birth.day:
        corr_months -= 1

    # Según pauta AAP, la corrección por prematuridad cesa a los 24 meses corregidos
    if corr_months >= 24:
        return ''

    return calculate_chronological_age(corrected_birth, r)
