"""Servicios clínicos y ópticos del módulo de Optometría (Auditoría 05).

Centraliza la lógica matemática y de validación clínica para garantizar coherencia
en formularios, controladores y generadores de PDFs:
- Validación de rangos dióptricos y pasos exactos de 0.25 D en Esfera, Cilindro y Adición.
- Restricción de Adición (ADD) presbicia a valores estrictamente positivos [+0.50, +4.00] D.
- Coherencia Cilindro-Eje: limpieza automática de ejes huérfanos cuando no hay cilindro,
  y obligatoriedad/normalización del eje (1° a 180°) cuando existe cilindro astigmático.
- Transposición esferocilíndrica exacta (convención cilindro negativo <-> positivo).
- Clasificación clínica de Presión Intraocular (PIO) para alertas de hipotonía (< 6 mmHg)
  e hipertensión ocular / sospecha de glaucoma (>= 22 mmHg).
- Validación fisiológica de Distancia Pupilar (DP binocular/monocular en milímetros).
- Formateo óptico estandarizado con signos explícitos (+/-) y '---' en celdas inactivas.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple


class OptometryClinicalValidationError(ValueError):
    """Excepción de dominio cuando un parámetro óptico o tonométrico es inválido."""

    def __init__(self, code: str, message: Optional[str] = None):
        self.code = code
        self.user_message = message or code
        super().__init__(code)


# Rangos clínicos permitidos (Auditoría 05 §2.1)
SPHERE_MIN = Decimal('-30.00')
SPHERE_MAX = Decimal('30.00')
CYLINDER_MIN = Decimal('-15.00')
CYLINDER_MAX = Decimal('15.00')
ADD_POWER_MIN = Decimal('0.50')
ADD_POWER_MAX = Decimal('4.00')
DIOPTER_STEP = Decimal('0.25')

# Umbrales clínicos de Tonometría / PIO en mmHg (Auditoría 05 §2.2)
IOP_PHYSIOLOGICAL_MIN = Decimal('0.00')
IOP_PHYSIOLOGICAL_MAX = Decimal('90.00')
IOP_HYPOTONY_THRESHOLD = Decimal('6.00')      # < 6 mmHg -> Hipotonía ocular
IOP_LOW_NORMAL_MIN = Decimal('10.00')         # 10 - 21 mmHg -> Rango estándar normal
IOP_GLAUCOMA_ALERT_THRESHOLD = Decimal('22.00')  # >= 22 mmHg -> Hipertensión ocular / sospecha glaucoma

# Rangos fisiológicos de Distancia Pupilar (DP) en mm (Auditoría 05 §2.3)
DP_BINOCULAR_MIN = Decimal('40.0')
DP_BINOCULAR_MAX = Decimal('85.0')
DP_MONOCULAR_MIN = Decimal('20.0')
DP_MONOCULAR_MAX = Decimal('45.0')


def parse_decimal_opt(value: Any) -> Optional[Decimal]:
    """Convierte un valor escalar a Decimal normalizado o None si está vacío."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    raw = str(value).strip().replace(',', '.')
    if raw == '':
        return None
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError) as exc:
        raise OptometryClinicalValidationError(
            'invalid_decimal_value',
            f'Valor numérico inválido: {value!r}',
        ) from exc


