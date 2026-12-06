"""IP-3.2.1 internal-pressure straight-pipe thickness."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .exact import decimal_display, decimal_exact
from fractions import Fraction
from .ip32_coefficient import CoefficientY, SteelFamily, TemperatureUnit, lookup_y
from .pl1_scope import _measurement

def calculate_straight_pipe_allowances(*, unit, mechanical_feature, corrosion, erosion, depth=None, machining_minus_tolerance=None) -> Fraction:
    """See the public API and extraction documentation."""
    defaults = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:24:31'), _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:24:34')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:24:53'), _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:24:56'))}
    if unit not in defaults:
        raise ValueError('unit must be mm or in')
    if mechanical_feature not in ('none', 'thread', 'machined_cut'):
        raise ValueError('Unknown mechanical feature')
    corrosion = _measurement(corrosion, _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:29:40'), 0)
    erosion = _measurement(erosion, _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:30:36'), 0)
    if corrosion is None or erosion is None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:32:25'))
    cut = _measurement(depth, 'feature depth', 0)
    tolerance = _measurement(machining_minus_tolerance, 'machining tolerance', 0)
    if tolerance is not None and mechanical_feature != 'machined_cut':
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:36:25'))
    if mechanical_feature == 'none':
        if cut is not None:
            raise ValueError('Feature depth requires a thread or machined cut')
        return corrosion + erosion
    if cut is None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:42:25'))
    if mechanical_feature == 'machined_cut':
        cut += defaults[unit] if tolerance is None else tolerance
    return corrosion + erosion + cut

@owned_record
@dataclass(frozen=True)
class StraightPipeInput:
    """See the public API and extraction documentation."""
    internal_gauge_pressure: Decimal
    outside_diameter: Decimal
    allowable_stress: Decimal
    quality_factor: Decimal
    material_factor: Decimal
    mechanical_allowance: Decimal
    corrosion_allowance: Decimal
    erosion_allowance: Decimal
    steel_family: SteelFamily
    temperature: Decimal
    temperature_unit: TemperatureUnit
    selected_minimum_wall: Decimal | None = None
    selected_nominal_wall: Decimal | None = None
    manufacturer_minus_tolerance: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class StraightPipeResult:
    status: str
    pressure_ratio: Decimal
    pressure_design_wall: Decimal | None
    allowance: Decimal
    required_minimum_wall: Decimal | None
    selected_minimum_wall: Decimal | None
    margin: Decimal | None
    coefficient: CoefficientY
    special_considerations: tuple[str, ...] = ()
    edition: str = 'B31.12-2014'
    clauses: tuple[str, ...] = ('IP-3.2(a)', 'IP-3.2.1')
    equations: tuple[str, ...] = (_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:83:34'), '3a')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:84:20')
    exact_pressure_design_wall: Fraction | None = None
    exact_required_minimum_wall: Fraction | None = None
    exact_margin: Fraction | None = None
    exact_selected_minimum_wall: Fraction | None = None

def _validate_straight_pipe_input(request, *, pending_fields=()):
    """Validate supplied fields; only a lookup may withhold its named scalar.

    Pending fields are explicit None, never numerical stand-ins. The public
    calculator permits no pending fields and cannot produce a result from them.
    """
    if type(request) is not StraightPipeInput:
        raise ValueError('request must be a native StraightPipeInput')
    pending = frozenset(pending_fields)
    if not pending <= {'quality_factor', 'material_factor', 'allowable_stress'}:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:101:25'))
    for field in fields(request):
        if field.name in {'steel_family', 'temperature', 'temperature_unit'}:
            continue
        value = getattr(request, field.name)
        if value is None and field.name in pending:
            continue
        if value is None and field.default is None:
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{field.name} must be a finite nonnegative Decimal')
    if any((value <= 0 for name in ('outside_diameter', 'allowable_stress', 'quality_factor', 'material_factor') if (value := getattr(request, name)) is not None)):
        raise ValueError('Diameter, allowable stress and both factors must be positive')
    coefficient = lookup_y(request.steel_family, request.temperature, request.temperature_unit)
    nominal = request.selected_nominal_wall
    tolerance = request.manufacturer_minus_tolerance
    selected = request.selected_minimum_wall
    if (nominal is None) != (tolerance is None):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:120:25'))
    if nominal is not None and (selected is not None or nominal <= 0 or tolerance >= nominal):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:122:25'))
    return coefficient

def calculate_straight_pipe(request: StraightPipeInput, *, equation='3a') -> StraightPipeResult:
    """Evaluate the selected printed equation with wall after minus tolerance."""
    return _calculate_straight_pipe(request, equation=equation)

def _allowance_decimal(value):
    """Project a structured exact value onto the legacy Decimal input shape."""
    try:
        return decimal_exact(value)
    except ValueError:
        return decimal_display(value)

def _structured_allowance_components(inputs):
    total = calculate_straight_pipe_allowances(**inputs)
    corrosion, erosion = (Fraction(inputs['corrosion']), Fraction(inputs['erosion']))
    return (total - corrosion - erosion, corrosion, erosion)

def _calculate_straight_pipe(request, *, equation='3a', allowance_components=None):
    """Shared arithmetic; structured rationals retain authority over projections."""
    if equation not in ('3a', '3b'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:148:25'))
    coefficient = _validate_straight_pipe_input(request)
    nominal = request.selected_nominal_wall
    tolerance = request.manufacturer_minus_tolerance
    selected = request.selected_minimum_wall
    pressure = Fraction(request.internal_gauge_pressure)
    effective_stress = Fraction(request.allowable_stress) * Fraction(request.quality_factor) * Fraction(request.material_factor)
    ratio = pressure / effective_stress
    y = coefficient.exact_value
    pressure_coefficient = y if equation == '3a' else 1 - y
    denominator = 2 * (effective_stress + pressure * pressure_coefficient)
    numerator = pressure * Fraction(request.outside_diameter)
    names = ('mechanical_allowance', 'corrosion_allowance', 'erosion_allowance')
    if allowance_components is None:
        allowance = sum((Fraction(getattr(request, name)) for name in names))
    else:
        if type(allowance_components) is not tuple or len(allowance_components) != 3 or any((type(value) is not Fraction or value < 0 for value in allowance_components)):
            raise ValueError('Structured allowance components require three nonnegative Fractions')
        if any((getattr(request, name) != _allowance_decimal(value) for name, value in zip(names, allowance_components))):
            raise ValueError('Structured allowances differ from their legacy Decimal projections')
        allowance = sum(allowance_components)
    special = tuple((reason for reason, triggered in (('pressure_ratio_above_0.385', pressure > effective_stress * Fraction(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:171:78'), _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:171:81'))), ('design_wall_at_least_diameter_over_6', _piping_reference_rc3('rc3:b3112.ip32_straight_pipe:172:49') * pressure >= denominator)) if triggered))
    selected_exact = Fraction(nominal) - Fraction(tolerance) if nominal is not None else None if selected is None else Fraction(selected)
    selected = None if selected_exact is None else decimal_display(selected_exact)
    if special:
        return StraightPipeResult('special_design_required', decimal_display(ratio), None, decimal_display(allowance), None, selected, None, coefficient, special, equations=(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:178:89'), equation), exact_selected_minimum_wall=selected_exact)
    design_wall = numerator / denominator
    required = design_wall + allowance
    margin = None if selected_exact is None else selected_exact - required
    status = 'calculated' if margin is None else 'wall_meets' if margin >= 0 else 'wall_below'
    return StraightPipeResult(status, decimal_display(ratio), decimal_display(design_wall), decimal_display(allowance), decimal_display(required), selected, None if margin is None else decimal_display(margin), coefficient, equations=(_piping_reference_rc3('rc3:b3112.ip32_straight_pipe:186:53'), equation), exact_pressure_design_wall=design_wall, exact_required_minimum_wall=required, exact_margin=margin, exact_selected_minimum_wall=selected_exact)

def validate_stored_case(case):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    if case.get('wrapper') != 'review_ip_straight_pipe':
        return
    inputs = case.get('inputs')
    if not isinstance(inputs, Mapping) or inputs.get('allowance_inputs') is None:
        return
    from .codec import native_codec
    from .pl371_pressure import PipelinePerformanceBasis
    from .ip32_coefficient import _thick_wall_y
    payload = case.get('result')
    allowed = _piping_reference('b3112.ip32_straight_pipe:204:14')
    if case.get('args') or case.get('provider_bindings') or case.get('clause_id') not in {'IP-3.2', 'IP-3.2.1'} or (not isinstance(payload, Mapping)) or set(inputs) - allowed or (inputs.get('equation', '3a') not in {'3a', '3b'}) or (not isinstance(inputs.get('quality_inputs'), Mapping)) or (not isinstance(inputs.get('pipe_inputs'), Mapping)) or (not isinstance(inputs['allowance_inputs'], Mapping)):
        raise ValueError('Stored structured straight-pipe case has invalid input/result shape')
    values = dict(inputs['pipe_inputs'])
    names = ('mechanical_allowance', 'corrosion_allowance', 'erosion_allowance')
    if set(names).intersection(values) or 'quality_factor' in values:
        raise ValueError('Stored pipe combines direct and lookup-supplied allowances/quality')
    components = _structured_allowance_components(inputs['allowance_inputs'])
    total = sum(components)
    allowance_review = payload.get('allowance_review')
    if not isinstance(allowance_review, Mapping) or type(allowance_review.get('allowance')) is not Fraction or allowance_review['allowance'] != total or (allowance_review.get('unit') != inputs['allowance_inputs']['unit']):
        raise ValueError('Stored structured allowance result differs from its exact input/components')
    values.update({name: _allowance_decimal(value) for name, value in zip(names, components)})
    quality = payload.get('quality_review')
    if inputs.get('quality_basis') not in {'casting', 'basic_weld_joint', 'increased_weld_joint'} or payload.get('quality_basis') != inputs['quality_basis'] or (not isinstance(quality, Mapping)) or ('factor' not in quality):
        raise ValueError('Stored pipe quality lookup lacks its declared role/result')
    factor = quality['factor']
    if factor is not None and (type(factor) is not Fraction or factor <= 0):
        raise ValueError('Stored pipe quality factor must be a positive Fraction or pending')
    values['quality_factor'] = None if factor is None else decimal_display(factor)
    pending = ['quality_factor'] if factor is None else []
    status = quality.get('status') if factor is None else None
    table, query = (inputs.get('performance_table'), inputs.get('performance_inputs'))
    if (table is None) != (query is None):
        raise ValueError('Stored pipe performance table/query must be supplied together')
    if table is not None:
        performance = payload.get('performance_review')
        if table not in {'IX-5B', 'IX-5C'} or not isinstance(query, Mapping) or 'material_factor' in values or (inputs.get('pressure_unit') != 'psig') or (not isinstance(performance, Mapping)) or ('basis' not in performance):
            raise ValueError('Stored pipe performance factor conflicts with its source/units')
        basis = performance['basis']
        if basis is None:
            pending.append('material_factor')
            values['material_factor'] = None
            if status is None:
                status = performance.get('status')
        else:
            if type(basis) is not PipelinePerformanceBasis or table not in {'IX-5B', 'IX-5C'} or basis.table_label != table or (type(basis.value) is not Fraction) or (basis.value <= 0) or (performance.get('status') != 'table_conditions_met'):
                raise ValueError('Stored pipe performance factor has wrong table/role/value')
            values['material_factor'] = decimal_exact(basis.value)
    elif payload.get('performance_review') is not None:
        raise ValueError('Stored pipe contains an unused performance lookup')
    if inputs.get('stress_inputs') is not None:
        stress = payload.get('stress_review')
        if not isinstance(inputs['stress_inputs'], Mapping) or 'allowable_stress' in values or inputs.get('pressure_unit') != 'psig' or (not isinstance(stress, Mapping)) or ('allowable_stress_psi' not in stress):
            raise ValueError('Stored pipe stress conflicts with its source/units')
        values['allowable_stress'] = stress['allowable_stress_psi']
        if values['allowable_stress'] is None:
            pending.append('allowable_stress')
            if status is None:
                status = stress.get('status')
    elif payload.get('stress_review') is not None:
        raise ValueError('Stored pipe contains an unused stress lookup')
    request = StraightPipeInput(**values)
    if pending:
        _validate_straight_pipe_input(request, pending_fields=pending)
        if payload.get('calculation') is not None or not isinstance(status, str) or (not status) or (payload.get('status') != status) or (payload.get('thick_wall_coefficient_review') is not None):
            raise ValueError('Stored pending pipe contradicts its supplied data/lookup states')
        return
    expected = _calculate_straight_pipe(request, equation=inputs.get('equation', '3a'), allowance_components=components)
    if payload.get('status') != expected.status or native_codec().dumps(payload.get('calculation')) != native_codec().dumps(expected):
        raise ValueError('Stored pipe calculation differs from its exact structured allowances')
    maximum = inputs.get('maximum_inside_diameter')
    thick = payload.get('thick_wall_coefficient_review')
    if maximum is not None and 'design_wall_at_least_diameter_over_6' in expected.special_considerations:
        value = _thick_wall_y(inside_diameter=maximum, outside_diameter=request.outside_diameter, allowance=total)
        if not isinstance(thick, Mapping) or thick.get('coefficient') != value:
            raise ValueError('Stored thick-wall coefficient differs from its exact allowance')
    elif thick is not None:
        raise ValueError('Stored pipe has an unused thick-wall coefficient review')
