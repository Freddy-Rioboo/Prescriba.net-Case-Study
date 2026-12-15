"""Calculadora posológica pediátrica con techos máximos de seguridad — Dose Ceiling (Auditoría 4 — Sección 2.3).

Previene errores de sobredosificación en pacientes pediátricos de peso elevado:
  - Define rangos terapéuticos y techos máximos absolutos por toma (`max_single_dose_mg`)
    y por día (`max_daily_dose_mg`) para los fármacos pediátricos de uso más frecuente.
  - Emite advertencias explícitas cuando la dosis calculada por peso excede el tope seguro
    y devuelve tanto la dosis limitada como una línea formateada lista para insertar en la receta.
"""
from __future__ import annotations

from typing import Dict, List, Optional


PEDIATRIC_DRUG_CATALOG: Dict[str, Dict[str, object]] = {
    'paracetamol': {
        'code': 'paracetamol',
        'name': 'Paracetamol (Acetaminofén)',
        'basis': 'per_dose',  # mg/kg/toma
        'recommended_mg_kg': 15.0,
        'min_mg_kg': 10.0,
        'max_mg_kg': 15.0,
        'max_single_dose_mg': 1000.0,
        'max_daily_dose_mg': 4000.0,
        'default_presentation_mg': 160.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 6,
    },
    'ibuprofeno': {
        'code': 'ibuprofeno',
        'name': 'Ibuprofeno',
        'basis': 'per_dose',
        'recommended_mg_kg': 10.0,
        'min_mg_kg': 5.0,
        'max_mg_kg': 10.0,
        'max_single_dose_mg': 400.0,
        'max_daily_dose_mg': 1200.0,
        'default_presentation_mg': 100.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 8,
    },
    'amoxicilina': {
        'code': 'amoxicilina',
        'name': 'Amoxicilina',
        'basis': 'per_day',  # mg/kg/día
        'recommended_mg_kg': 50.0,
        'min_mg_kg': 40.0,
        'max_mg_kg': 90.0,
        'max_single_dose_mg': 1000.0,
        'max_daily_dose_mg': 3000.0,
        'default_presentation_mg': 250.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 8,
    },
    'amoxicilina_clavulanico': {
        'code': 'amoxicilina_clavulanico',
        'name': 'Amoxicilina + Ácido Clavulánico',
        'basis': 'per_day',
        'recommended_mg_kg': 45.0,
        'min_mg_kg': 25.0,
        'max_mg_kg': 90.0,
        'max_single_dose_mg': 875.0,
        'max_daily_dose_mg': 2000.0,
        'default_presentation_mg': 400.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 12,
    },
    'azitromicina': {
        'code': 'azitromicina',
        'name': 'Azitromicina',
        'basis': 'per_day',
        'recommended_mg_kg': 10.0,
        'min_mg_kg': 5.0,
        'max_mg_kg': 12.0,
        'max_single_dose_mg': 500.0,
        'max_daily_dose_mg': 500.0,
        'default_presentation_mg': 200.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 24,
    },
    'cefadroxilo': {
        'code': 'cefadroxilo',
        'name': 'Cefadroxilo',
        'basis': 'per_day',
        'recommended_mg_kg': 30.0,
        'min_mg_kg': 30.0,
        'max_mg_kg': 50.0,
        'max_single_dose_mg': 1000.0,
        'max_daily_dose_mg': 2000.0,
        'default_presentation_mg': 250.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 12,
    },
    'prednisolona': {
        'code': 'prednisolona',
        'name': 'Prednisolona',
        'basis': 'per_day',
        'recommended_mg_kg': 1.0,
        'min_mg_kg': 0.5,
        'max_mg_kg': 2.0,
        'max_single_dose_mg': 60.0,
        'max_daily_dose_mg': 60.0,
        'default_presentation_mg': 15.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 24,
    },
    'loratadina': {
        'code': 'loratadina',
        'name': 'Loratadina',
        'basis': 'per_day',
        'recommended_mg_kg': 0.2,
        'min_mg_kg': 0.2,
        'max_mg_kg': 0.25,
        'max_single_dose_mg': 10.0,
        'max_daily_dose_mg': 10.0,
        'default_presentation_mg': 5.0,
        'default_presentation_ml': 5.0,
        'default_interval_hours': 24,
    },
}


def list_pediatric_vademecum() -> List[Dict[str, object]]:
    """Devuelve la lista ordenada de fármacos pediátricos preconfigurados con sus topes de seguridad."""
    return list(PEDIATRIC_DRUG_CATALOG.values())


