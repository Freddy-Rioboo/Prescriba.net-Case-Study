"""Motor antropométrico OMS basado en parámetros LMS (Auditoría 4 — Secciones 2.1 y 2.2).

Implementa:
  1. Normalización tolerante y validación fisiológica de peso (kg), talla (cm), CC (cm) y temperatura (°C).
  2. Cálculo automático de IMC pediátrico (`kg/m²`).
  3. Tablas oficiales LMS de la Organización Mundial de la Salud (OMS / WHO Child Growth Standards, 0 a 60 meses)
     para Peso/Edad, Talla/Edad, IMC/Edad y Peso/Talla, diferenciadas por sexo.
  4. Cálculo exacto de Z-Score Box-Cox (con ajuste OMS SD23 para colas extremas |Z| > 3) y percentil continuo
     mediante la función de distribución normal acumulada `0.5 * (1 + erf(Z / sqrt(2)))`, eliminando la
     extrapolación lineal artificial a percentiles 0 y 100.
"""
from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

from .age_calculator import DateLike, age_in_exact_months


# ==============================================================================
# 1. Normalización y Validación Fisiológica de Entradas Antropométricas
# ==============================================================================

def _extract_first_float(raw: object) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        return val if math.isfinite(val) else None
    s = str(raw).strip().replace(',', '.')
    m = re.search(r'[-+]?\d+(?:\.\d+)?', s)
    if not m:
        return None
    try:
        val = float(m.group(0))
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def parse_weight_kg(raw: object) -> Optional[float]:
    """Convierte entradas clínicas de peso (`'3,5 kg'`, `'3500 g'`, `'12.4'`) a kilogramos validados (0.3..200 kg)."""
    if raw is None:
        return None
    num = _extract_first_float(raw)
    if num is None or num <= 0:
        return None
    low = str(raw).strip().lower()
    is_grams = ('kg' not in low) and (
        bool(re.search(r'\b(g|gr|grs|gramo|gramos)\b', low))
        or low.endswith('g')
        or (300.0 <= num <= 9999.0 and '.' not in str(raw).replace(',', '.'))
    )
    kg = (num / 1000.0) if is_grams else num
    if not (0.3 <= kg <= 200.0):
        return None
    return round(kg, 3)


def parse_height_cm(raw: object) -> Optional[float]:
    """Convierte entradas clínicas de talla/longitud (`'88 cm'`, `'0,88 m'`, `'1.12'`) a centímetros validados (20..220 cm)."""
    if raw is None:
        return None
    num = _extract_first_float(raw)
    if num is None or num <= 0:
        return None
    low = str(raw).strip().lower()
    if ('cm' not in low and 'm' in low and 0.2 <= num < 3.0) or (0.25 <= num < 2.5):
        cm = num * 100.0
    else:
        cm = num
    if not (20.0 <= cm <= 220.0):
        return None
    return round(cm, 2)


def parse_head_circumference_cm(raw: object) -> Optional[float]:
    """Convierte entradas de circunferencia cefálica (CC) a centímetros validados (15..75 cm)."""
    num = _extract_first_float(raw)
    if num is None or not (15.0 <= num <= 75.0):
        return None
    return round(num, 2)


def parse_temperature_c(raw: object) -> Optional[float]:
    """Convierte entradas de temperatura corporal a grados Celsius validados (30..44 °C)."""
    num = _extract_first_float(raw)
    if num is None or not (30.0 <= num <= 44.0):
        return None
    return round(num, 2)


def calculate_pediatric_bmi(weight_kg: Optional[float], height_cm: Optional[float]) -> Optional[float]:
    """Calcula el Índice de Masa Corporal pediátrico (`kg / m²`) redondeado a 2 decimales."""
    if not weight_kg or not height_cm or weight_kg <= 0 or height_cm <= 0:
        return None
    height_m = height_cm / 100.0
    bmi = weight_kg / (height_m * height_m)
    return round(bmi, 2)


# ==============================================================================
# 2. Tablas LMS Oficiales OMS (0 a 60 meses, Niños y Niñas)
#    Formato por nodo: x -> (L, M, S)
# ==============================================================================

