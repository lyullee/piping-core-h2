"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import Enum
from fractions import Fraction
from math import isqrt
from .exact import decimal_display, decimal_exact

class GasketStyle(str, Enum):
    RAISED_FACE = 'raised_face'
    FLAT_FACE = 'flat_face'
    RING_JOINT = 'ring_joint'
    FULLY_RETAINED = 'fully_retained'

@owned_record
@dataclass(frozen=True)
class BlankResult:
    pressure_wall: Decimal
    required_wall: Decimal
    diameter_used: Decimal
    diameter_basis: str
    margin: Decimal | None
    status: str
    clause: str = 'IP-3.6.3'
    equation: str = '15'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip36_blank:34:20')

def _validate_blank_inputs(*, style: GasketStyle, pressure: Decimal, allowable_stress: Decimal, quality_factor: Decimal, material_factor: Decimal, allowance: Decimal, gasket_inside_diameter: Decimal | None=None, gasket_pitch_diameter: Decimal | None=None, selected_minimum_wall: Decimal | None=None, pending_material=False):
    """Validate supplied data even when a material lookup is still pending."""
    style = coerce_enum(GasketStyle, style, field='style')
    inside = style in (GasketStyle.RAISED_FACE, GasketStyle.FLAT_FACE)
    basis = 'gasket_inside_diameter' if inside else 'gasket_pitch_diameter'
    diameter = gasket_inside_diameter if inside else gasket_pitch_diameter
    quantities = {'pressure': pressure, 'allowance': allowance, 'allowable_stress': allowable_stress, 'quality_factor': quality_factor, 'material_factor': material_factor}
    for name, value in (('gasket_inside_diameter', gasket_inside_diameter), ('gasket_pitch_diameter', gasket_pitch_diameter)):
        if name == basis or value is not None:
            quantities[name] = value
    if selected_minimum_wall is not None:
        quantities['selected_minimum_wall'] = selected_minimum_wall
    for name, value in quantities.items():
        if name == 'material_factor' and value is None and pending_material:
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and name not in {'pressure', 'allowance'}):
            raise ValueError(f'Invalid {name}')
    return (diameter, basis)

def calculate_blank(*, style: GasketStyle, pressure: Decimal, allowable_stress: Decimal, quality_factor: Decimal, material_factor: Decimal, allowance: Decimal, gasket_inside_diameter: Decimal | None=None, gasket_pitch_diameter: Decimal | None=None, selected_minimum_wall: Decimal | None=None) -> BlankResult:
    """Use consistent units; decide the wall comparison before display rounding."""
    diameter, basis = _validate_blank_inputs(style=style, pressure=pressure, allowable_stress=allowable_stress, quality_factor=quality_factor, material_factor=material_factor, allowance=allowance, gasket_inside_diameter=gasket_inside_diameter, gasket_pitch_diameter=gasket_pitch_diameter, selected_minimum_wall=selected_minimum_wall)
    radicand = Fraction(diameter) ** 2 * 3 * Fraction(pressure) / (16 * Fraction(allowable_stress) * Fraction(quality_factor) * Fraction(material_factor))
    numerator, denominator = (isqrt(radicand.numerator), isqrt(radicand.denominator))
    rational_root = Fraction(numerator, denominator) if numerator * numerator == radicand.numerator and denominator * denominator == radicand.denominator else None

    def display(value):
        try:
            return decimal_exact(value)
        except ValueError:
            return decimal_display(value)
    with localcontext(Context(prec=34)):
        wall = display(rational_root) if rational_root is not None else decimal_display(radicand).sqrt()
        required = display(rational_root + Fraction(allowance)) if rational_root is not None else wall + allowance
        margin, status = (None, 'calculated')
        if selected_minimum_wall is not None:
            available = Fraction(selected_minimum_wall) - Fraction(allowance)
            met = available >= 0 and available * available >= radicand
            status = 'wall_meets' if met else 'wall_below'
            if rational_root is not None:
                margin = display(available - rational_root)
            elif available >= 0:
                margin = decimal_display(available * available - radicand) / (decimal_display(available) + wall)
            else:
                margin = decimal_display(available) - wall
    return BlankResult(wall, required, diameter, basis, margin, status)

def validate_stored_case(case):
    """Recompute the local blank decision; source authority remains external."""
    if case.get('wrapper') != 'calculate_ip_permanent_blank':
        return
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    from .pl371_pressure import PipelinePerformanceBasis
    inputs, payload = (case.get('inputs'), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(payload, Mapping) or case.get('args') or case.get('provider_bindings') or (case.get('clause_id') != 'IP-3.6.3'):
        raise ValueError('Stored blank case has invalid input/result shape or source selector')
    values = dict(inputs)
    table, query = (values.pop('performance_table', None), values.pop('performance_inputs', None))
    unit = values.pop('pressure_unit', None)
    if set(values) - set(signature(calculate_blank).parameters):
        raise ValueError('Stored blank contains unknown calculation inputs')
    if (table is None) != (query is None):
        raise ValueError('Stored blank performance table/query must be supplied together')
    performance = payload.get('performance_review')
    if table is not None:
        if 'material_factor' in values or unit != 'psig' or (not isinstance(performance, Mapping)) or ('basis' not in performance):
            raise ValueError('Stored blank performance lookup has conflicting factor or missing unit/result')
        _validate_blank_inputs(**values, material_factor=None, pending_material=True)
        basis = performance['basis']
        if basis is None:
            pending = _piping_reference('b3112.ip36_blank:139:22')
            if payload.get('review') is not None or payload.get('status') != performance.get('status') or performance.get('status') not in pending:
                raise ValueError('Stored pending blank contradicts its performance result')
            return
        if type(basis) is not PipelinePerformanceBasis or basis.table_label != table or table not in {'IX-5B', 'IX-5C'} or (not isinstance(basis.value, Fraction)) or (basis.value <= 0) or (performance.get('status') != 'table_conditions_met'):
            raise ValueError('Stored blank material factor has invalid source role/value')
        values['material_factor'] = decimal_exact(basis.value)
    elif performance is not None:
        raise ValueError('Stored blank has an unused performance result')
    if native_codec().dumps(payload.get('review')) != native_codec().dumps(calculate_blank(**values)):
        raise ValueError('Stored blank result contradicts its input and exact local comparison')