def calculate_safe_pediatric_dose(
    *,
    weight_kg: float,
    dose_mg_kg: float,
    presentation_mg: float,
    presentation_ml: float,
    interval_hours: int = 8,
    duration_days: Optional[int] = None,
    drug_code: Optional[str] = None,
    basis: Optional[str] = None,
) -> Dict[str, object]:
    """Calcula la dosis pediátrica verificando rangos fisiológicos y techos máximos (`Dose Ceiling`).

    Parámetros:
        weight_kg: Peso del paciente en kg (debe estar en 0.5..150 kg).
        dose_mg_kg: Dosis indicada en `mg/kg/toma` (si `basis='per_dose'`) o `mg/kg/día` (si `basis='per_day'`).
        presentation_mg: Miligramos contenidos en la presentación líquida (ej. 250 mg).
        presentation_ml: Mililitros de referencia de la presentación (ej. 5 ml).
        interval_hours: Intervalo entre tomas en horas (ej. 6, 8, 12, 24).
        duration_days: Duración opcional del tratamiento en días.
        drug_code: Clave opcional del vademécum (`'paracetamol'`, `'amoxicilina'`, etc.).
        basis: `'per_dose'` o `'per_day'`. Si se omite, se toma del fármaco o `'per_dose'`.
    """
    if weight_kg <= 0 or weight_kg > 150.0:
        raise ValueError('Peso fuera de rango fisiológico pediátrico (0.5 a 150 kg)')
    if dose_mg_kg <= 0 or presentation_mg <= 0 or presentation_ml <= 0 or interval_hours <= 0 or interval_hours > 24:
        raise ValueError('Los parámetros posológicos deben ser mayores que cero y la frecuencia <= 24 h')

    drug = PEDIATRIC_DRUG_CATALOG.get((drug_code or '').strip().lower()) if drug_code else None
    effective_basis = (basis or (drug.get('basis') if drug else None) or 'per_dose').strip().lower()
    doses_per_day = 24.0 / float(interval_hours)
    conc_mg_per_ml = float(presentation_mg) / float(presentation_ml)

    if effective_basis == 'per_day':
        raw_daily_mg = float(weight_kg) * float(dose_mg_kg)
        raw_single_mg = raw_daily_mg / doses_per_day
    else:
        raw_single_mg = float(weight_kg) * float(dose_mg_kg)
        raw_daily_mg = raw_single_mg * doses_per_day

    warnings: List[str] = []
    ceiling_applied = False
    safe_single_mg = raw_single_mg
    safe_daily_mg = raw_daily_mg

    if drug:
        max_single = float(drug['max_single_dose_mg'])
        max_daily = float(drug['max_daily_dose_mg'])
        max_mg_kg = float(drug['max_mg_kg'])

        if dose_mg_kg > max_mg_kg:
            warnings.append(
                f"La pauta ingresada ({dose_mg_kg:g} mg/kg) supera el rango habitual de {drug['name']} (máx. {max_mg_kg:g} mg/kg)."
            )

        if safe_single_mg > max_single:
            warnings.append(
                f"TECHO DE SEGURIDAD APLICADO: La dosis por toma calculada ({raw_single_mg:.1f} mg) excede el máximo seguro por toma de {drug['name']} ({max_single:g} mg)."
            )
            safe_single_mg = max_single
            safe_daily_mg = safe_single_mg * doses_per_day
            ceiling_applied = True

        if safe_daily_mg > max_daily:
            warnings.append(
                f"TECHO DIARIO APLICADO: La dosis diaria ({safe_daily_mg:.1f} mg/día) excede el máximo diario de {drug['name']} ({max_daily:g} mg/día)."
            )
            safe_daily_mg = max_daily
            safe_single_mg = min(safe_single_mg, safe_daily_mg / doses_per_day)
            ceiling_applied = True

    safe_ml_per_dose = safe_single_mg / conc_mg_per_ml
    raw_ml_per_dose = raw_single_mg / conc_mg_per_ml

    drug_label = str(drug['name']) if drug else 'Medicamento'
    dur_part = f" por {int(duration_days)} días" if duration_days and int(duration_days) > 0 else ""
    prescription_line = (
        f"{drug_label} ({presentation_mg:g} mg / {presentation_ml:g} ml): "
        f"Administrar {safe_ml_per_dose:.2f} ml ({safe_single_mg:.1f} mg) vía oral cada {int(interval_hours)} horas{dur_part}."
    )

    return {
        'drug_code': drug['code'] if drug else None,
        'drug_name': drug_label,
        'basis': effective_basis,
        'raw_single_dose_mg': round(raw_single_mg, 2),
        'raw_daily_dose_mg': round(raw_daily_mg, 2),
        'raw_volume_ml': round(raw_ml_per_dose, 2),
        'safe_single_dose_mg': round(safe_single_mg, 2),
        'safe_daily_dose_mg': round(safe_daily_mg, 2),
        'safe_volume_ml': round(safe_ml_per_dose, 2),
        'ceiling_applied': ceiling_applied,
        'warnings': warnings,
        'prescription_text': prescription_line,
    }