# Peso para la Edad (0..60 meses) - WHO Child Growth Standards
_LMS_WEIGHT_FOR_AGE: Dict[str, Dict[int, Tuple[float, float, float]]] = {
    'boy': {
        0: (0.3487, 3.3464, 0.14602), 1: (0.2297, 4.4709, 0.13395), 2: (0.1970, 5.5675, 0.12385),
        3: (0.1738, 6.3762, 0.11727), 4: (0.1553, 7.0023, 0.11316), 5: (0.1395, 7.5105, 0.11080),
        6: (0.1257, 7.9340, 0.10958), 9: (0.0918, 8.9014, 0.10881), 12: (0.0638, 9.6479, 0.10925),
        15: (0.0391, 10.3075, 0.11014), 18: (0.0165, 10.9385, 0.11142), 21: (-0.0046, 11.5486, 0.11294),
        24: (-0.0246, 12.1515, 0.11466), 30: (-0.0619, 13.3400, 0.11852), 36: (-0.0964, 14.3429, 0.12237),
        42: (-0.1286, 15.3238, 0.12625), 48: (-0.1589, 16.3369, 0.13026), 54: (-0.1877, 17.3422, 0.13457),
        60: (-0.2153, 18.3366, 0.13917),
    },
    'girl': {
        0: (0.3809, 3.2322, 0.14171), 1: (0.1714, 4.1873, 0.13724), 2: (0.0962, 5.1282, 0.13000),
        3: (0.0402, 5.8458, 0.12619), 4: (-0.0050, 6.4237, 0.12402), 5: (-0.0430, 6.8985, 0.12274),
        6: (-0.0756, 7.2970, 0.12204), 9: (-0.1536, 8.2254, 0.12197), 12: (-0.2113, 8.9481, 0.12312),
        15: (-0.2564, 9.6002, 0.12465), 18: (-0.2929, 10.2305, 0.12636), 21: (-0.3231, 10.8534, 0.12819),
        24: (-0.3487, 11.4775, 0.13012), 30: (-0.3895, 12.7124, 0.13426), 36: (-0.4201, 13.8503, 0.13878),
        42: (-0.4437, 14.9762, 0.14369), 48: (-0.4624, 16.0697, 0.14894), 54: (-0.4774, 17.1520, 0.15447),
        60: (-0.4896, 18.2190, 0.16021),
    },
}

# Longitud/Talla para la Edad (0..60 meses)
_LMS_HEIGHT_FOR_AGE: Dict[str, Dict[int, Tuple[float, float, float]]] = {
    'boy': {
        0: (1.0, 49.8842, 0.03795), 1: (1.0, 54.7244, 0.03557), 2: (1.0, 58.4249, 0.03424),
        3: (1.0, 61.4292, 0.03328), 4: (1.0, 63.8860, 0.03257), 5: (1.0, 65.9026, 0.03204),
        6: (1.0, 67.6236, 0.03165), 9: (1.0, 71.9687, 0.03117), 12: (1.0, 75.7488, 0.03137),
        15: (1.0, 79.1458, 0.03195), 18: (1.0, 82.2587, 0.03277), 21: (1.0, 85.1448, 0.03372),
        24: (1.0, 87.8161, 0.03479), 30: (1.0, 92.3408, 0.03651), 36: (1.0, 96.0835, 0.03813),
        42: (1.0, 99.8515, 0.03945), 48: (1.0, 103.3273, 0.04055), 54: (1.0, 106.6868, 0.04151),
        60: (1.0, 109.9638, 0.04238),
    },
    'girl': {
        0: (1.0, 49.1477, 0.03790), 1: (1.0, 53.6872, 0.03640), 2: (1.0, 57.0673, 0.03568),
        3: (1.0, 59.8029, 0.03520), 4: (1.0, 62.0899, 0.03486), 5: (1.0, 64.0301, 0.03463),
        6: (1.0, 65.7311, 0.03448), 9: (1.0, 70.1435, 0.03446), 12: (1.0, 74.0150, 0.03486),
        15: (1.0, 77.5099, 0.03551), 18: (1.0, 80.7079, 0.03628), 21: (1.0, 83.6654, 0.03708),
        24: (1.0, 86.4153, 0.03789), 30: (1.0, 91.0885, 0.03913), 36: (1.0, 95.0955, 0.04037),
        42: (1.0, 99.0448, 0.04145), 48: (1.0, 102.7312, 0.04238), 54: (1.0, 106.2165, 0.04320),
        60: (1.0, 109.4366, 0.04394),
    },
}

