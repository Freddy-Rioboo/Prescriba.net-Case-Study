"""Servicios clínicos desacoplados del módulo de Pediatría (Auditoría 4)."""
from .age_calculator import (
    age_in_exact_months,
    calculate_chronological_age,
    calculate_corrected_age,
    format_pediatric_age,
    parse_gestational_weeks,
)
from .dose_calculator import (
    PEDIATRIC_DRUG_CATALOG,
    calculate_safe_pediatric_dose,
    list_pediatric_vademecum,
)
from .growth_oms import (
    build_oms_reference_curves,
    calculate_pediatric_bmi,
    compute_lms_zscore_and_percentile,
    evaluate_anthropometry,
    parse_head_circumference_cm,
    parse_height_cm,
    parse_temperature_c,
    parse_weight_kg,
)

__all__ = [
    'age_in_exact_months',
    'calculate_chronological_age',
    'calculate_corrected_age',
    'format_pediatric_age',
    'parse_gestational_weeks',
    'PEDIATRIC_DRUG_CATALOG',
    'calculate_safe_pediatric_dose',
    'list_pediatric_vademecum',
    'build_oms_reference_curves',
    'calculate_pediatric_bmi',
    'compute_lms_zscore_and_percentile',
    'evaluate_anthropometry',
    'parse_head_circumference_cm',
    'parse_height_cm',
    'parse_temperature_c',
    'parse_weight_kg',
]