def parse_int_opt(value: Any) -> Optional[int]:
    """Convierte un valor escalar a entero o None si está vacío."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    raw = str(value).strip().replace('°', '').replace(',', '.')
    if raw == '':
        return None
    try:
        dec = Decimal(raw)
        if dec != dec.to_integral_value():
            raise OptometryClinicalValidationError(
                'axis_must_be_integer',
                'El eje astigmático debe expresarse en grados enteros.',
            )
        return int(dec)
    except OptometryClinicalValidationError:
        raise
    except (InvalidOperation, ValueError) as exc:
        raise OptometryClinicalValidationError(
            'invalid_integer_value',
            f'Valor entero inválido: {value!r}',
        ) from exc


def is_quarter_diopter_step(value: Decimal) -> bool:
    """Verifica con aritmética exacta que una potencia dióptrica sea múltiplo de 0.25 D."""
    scaled = value * Decimal('100')
    if scaled != scaled.to_integral_value():
        return False
    return (int(scaled) % 25) == 0


def validate_and_normalize_rx(
    sphere: Any = None,
    cylinder: Any = None,
    axis: Any = None,
    add_power: Any = None,
    *,
    require_axis_on_cylinder: bool = True,
    enforce_quarter_step: bool = True,
) -> Dict[str, Any]:
    """Valida y normaliza una fila de refracción (RX) aplicando reglas ópticas estrictas.

    Reglas clínicas aplicadas:
    1. `sphere` en [-30.00, +30.00] D y múltiplo de 0.25 D.
    2. `cylinder` en [-15.00, +15.00] D y múltiplo de 0.25 D.
    3. Coherencia cilindro-eje:
       - Si `cylinder` es None o 0.00 D -> se limpia automáticamente `axis = None`.
       - Si `cylinder` != 0.00 D -> requiere `axis` entre 0° y 180° (0° se normaliza a 180°).
    4. `add_power` opcional, pero si se indica debe estar en [+0.50, +4.00] D y múltiplo de 0.25 D.
    """
    sph = parse_decimal_opt(sphere)
    cyl = parse_decimal_opt(cylinder)
    ax = parse_int_opt(axis)
    add = parse_decimal_opt(add_power)

    if sph is not None:
        if sph < SPHERE_MIN or sph > SPHERE_MAX:
            raise OptometryClinicalValidationError(
                'sphere_out_of_range',
                f'La esfera debe estar entre {SPHERE_MIN} y +{SPHERE_MAX} D.',
            )
        if enforce_quarter_step and not is_quarter_diopter_step(sph):
            raise OptometryClinicalValidationError(
                'sphere_invalid_step',
                'La esfera debe expresarse en pasos ópticos de 0.25 D.',
            )
        sph = sph.quantize(Decimal('0.01'))

    if cyl is not None:
        if cyl < CYLINDER_MIN or cyl > CYLINDER_MAX:
            raise OptometryClinicalValidationError(
                'cylinder_out_of_range',
                f'El cilindro debe estar entre {CYLINDER_MIN} y +{CYLINDER_MAX} D.',
            )
        if enforce_quarter_step and not is_quarter_diopter_step(cyl):
            raise OptometryClinicalValidationError(
                'cylinder_invalid_step',
                'El cilindro debe expresarse en pasos ópticos de 0.25 D.',
            )
        cyl = cyl.quantize(Decimal('0.01'))

    # Coherencia astigmática Cilindro <-> Eje
    if cyl is None or cyl == Decimal('0.00'):
        # Limpiar automáticamente cualquier eje huérfano residual
        ax = None
    else:
        if ax is None:
            if require_axis_on_cylinder:
                raise OptometryClinicalValidationError(
                    'axis_required_for_cylinder',
                    'El eje (1° a 180°) es obligatorio cuando se prescribe cilindro.',
                )
        else:
            if ax < 0 or ax > 180:
                raise OptometryClinicalValidationError(
                    'axis_out_of_range',
                    'El eje astigmático debe estar entre 1° y 180°.',
                )
            # En notación TABO estándar, 0° equivale al meridiano horizontal 180°
            if ax == 0:
                ax = 180

    if add is not None:
        if add < ADD_POWER_MIN or add > ADD_POWER_MAX:
            raise OptometryClinicalValidationError(
                'add_power_out_of_range',
                f'La adición (ADD) debe ser positiva entre +{ADD_POWER_MIN} y +{ADD_POWER_MAX} D.',
            )
        if enforce_quarter_step and not is_quarter_diopter_step(add):
            raise OptometryClinicalValidationError(
                'add_power_invalid_step',
                'La adición (ADD) debe expresarse en pasos ópticos de 0.25 D.',
            )
        add = add.quantize(Decimal('0.01'))

    return {
        'sphere': sph,
        'cylinder': cyl,
        'axis': ax,
        'add_power': add,
    }


def transpose_rx(
    sphere: Any,
    cylinder: Any,
    axis: Any,
) -> Dict[str, Any]:
    """Realiza la transposición esferocilíndrica exacta de una fórmula óptica.

    Fórmula (Auditoría 05 §4.1):
    - Esfera'   = Esfera + Cilindro
    - Cilindro' = -Cilindro
    - Eje'      = (Eje - 90) si Eje > 90 sino (Eje + 90)
    """
    normalized = validate_and_normalize_rx(
        sphere=sphere,
        cylinder=cylinder,
        axis=axis,
        add_power=None,
        require_axis_on_cylinder=True,
        enforce_quarter_step=True,
    )
    sph = normalized['sphere']
    cyl = normalized['cylinder']
    ax = normalized['axis']

    # Si no existe componente cilíndrico, la fórmula es puramente esférica
    if cyl is None or cyl == Decimal('0.00'):
        return {
            'sphere': sph,
            'cylinder': cyl,
            'axis': None,
        }

    base_sphere = sph if sph is not None else Decimal('0.00')
    new_sphere = (base_sphere + cyl).quantize(Decimal('0.01'))
    new_cylinder = (-cyl).quantize(Decimal('0.01'))
    new_axis = (ax - 90) if ax > 90 else (ax + 90)

    return {
        'sphere': new_sphere,
        'cylinder': new_cylinder,
        'axis': new_axis,
    }


def classify_iop(iop_value: Any) -> Dict[str, Any]:
    """Clasifica clínicamente la Presión Intraocular (PIO en mmHg).

    - < 6 mmHg: Alerta de hipotonía ocular.
    - 6 a < 10 mmHg: Límite inferior sin hipotonía crítica.
    - 10 a 21 mmHg: Rango fisiológico normal.
    - >= 22 mmHg: Alerta de hipertensión ocular / sospecha de glaucoma.
    """
    val = parse_decimal_opt(iop_value)
    if val is None:
        return {
            'value': None,
            'status': 'unrecorded',
            'is_alert': False,
            'badge_class': 'secondary',
            'short_label': 'No registrada',
            'label': 'PIO no registrada',
        }

    if val < IOP_PHYSIOLOGICAL_MIN or val > IOP_PHYSIOLOGICAL_MAX:
        raise OptometryClinicalValidationError(
            'iop_out_of_range',
            f'La PIO debe estar entre {IOP_PHYSIOLOGICAL_MIN} y {IOP_PHYSIOLOGICAL_MAX} mmHg.',
        )

    val_q = val.quantize(Decimal('0.01'))
    if val_q < IOP_HYPOTONY_THRESHOLD:
        return {
            'value': val_q,
            'status': 'hypotony',
            'is_alert': True,
            'badge_class': 'warning',
            'short_label': 'Hipotonía ocular (< 6 mmHg)',
            'label': 'ALERTA: Hipotonía ocular (< 6 mmHg)',
        }
    if val_q >= IOP_GLAUCOMA_ALERT_THRESHOLD:
        return {
            'value': val_q,
            'status': 'ocular_hypertension',
            'is_alert': True,
            'badge_class': 'danger',
            'short_label': 'Hipertensión ocular / sospecha glaucoma (≥ 22 mmHg)',
            'label': 'ALERTA: Hipertensión ocular / sospecha de glaucoma (>= 22 mmHg)',
        }
    if val_q < IOP_LOW_NORMAL_MIN:
        return {
            'value': val_q,
            'status': 'low_normal',
            'is_alert': False,
            'badge_class': 'info',
            'short_label': 'Límite inferior (6–9 mmHg)',
            'label': 'Normal límite inferior (6–9 mmHg)',
        }
    return {
        'value': val_q,
        'status': 'normal',
        'is_alert': False,
        'badge_class': 'success',
        'short_label': 'Normal (10–21 mmHg)',
        'label': 'Normal (10–21 mmHg)',
    }


def format_iop_for_report(iop_value: Any) -> str:
    """Formatea un valor de PIO para informes clínicos incluyendo alerta si aplica."""
    info = classify_iop(iop_value)
    if info['value'] is None:
        return '---'
    base = f"{info['value']:.2f} mmHg"
    if info['status'] == 'ocular_hypertension':
        return f"{base} [ALERTA: Hipertensión ocular >= 22 mmHg]"
    if info['status'] == 'hypotony':
        return f"{base} [ALERTA: Hipotonía ocular < 6 mmHg]"
    return base


def validate_pupillary_distance(
    dp_raw: Any,
    *,
    allow_monocular: bool = True,
) -> Optional[str]:
    """Valida y normaliza la Distancia Pupilar (DP) binocular (40–85 mm) o monocular (20–45 mm).

    Acepta formatos como:
    - Binocular: "62", "62.5", "62 mm"
    - Monocular doble (OD/OI): "31/31.5", "31 / 32 mm"
    - Monocular simple (en orden de trabajo por ojo): "31", "31.5" (si allow_monocular=True)
    """
    if dp_raw is None:
        return None
    cleaned = str(dp_raw).strip()
    if not cleaned:
        return None

    # Remover sufijo opcional 'mm'
    cleaned_no_unit = re.sub(r'\s*mm\.?\s*$', '', cleaned, flags=re.IGNORECASE).strip()
    if '/' in cleaned_no_unit:
        parts = [p.strip() for p in cleaned_no_unit.split('/') if p.strip()]
        if len(parts) != 2:
            raise OptometryClinicalValidationError(
                'pupillary_distance_invalid_format',
                'Use formato binocular (ej. 62) o monocular OD/OI (ej. 31/31).',
            )
        od_val = parse_decimal_opt(parts[0])
        oi_val = parse_decimal_opt(parts[1])
        if (
            od_val is None or oi_val is None
            or od_val < DP_MONOCULAR_MIN or od_val > DP_MONOCULAR_MAX
            or oi_val < DP_MONOCULAR_MIN or oi_val > DP_MONOCULAR_MAX
        ):
            raise OptometryClinicalValidationError(
                'pupillary_distance_out_of_range',
                f'La DP monocular por ojo debe estar entre {DP_MONOCULAR_MIN} y {DP_MONOCULAR_MAX} mm.',
            )
        return f"{_fmt_compact_dec(od_val)}/{_fmt_compact_dec(oi_val)}"

    val = parse_decimal_opt(cleaned_no_unit)
    if val is None:
        return None
    in_binocular = DP_BINOCULAR_MIN <= val <= DP_BINOCULAR_MAX
    in_monocular = allow_monocular and (DP_MONOCULAR_MIN <= val <= DP_MONOCULAR_MAX)
    if not (in_binocular or in_monocular):
        raise OptometryClinicalValidationError(
            'pupillary_distance_out_of_range',
            f'La Distancia Pupilar debe estar entre {DP_BINOCULAR_MIN}–{DP_BINOCULAR_MAX} mm (binocular) '
            f'o {DP_MONOCULAR_MIN}–{DP_MONOCULAR_MAX} mm (monocular).',
        )
    return _fmt_compact_dec(val)


def split_pupillary_distance_for_work_order(dp_value: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Deriva valores sugeridos `(od_dp, oi_dp)` para una Orden de Trabajo a partir de la DP clínica."""
    norm = validate_pupillary_distance(dp_value, allow_monocular=True)
    if not norm:
        return None, None
    if '/' in norm:
        od_s, oi_s = norm.split('/', 1)
        return od_s.strip(), oi_s.strip()
    val = parse_decimal_opt(norm)
    if val is None:
        return None, None
    # Si es binocular (>= 45 mm), dividir simétricamente entre OD y OI como sugerencia inicial editable
    if val > DP_MONOCULAR_MAX:
        half = (val / Decimal('2')).quantize(Decimal('0.01'))
        half_str = _fmt_compact_dec(half)
        return half_str, half_str
    return norm, norm