# IMC para la Edad (0..60 meses)
_LMS_BMI_FOR_AGE: Dict[str, Dict[int, Tuple[float, float, float]]] = {
    'boy': {
        0: (-0.3053, 13.4069, 0.09582), 1: (0.1474, 14.9182, 0.08866), 2: (0.0468, 16.3261, 0.08446),
        3: (-0.0715, 16.8997, 0.08239), 4: (-0.1715, 17.1859, 0.08135), 5: (-0.2547, 17.3210, 0.08088),
        6: (-0.3242, 17.3450, 0.08074), 9: (-0.4833, 17.1670, 0.08083), 12: (-0.5947, 16.8270, 0.08097),
        15: (-0.6775, 16.4712, 0.08106), 18: (-0.7422, 16.1494, 0.08116), 21: (-0.7949, 15.8819, 0.08133),
        24: (-0.8394, 15.6788, 0.08161), 30: (-0.9114, 15.5681, 0.08149), 36: (-0.9718, 15.5542, 0.08193),
        42: (-1.0265, 15.4419, 0.08261), 48: (-1.0789, 15.3292, 0.08365), 54: (-1.1314, 15.2528, 0.08516),
        60: (-1.1862, 15.2090, 0.08716),
    },
    'girl': {
        0: (-0.0631, 13.3363, 0.09242), 1: (-0.2072, 14.5679, 0.09338), 2: (-0.3414, 15.7924, 0.09218),
        3: (-0.4533, 16.3578, 0.09117), 4: (-0.5457, 16.6579, 0.09062), 5: (-0.6226, 16.8012, 0.09038),
        6: (-0.6873, 16.8397, 0.09034), 9: (-0.8351, 16.6524, 0.09052), 12: (-0.9355, 16.3324, 0.09070),
        15: (-1.0061, 16.0121, 0.09088), 18: (-1.0574, 15.7366, 0.09116), 21: (-1.0956, 15.5240, 0.09159),
        24: (-1.1243, 15.3749, 0.09219), 30: (-1.1619, 15.3988, 0.09249), 36: (-1.1835, 15.3968, 0.09371),
        42: (-1.1965, 15.3315, 0.09551), 48: (-1.2044, 15.2764, 0.09784), 54: (-1.2093, 15.2521, 0.10066),
        60: (-1.2124, 15.2591, 0.10390),
    },
}

# Peso para la Longitud/Talla (45..110 cm)
_LMS_WEIGHT_FOR_HEIGHT: Dict[str, Dict[int, Tuple[float, float, float]]] = {
    'boy': {
        45: (-0.3521, 2.4410, 0.09182), 50: (-0.3521, 3.3458, 0.09132), 55: (-0.3521, 4.5467, 0.08875),
        60: (-0.3521, 5.9301, 0.08475), 65: (-0.3521, 7.2699, 0.08214), 70: (-0.3521, 8.4586, 0.08111),
        75: (-0.3521, 9.5466, 0.08074), 80: (-0.3521, 10.5877, 0.08057), 85: (-0.3521, 11.6967, 0.08053),
        90: (-0.3521, 12.8617, 0.08088), 95: (-0.3521, 14.0353, 0.08164), 100: (-0.3521, 15.3358, 0.08304),
        105: (-0.3521, 16.8221, 0.08524), 110: (-0.3521, 18.5142, 0.08833),
    },
    'girl': {
        45: (-0.3833, 2.4607, 0.09029), 50: (-0.3833, 3.3951, 0.09075), 55: (-0.3833, 4.5390, 0.09060),
        60: (-0.3833, 5.7929, 0.08949), 65: (-0.3833, 7.0126, 0.08849), 70: (-0.3833, 8.1322, 0.08804),
        75: (-0.3833, 9.1520, 0.08795), 80: (-0.3833, 10.1449, 0.08804), 85: (-0.3833, 11.2468, 0.08829),
        90: (-0.3833, 12.4638, 0.08882), 95: (-0.3833, 13.7192, 0.08978), 100: (-0.3833, 15.0757, 0.09134),
        105: (-0.3833, 16.5999, 0.09369), 110: (-0.3833, 18.3347, 0.09699),
    },
}