def _fmt_compact_dec(val: Decimal) -> str:
    """Formatea un Decimal eliminando ceros decimales innecesarios (ej. 31.00 -> 31, 31.50 -> 31.5)."""
    q = val.quantize(Decimal('0.01'))
    s = f"{q:.2f}".rstrip('0').rstrip('.')
    return s or '0'


def format_diopter(
    value: Any,
    *,
    explicit_plus: bool = True,
    zero_as_empty: bool = False,
    empty_placeholder: str = '---',
) -> str:
    """Formatea una potencia dióptrica con signo óptico explícito (+1.25, -0.75, 0.00 o '---')."""
    try:
        dec = parse_decimal_opt(value)
    except OptometryClinicalValidationError:
        return empty_placeholder
    if dec is None:
        return empty_placeholder
    q = dec.quantize(Decimal('0.01'))
    if q == Decimal('0.00'):
        return empty_placeholder if zero_as_empty else '0.00'
    if q > 0 and explicit_plus:
        return f"+{q:.2f}"
    return f"{q:.2f}"


def format_rx_table_row(
    eye_code: Optional[str],
    sphere: Any,
    cylinder: Any,
    axis: Any,
    add_power: Any,
    visual_acuity: Optional[str],
    *,
    empty_placeholder: str = '---',
) -> List[str]:
    """Construye una fila estandarizada `[OJO, ESF, CIL, EJE, ADD, AV]` para tablas PDF y vistas.

    Garantiza que:
    - Toda potencia positiva lleve signo `+` explícito (`+1.25`) y dos decimales.
    - Si no hay cilindro (`None` o `0.00`), la celda `CIL` y el `EJE` huérfano se impriman como `'---'`.
    - Ninguna celda activa/inactiva quede en blanco (`''`), evitando ambigüedad o alteración en óptica.
    """
    code = (eye_code or '').strip().upper() or empty_placeholder
    try:
        cyl_dec = parse_decimal_opt(cylinder)
    except OptometryClinicalValidationError:
        cyl_dec = None

    has_cylinder = cyl_dec is not None and cyl_dec != Decimal('0.00')
    esf_cell = format_diopter(sphere, explicit_plus=True, zero_as_empty=False, empty_placeholder=empty_placeholder)
    cil_cell = (
        format_diopter(cyl_dec, explicit_plus=True, zero_as_empty=True, empty_placeholder=empty_placeholder)
        if has_cylinder
        else empty_placeholder
    )

    eje_cell = empty_placeholder
    if has_cylinder:
        try:
            ax_int = parse_int_opt(axis)
            if ax_int is not None:
                ax_norm = 180 if ax_int == 0 else ax_int
                if 1 <= ax_norm <= 180:
                    eje_cell = f"{ax_norm}°"
        except OptometryClinicalValidationError:
            eje_cell = empty_placeholder

    add_cell = format_diopter(add_power, explicit_plus=True, zero_as_empty=True, empty_placeholder=empty_placeholder)
    av_clean = (visual_acuity or '').strip()
    av_cell = av_clean if av_clean else empty_placeholder

    return [code, esf_cell, cil_cell, eje_cell, add_cell, av_cell]