def _normalize_gender_key(gender: Optional[str]) -> str:
    g = (gender or '').strip().lower()
    if g.startswith(('f', 'm' if g == 'mujer' else 'f')) or g in ('femenino', 'mujer', 'girl', 'niña', 'nina'):
        return 'girl'
    return 'boy'


def _interpolate_lms(table: Dict[int, Tuple[float, float, float]], x: float) -> Optional[Tuple[float, float, float]]:
    """Interpola suavemente los parámetros (L, M, S) entre los nodos OMS adyacentes."""
    keys = sorted(table.keys())
    if not keys or x < keys[0] or x > keys[-1]:
        return None
    for i, k in enumerate(keys):
        if abs(x - k) < 1e-9:
            return table[k]
        if k > x:
            k0 = keys[i - 1]
            k1 = k
            t = (x - k0) / float(k1 - k0)
            L0, M0, S0 = table[k0]
            L1, M1, S1 = table[k1]
            return (
                L0 + t * (L1 - L0),
                M0 + t * (M1 - M0),
                S0 + t * (S1 - S0),
            )
    return table[keys[-1]]


def _lms_value_at_z(z: float, L: float, M: float, S: float) -> float:
    """Invierte la transformación Box-Cox LMS para obtener el valor antropométrico correspondiente a `Z`."""
    if abs(L) < 1e-7:
        return M * math.exp(S * z)
    base = 1.0 + L * S * z
    if base <= 0:
        return 0.0
    return M * (base ** (1.0 / L))


def compute_lms_zscore_and_percentile(value: float, L: float, M: float, S: float) -> Tuple[float, float]:
    """Calcula `(z_score, percentil)` mediante el método oficial OMS Box-Cox LMS (con ajuste SD23 para |Z| > 3)."""
    if value <= 0 or M <= 0 or S <= 0:
        raise ValueError('Parámetros antropométricos LMS deben ser positivos')

    if abs(L) < 1e-7:
        z = math.log(value / M) / S
    else:
        z = (((value / M) ** L) - 1.0) / (L * S)

    # Ajuste oficial OMS para colas extremas |Z| > 3
    if z > 3.0:
        sd3 = _lms_value_at_z(3.0, L, M, S)
        sd23 = sd3 - _lms_value_at_z(2.0, L, M, S)
        if sd23 > 0:
            z = 3.0 + ((value - sd3) / sd23)
    elif z < -3.0:
        sd3_neg = _lms_value_at_z(-3.0, L, M, S)
        sd23_neg = _lms_value_at_z(-2.0, L, M, S) - sd3_neg
        if sd23_neg > 0:
            z = -3.0 + ((value - sd3_neg) / sd23_neg)

    z_clamped = max(-6.0, min(6.0, z))
    percentile = 0.5 * (1.0 + math.erf(z_clamped / math.sqrt(2.0))) * 100.0
    return round(z, 2), round(percentile, 1)


def _classify_nutritional_z(indicator: str, z: float) -> str:
    """Devuelve interpretación clínica orientativa según puntos de corte OMS."""
    if indicator in ('bmi_for_age', 'weight_for_height'):
        if z < -3.0:
            return 'Emaciación severa (< -3 DE)'
        if z < -2.0:
            return 'Emaciación / Bajo peso (< -2 DE)'
        if z > 3.0:
            return 'Obesidad (> +3 DE)'
        if z > 2.0:
            return 'Sobrepeso (> +2 DE)'
        if z > 1.0:
            return 'Riesgo de sobrepeso (> +1 DE)'
        return 'Eutrófico / Normal'
    if indicator == 'height_for_age':
        if z < -3.0:
            return 'Talla baja severa (< -3 DE)'
        if z < -2.0:
            return 'Talla baja (< -2 DE)'
        return 'Talla normal para la edad'
    # weight_for_age
    if z < -3.0:
        return 'Peso muy bajo severo (< -3 DE)'
    if z < -2.0:
        return 'Bajo peso para la edad (< -2 DE)'
    if z > 2.0:
        return 'Peso elevado para la edad (> +2 DE)'
    return 'Peso adecuado para la edad'


def evaluate_anthropometry(
    *,
    weight_raw: object = None,
    height_raw: object = None,
    head_circ_raw: object = None,
    temperature_raw: object = None,
    birth_date: DateLike = None,
    consultation_date: DateLike = None,
    gender: Optional[str] = None,
) -> Dict[str, object]:
    """Evalúa y estructura toda la antropometría pediátrica de una consulta para persistir en `anthropometry_json`."""
    weight_kg = parse_weight_kg(weight_raw)
    height_cm = parse_height_cm(height_raw)
    head_circ_cm = parse_head_circumference_cm(head_circ_raw)
    temp_c = parse_temperature_c(temperature_raw)
    bmi = calculate_pediatric_bmi(weight_kg, height_cm)
    age_months = age_in_exact_months(birth_date, consultation_date)
    sex_key = _normalize_gender_key(gender)

    percentiles: Dict[str, Dict[str, object]] = {}

    if age_months is not None and 0.0 <= age_months <= 60.0:
        if weight_kg is not None:
            lms = _interpolate_lms(_LMS_WEIGHT_FOR_AGE[sex_key], age_months)
            if lms:
                z, p = compute_lms_zscore_and_percentile(weight_kg, *lms)
                percentiles['weight_for_age'] = {'z': z, 'p': p, 'status': _classify_nutritional_z('weight_for_age', z)}
        if height_cm is not None:
            lms = _interpolate_lms(_LMS_HEIGHT_FOR_AGE[sex_key], age_months)
            if lms:
                z, p = compute_lms_zscore_and_percentile(height_cm, *lms)
                percentiles['height_for_age'] = {'z': z, 'p': p, 'status': _classify_nutritional_z('height_for_age', z)}
        if bmi is not None:
            lms = _interpolate_lms(_LMS_BMI_FOR_AGE[sex_key], age_months)
            if lms:
                z, p = compute_lms_zscore_and_percentile(bmi, *lms)
                percentiles['bmi_for_age'] = {'z': z, 'p': p, 'status': _classify_nutritional_z('bmi_for_age', z)}

    if weight_kg is not None and height_cm is not None and 45.0 <= height_cm <= 110.0:
        lms = _interpolate_lms(_LMS_WEIGHT_FOR_HEIGHT[sex_key], height_cm)
        if lms:
            z, p = compute_lms_zscore_and_percentile(weight_kg, *lms)
            percentiles['weight_for_height'] = {'z': z, 'p': p, 'status': _classify_nutritional_z('weight_for_height', z)}

    return {
        'weight_kg': weight_kg,
        'height_cm': height_cm,
        'head_circ_cm': head_circ_cm,
        'temperature_c': temp_c,
        'bmi': bmi,
        'age_months': round(age_months, 2) if age_months is not None else None,
        'gender_key': sex_key,
        'percentiles': percentiles,
        'engine_version': 'WHO-LMS-v1',
    }


# Z-scores exactos correspondientes a los 5 percentiles estándar de curvas OMS
_CURVE_PERCENTILE_ZSCORES: Dict[str, float] = {
    'P3': -1.88079,
    'P15': -1.03643,
    'P50': 0.0,
    'P85': 1.03643,
    'P97': 1.88079,
}


def build_oms_reference_curves(indicator: str, gender: Optional[str] = None) -> Dict[str, List[float]]:
    """Genera las series continuas OMS (`P3`, `P15`, `P50`, `P85`, `P97`) listas para graficar en Chart.js."""
    sex_key = _normalize_gender_key(gender)
    ind = (indicator or 'weight_for_age').strip().lower()

    if ind == 'weight_for_height':
        table = _LMS_WEIGHT_FOR_HEIGHT[sex_key]
        x_axis = [float(x) for x in range(45, 111, 1)]
    elif ind == 'height_for_age':
        table = _LMS_HEIGHT_FOR_AGE[sex_key]
        x_axis = [float(x) for x in range(0, 61, 1)]
    elif ind == 'bmi_for_age':
        table = _LMS_BMI_FOR_AGE[sex_key]
        x_axis = [float(x) for x in range(0, 61, 1)]
    else:
        table = _LMS_WEIGHT_FOR_AGE[sex_key]
        x_axis = [float(x) for x in range(0, 61, 1)]

    series: Dict[str, List[float]] = {'x': x_axis}
    for label, z_val in _CURVE_PERCENTILE_ZSCORES.items():
        pts: List[float] = []
        for x in x_axis:
            lms = _interpolate_lms(table, x)
            pts.append(round(_lms_value_at_z(z_val, *lms), 2) if lms else 0.0)
        series[label] = pts
    return series
