"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from bisect import bisect_right
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from .material_schema import curve_schema

@owned_record
@dataclass(frozen=True)
class RatedPressure:
    condition_pressure: Decimal
    pressure_rating: Decimal

@owned_record
@dataclass(frozen=True)
class StressRatio:
    value: Decimal
    terms: tuple[tuple[str, Decimal], ...]
    governing_notes: tuple[str, ...]
    figure_id: str = 'GR-2.1.2-2'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:25:20')
    edition: str = 'B31.12-2014'

@owned_record
@dataclass(frozen=True)
class TemperatureReduction:
    stress_ratio: Decimal
    reduction_c: Decimal
    method: str
    pdf_x: float
    pdf_top: float
    figure_id: str = 'GR-2.1.2-2'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:38:20')
    reduction_f: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class ReducedTemperatureReview:
    status: str
    reduced_minimum: Decimal | None
    reduction: TemperatureReduction | None
    missing_conditions: tuple[str, ...] = ()
    failed_conditions: tuple[str, ...] = ()
    clause_id: str = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:50:21')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:51:20')
    hydrostatic_test_met: bool | None = None
    safeguards_required: bool | None = None
    safeguards_met: bool | None = None

@owned_record
@dataclass(frozen=True)
class LowTemperatureImpactReview:
    status: str
    threshold: Decimal
    temperature_unit: str
    clause_id: str = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:63:21')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:64:20')
    exception_reference: str = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:65:31')
    exception_pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:66:30')
LOW_TEMPERATURE_LIMITS = {'C': Decimal(-_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:69:40')), 'F': Decimal(-_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:69:59'))}

def review_note_5_tests(*, design_minimum, test_temperature=None, column_b3_applies=None, base_metal_suitable=None, weld_deposits_suitable=None, haz_suitable=None):
    """See the public API and extraction documentation."""
    for name, value in (('design_minimum', design_minimum), ('test_temperature', test_temperature)):
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
            raise ValueError(f'{name} must be a finite Decimal or None')
    checks = {'column_b3_applies': column_b3_applies, 'base_metal_suitable': base_metal_suitable, 'weld_deposits_suitable': weld_deposits_suitable, 'haz_suitable': haz_suitable}
    if any((value is not None and type(value) is not bool for value in checks.values())):
        raise ValueError('Note (5) applicability and suitability evidence must be bool or None')
    checks['test_at_or_below_design_minimum'] = None if None in (design_minimum, test_temperature) else test_temperature <= design_minimum
    values = checks.values()
    applies = False if False in values else None if None in values else True
    return {'exception_applies': applies, 'checks': checks, 'test_temperature': test_temperature}

def review_low_temperature_impact(*, design_minimum: Decimal, temperature_unit: str, note_5_exception_applies: bool | None=None) -> LowTemperatureImpactReview:
    """Review the below-threshold branch using an independently evaluated exception."""
    if type(temperature_unit) is not str or temperature_unit not in LOW_TEMPERATURE_LIMITS:
        raise ValueError('Use C or F')
    if not isinstance(design_minimum, Decimal) or not design_minimum.is_finite():
        raise ValueError('design_minimum must be a finite Decimal')
    if note_5_exception_applies is not None and type(note_5_exception_applies) is not bool:
        raise ValueError('note_5_exception_applies must be bool or None')
    threshold = LOW_TEMPERATURE_LIMITS[temperature_unit]
    if design_minimum >= threshold:
        status = 'outside_clause_branch'
    else:
        status = {None: 'exception_evidence_required', False: 'impact_testing_required', True: 'documented_exception_applies'}[note_5_exception_applies]
    return LowTemperatureImpactReview(status, threshold, temperature_unit)

def _bezier(points, t):
    while len(points) > 1:
        points = [tuple((a + (b - a) * t for a, b in zip(left, right, strict=True))) for left, right in zip(points, points[1:])]
    return points[0]

def _read_axis(axis, x):
    index = min(bisect_right([mark['x'] for mark in axis], x), len(axis) - 1)
    left, right = axis[index - 1:index + 1]
    value = left['value'] + (right['value'] - left['value']) * (x - left['x']) / (right['x'] - left['x'])
    return Decimal(str(round(value, _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:126:36'))))

def _exact_ratio(stress_ratio, exact_stress_ratio=None):
    from fractions import Fraction
    from .exact import decimal_display
    if not isinstance(stress_ratio, Decimal) or not stress_ratio.is_finite() or stress_ratio < 0:
        raise ValueError('stress_ratio must be a finite nonnegative Decimal')
    if exact_stress_ratio is None:
        return Fraction(stress_ratio)
    if type(exact_stress_ratio) is not Fraction or exact_stress_ratio < 0:
        raise ValueError('exact_stress_ratio must be a nonnegative native Fraction or None')
    if Fraction(stress_ratio) != exact_stress_ratio:
        precision = max(34, len(stress_ratio.as_tuple().digits))
        if decimal_display(exact_stress_ratio, precision=precision) != stress_ratio:
            raise ValueError('stress_ratio display contradicts exact_stress_ratio')
        for boundary in (Fraction(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:142:34'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:142:37')), Fraction(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:142:51'))):
            if (Fraction(stress_ratio) > boundary) - (Fraction(stress_ratio) < boundary) != (exact_stress_ratio > boundary) - (exact_stress_ratio < boundary):
                raise ValueError('stress_ratio display loses an applicability boundary')
    return exact_stress_ratio

def _axis_fraction(axis, x):
    from fractions import Fraction
    index = min(max(bisect_right([Fraction(str(mark['x'])) for mark in axis], x), 1), len(axis) - 1)
    left, right = axis[index - 1:index + 1]
    lx, rx = (Fraction(str(left['x'])), Fraction(str(right['x'])))
    lv, rv = (Fraction(str(left['value'])), Fraction(str(right['value'])))
    return lv + (rv - lv) * (x - lx) / (rx - lx)

def _split_bezier(points, t):
    levels = [tuple(points)]
    while len(levels[-1]) > 1:
        levels.append(tuple((tuple((a + (b - a) * t for a, b in zip(left, right))) for left, right in zip(levels[-1], levels[-1][1:]))))
    return (tuple((level[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:163:23')] for level in levels)), tuple((level[-_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:163:61')] for level in reversed(levels))))

def _temperature_reduction_data(stress_ratio, *, curve, exact_stress_ratio=None):
    """See the public API and extraction documentation."""
    from fractions import Fraction as F
    from .exact import decimal_display
    from .provenance import SourceSnapshot, provenance_sha256
    curve_schema(curve)
    ratio = _exact_ratio(stress_ratio, exact_stress_ratio)
    if not F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:173:13'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:173:16')) <= ratio <= 1:
        raise ValueError('stress_ratio must be between 0.3 and 1.0')
    axes = curve['axes']
    c_axis = axes['temperature_reduction_c']
    f_axis = axes.get('temperature_reduction_f')
    first = tuple((F(str(v)) for v in curve['path'][0][1]))
    end = tuple((F(str(v)) for v in curve['path'][-1][-1]))
    if ratio in (F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:178:19'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:178:22')), F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:178:29'))):
        mark = c_axis[0] if ratio == 1 else c_axis[-1]
        x = F(str(mark['x']))
        c = F(str(mark['value']))
        top = next((F(str(mark['top'])) for mark in axes['stress_ratio'] if F(str(mark['value'])) == ratio))
        x_bounds = (x, x)
        c_bounds = (c, c)
        pdf_x = x
        method = 'printed_endpoint'
    else:
        top = first[1] + (1 - ratio) / F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:185:39'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:185:42')) * (end[1] - first[1])
        start = first
        for operator, *raw in curve['path'][1:]:
            points = [tuple((F(str(v)) for v in point)) for point in raw]
            if operator == 'v':
                points.insert(0, start)
            controls = (start, *points)
            if top <= points[-1][1]:
                break
            start = points[-1]
        if len(controls) == 2:
            low = high = (top - controls[0][1]) / (controls[-1][1] - controls[0][1])
        else:
            low, high = (F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:198:26')), F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:198:32')))
            for _ in range(80):
                middle = (low + high) / 2
                value = _bezier(controls, middle)[1]
                if value == top:
                    low = high = middle
                    break
                if value < top:
                    low = middle
                else:
                    high = middle
        midpoint = _bezier(controls, (low + high) / 2)
        if low == high:
            hull = (midpoint,)
        else:
            left, _ = _split_bezier(controls, high)
            _, hull = _split_bezier(left, low / high)
        pdf_x = midpoint[0]
        anchor = F(str(c_axis[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:217:30')]['x']))
        span = F(str(c_axis[-_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:217:62')]['x'])) - anchor
        calibrate = lambda x: anchor + (x - first[0]) / (end[0] - first[0]) * span
        x_bounds = (calibrate(min((p[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:219:36')] for p in hull))), calibrate(max((p[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:219:72')] for p in hull))))
        c_bounds = tuple((_axis_fraction(c_axis, x) for x in x_bounds))
        method = 'pdf_vector'
    f_bounds = tuple((_axis_fraction(f_axis, x) for x in x_bounds)) if f_axis else None

    def display(bounds):
        with localcontext(Context(prec=50)):
            return decimal_display(sum(bounds) / 2, precision=50).quantize(Decimal(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:225:81')))
    reading = TemperatureReduction(stress_ratio, display(c_bounds), method, float(pdf_x), float(top), reduction_f=display(f_bounds) if f_bounds else None)
    basis = SourceSnapshot(dict(stress_ratio=ratio, reduction_c_bounds=c_bounds, reduction_f_bounds=f_bounds, calibrated_x_bounds=x_bounds, method=method, figure_id='GR-2.1.2-2', pdf_page=38, curve_sha256=provenance_sha256(curve), numerical_enclosure_only=True, graph_source_uncertainty='not_qualified'))
    return (reading, basis)

def read_temperature_reduction(stress_ratio: Decimal, *, curve: dict, exact_stress_ratio=None) -> TemperatureReduction:
    """Read endpoints/vector with context-independent arithmetic; DTO numbers are display readings."""
    return _temperature_reduction_data(stress_ratio, curve=curve, exact_stress_ratio=exact_stress_ratio)[0]

def temperature_reduction_basis(stress_ratio: Decimal, *, curve: dict, exact_stress_ratio=None):
    """Return lossless numerical bounds, separate from unqualified graph/source uncertainty."""
    return _temperature_reduction_data(stress_ratio, curve=curve, exact_stress_ratio=exact_stress_ratio)[1]

def calculate_stress_ratio(*, nominal_pressure_stress: Decimal, combined_longitudinal_stress: Decimal, allowable_stress: Decimal, rated_pressure: RatedPressure | None) -> StressRatio:
    """See the public API and extraction documentation."""
    pairs = _validated_stress_ratio_pairs(nominal_pressure_stress=nominal_pressure_stress, combined_longitudinal_stress=combined_longitudinal_stress, allowable_stress=allowable_stress, rated_pressure=rated_pressure)
    basis = _exact_stress_ratio_basis(pairs)
    values = _stress_ratio_decimal_terms(pairs, basis['terms'])
    terms = tuple(((label, value) for (label, _, _), value in zip(pairs, values)))
    return StressRatio(max(values), terms, basis['governing_notes'])

def _validated_stress_ratio_pairs(*, nominal_pressure_stress, combined_longitudinal_stress, allowable_stress, rated_pressure):
    """Retain the original native/physical input contract before exact division."""
    if rated_pressure is not None and type(rated_pressure) is not RatedPressure:
        raise ValueError('rated_pressure requires RatedPressure or None')
    inputs = [('nominal_pressure_stress', nominal_pressure_stress, False), ('combined_longitudinal_stress', combined_longitudinal_stress, False), ('allowable_stress', allowable_stress, True)]
    if rated_pressure is not None:
        inputs.extend([('condition_pressure', rated_pressure.condition_pressure, False), ('pressure_rating', rated_pressure.pressure_rating, True)])
    for name, value, positive in inputs:
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (positive and value == 0):
            requirement = 'positive' if positive else 'nonnegative'
            raise ValueError(f'{name} must be a finite {requirement} Decimal')
    pairs = [('a(1)', nominal_pressure_stress, allowable_stress)]
    if rated_pressure is not None:
        pairs.append(('a(2)', rated_pressure.condition_pressure, rated_pressure.pressure_rating))
    pairs.append(('a(3)', combined_longitudinal_stress, allowable_stress))
    return tuple(pairs)

def _exact_stress_ratio_basis(pairs):
    from fractions import Fraction
    from .provenance import SourceSnapshot
    terms = tuple(((label, Fraction(numerator) / Fraction(denominator)) for label, numerator, denominator in pairs))
    maximum = max((value for _, value in terms))
    return SourceSnapshot(dict(value=maximum, terms=terms, governing_notes=tuple((label for label, value in terms if value == maximum)), figure_id='GR-2.1.2-2', pdf_page=38, edition='B31.12-2014'))

def calculate_exact_stress_ratio(*, nominal_pressure_stress, combined_longitudinal_stress, allowable_stress, rated_pressure):
    """Return lossless Fraction terms/value for engineering comparisons and reuse."""
    return _exact_stress_ratio_basis(_validated_stress_ratio_pairs(nominal_pressure_stress=nominal_pressure_stress, combined_longitudinal_stress=combined_longitudinal_stress, allowable_stress=allowable_stress, rated_pressure=rated_pressure))

def _stress_ratio_decimal_terms(pairs, exact_terms):
    from fractions import Fraction
    from .exact import decimal_exact, decimal_display
    with localcontext(Context(prec=34)):
        legacy = tuple((numerator / denominator for _, numerator, denominator in pairs))
    fixed = []
    for value, (_, exact) in zip(legacy, exact_terms):
        if Fraction(value) == exact:
            fixed.append(value)
        else:
            try:
                fixed.append(decimal_exact(exact))
            except ValueError:
                fixed.append(None)
    precision = 34
    boundaries = (Fraction(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:311:38'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:311:40')), Fraction(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:311:53')))
    sign = lambda a, b: (a > b) - (a < b)
    while True:
        values = tuple((value if value is not None else decimal_display(exact, precision=precision) for value, (_, exact) in zip(fixed, exact_terms)))
        fractions = tuple((Fraction(value) for value in values))
        if all((sign(value, boundary) == sign(exact, boundary) for value, (_, exact) in zip(fractions, exact_terms) for boundary in boundaries)) and all((sign(fractions[i], fractions[j]) == sign(exact_terms[i][1], exact_terms[j][1]) for i in range(len(values)) for j in range(len(values)))):
            return values
        precision *= 2

def validate_stress_ratio_stored_result(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'calculate_stress_ratio':
        return
    from collections.abc import Mapping
    from inspect import signature
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256
    p = case.get('result')
    if not isinstance(p, Mapping) or not isinstance(p.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored stress ratio requires its native material assessment')
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    bound = signature(calculate_stress_ratio).bind(**dict(arguments['inputs']))
    bound.apply_defaults()
    calls = p.get('native_calls')
    if not isinstance(calls, tuple) or len(calls) != 1 or type(calls[0]) is not MaterialNativeCall or (calls[0].name != 'calculate_stress_ratio') or (provenance_sha256(calls[0].arguments) != provenance_sha256(bound.arguments)):
        raise ValueError('Stored stress ratio native inputs differ from original invocation')
    expected = calculate_stress_ratio(**bound.arguments)
    basis = calculate_exact_stress_ratio(**bound.arguments)
    if provenance_sha256(p.get('ratio')) != provenance_sha256(expected) or provenance_sha256(calls[0].result) != provenance_sha256(expected) or provenance_sha256(p.get('exact_ratio_basis')) != provenance_sha256(basis):
        raise ValueError('Stored stress ratio native fields or exact basis contradict inputs')

def review_reduced_minimum(*, baseline: Decimal, design_minimum: Decimal, temperature_unit: str, nominal_wall: Decimal, wall_unit: str, stress_ratio: Decimal, curve: dict, hydrostatic_test_ratio: Decimal | None, safeguarded: bool | None, exact_stress_ratio=None) -> ReducedTemperatureReview:
    """See the public API and extraction documentation."""
    return _reduced_minimum_data(baseline=baseline, design_minimum=design_minimum, temperature_unit=temperature_unit, nominal_wall=nominal_wall, wall_unit=wall_unit, stress_ratio=stress_ratio, curve=curve, hydrostatic_test_ratio=hydrostatic_test_ratio, safeguarded=safeguarded, exact_stress_ratio=exact_stress_ratio)[0]

def _reduced_minimum_data(*, baseline, design_minimum, temperature_unit, nominal_wall, wall_unit, stress_ratio, curve, hydrostatic_test_ratio, safeguarded, exact_stress_ratio=None):
    from fractions import Fraction as F
    from .exact import decimal_exact, decimal_display
    from .provenance import SourceSnapshot
    curve_schema(curve)
    floors = LOW_TEMPERATURE_LIMITS
    thin_limits = {'mm': Decimal(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:368:33')), 'in': Decimal(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:368:52'))}
    if type(temperature_unit) is not str or type(wall_unit) is not str or temperature_unit not in floors or (wall_unit not in thin_limits):
        raise ValueError('Use C or F and mm or in')
    for value in (baseline, design_minimum, nominal_wall, stress_ratio):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError('Temperature, wall and ratio inputs must be finite Decimals')
    if nominal_wall <= 0 or stress_ratio < 0:
        raise ValueError('Wall must be positive and stress ratio nonnegative')
    if safeguarded is not None and type(safeguarded) is not bool:
        raise ValueError('safeguarded must be bool or None')
    if hydrostatic_test_ratio is not None and (not isinstance(hydrostatic_test_ratio, Decimal) or not hydrostatic_test_ratio.is_finite() or hydrostatic_test_ratio < 0):
        raise ValueError('hydrostatic_test_ratio must be a nonnegative finite Decimal or None')
    ratio = _exact_ratio(stress_ratio, exact_stress_ratio)
    basis = dict(stress_ratio=ratio, temperature_unit=temperature_unit, wall_unit=wall_unit, reduction_basis=None, reduced_minimum_bounds=None, numerical_enclosure_only=True, graph_source_uncertainty='not_qualified')

    def finish(review):
        return (review, SourceSnapshot(basis))
    if design_minimum < floors[temperature_unit] or ratio >= 1:
        return finish(ReducedTemperatureReview('outside_clause_branch', None, None))
    if ratio < F(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:391:17'), _piping_reference_rc3('rc3:b3112.gr21_stress_ratio:391:20')):
        return finish(ReducedTemperatureReview('outside_curve_range', None, None))
    reading, reduction_basis = _temperature_reduction_data(stress_ratio, curve=curve, exact_stress_ratio=ratio)
    basis['reduction_basis'] = reduction_basis
    bounds = reduction_basis['reduction_c_bounds' if temperature_unit == 'C' else 'reduction_f_bounds']
    if bounds is None:
        return finish(ReducedTemperatureReview('missing_temperature_axis', None, reading))
    lower, upper = (F(baseline) - bounds[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:398:38')], F(baseline) - bounds[_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:398:61')])
    basis['reduced_minimum_bounds'] = (lower, upper)
    midpoint = (lower + upper) / 2
    try:
        reduced = decimal_exact(midpoint)
    except ValueError:
        reduced = decimal_display(midpoint)
    if lower >= F(design_minimum):
        return finish(ReducedTemperatureReview('temperature_condition_not_met', reduced, reading))
    if upper >= F(design_minimum):
        return finish(ReducedTemperatureReview('graph_reading_uncertain', reduced, reading))
    conditions = {'hydrostatic_test': None if hydrostatic_test_ratio is None else hydrostatic_test_ratio >= Decimal(_piping_reference_rc3('rc3:b3112.gr21_stress_ratio:410:57'))}
    if nominal_wall > thin_limits[wall_unit]:
        conditions['external_load_safeguards'] = safeguarded
    failed = tuple((name for name, value in conditions.items() if value is False))
    missing = tuple((name for name, value in conditions.items() if value is None))
    status = 'conditions_not_met' if failed else 'evidence_required' if missing else 'conditions_met'
    return finish(ReducedTemperatureReview(status, reduced, reading, missing, failed, hydrostatic_test_met=conditions['hydrostatic_test'], safeguards_required='external_load_safeguards' in conditions, safeguards_met=conditions.get('external_load_safeguards')))

def reduced_minimum_basis(**inputs):
    """Expose exact numerical decision bounds; actual material/graph eligibility remains external."""
    return _reduced_minimum_data(**inputs)[1]

def reduced_minimum_inputs(inputs):
    """Allow the existing wrapper to consume an exact-ratio ResultRef without decimal loss."""
    from fractions import Fraction
    result = dict(inputs)
    exact = result.get('exact_stress_ratio')
    if 'stress_ratio' not in result and exact is not None:
        if type(exact) is not Fraction or exact < 0:
            raise ValueError('exact_stress_ratio must be a nonnegative native Fraction')
        pairs = (('exact', Decimal(exact.numerator), Decimal(exact.denominator)),)
        result['stress_ratio'] = _stress_ratio_decimal_terms(pairs, (('exact', exact),))[0]
    return result

def validate_reduced_temperature_stored_result(case):
    """Replay all 18 native fields and numerical bounds against original invocation/curve."""
    if case.get('wrapper') != 'review_reduced_minimum':
        return
    from collections.abc import Mapping
    from inspect import signature
    from .material_profile import PROFILE
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    if not isinstance(payload, Mapping) or not isinstance(payload.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored reduced-temperature review requires native material assessment')
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    curve = payload.get('curve_evidence')
    if sha(curve) != sha(PROFILE['datasets']['gr_stress_ratio_curve'][0]):
        raise ValueError('Stored reduced-temperature curve differs from acquired profile')
    inputs = reduced_minimum_inputs(arguments['inputs'])
    bound = signature(review_reduced_minimum).bind(curve=curve, **inputs)
    bound.apply_defaults()
    calls = payload.get('native_calls')
    if not isinstance(calls, tuple) or len(calls) != 1 or type(calls[0]) is not MaterialNativeCall or (calls[0].name != 'review_reduced_minimum') or (sha(calls[0].arguments) != sha(bound.arguments)):
        raise ValueError('Stored reduced-temperature native inputs differ from original invocation')
    expected = review_reduced_minimum(**bound.arguments)
    if sha(payload.get('review')) != sha(expected) or sha(calls[0].result) != sha(expected) or sha(payload.get('numerical_basis')) != sha(reduced_minimum_basis(**bound.arguments)):
        raise ValueError('Stored reduced-temperature result or exact numerical basis contradicts inputs')

def validate_low_temperature_stored_result(case, release, project_id):
    """Bind low-temperature/Note5 native truth and nested evidence to original inputs."""
    operation = case.get('wrapper')
    if operation not in ('review_note_5_tests', 'review_low_temperature_impact'):
        return
    from collections.abc import Mapping
    from inspect import signature
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame, validate_stored_case
    from .provenance import provenance_sha256 as sha
    payload = case.get('result')
    if not isinstance(payload, Mapping) or not isinstance(payload.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored low-temperature/Note5 review requires native material assessment')
    arguments = call_frame(operation, case['args'], case['inputs'])[0]
    inputs = dict(arguments['inputs'])
    calls = payload.get('native_calls')
    if not isinstance(calls, tuple) or len(calls) != 1 or type(calls[0]) is not MaterialNativeCall or (calls[0].name != operation):
        raise ValueError('Stored low-temperature/Note5 native call inventory differs')

    def replay(function, values):
        bound = signature(function).bind(**values)
        bound.apply_defaults()
        if sha(calls[0].arguments) != sha(bound.arguments):
            raise ValueError('Stored low-temperature/Note5 native inputs differ from original invocation')
        expected = function(**bound.arguments)
        if sha(calls[0].result) != sha(expected):
            raise ValueError('Stored low-temperature/Note5 native result contradicts original inputs')
        return expected
    children = payload.get('completed_subreviews')
    if not isinstance(children, tuple):
        raise ValueError('Stored low-temperature/Note5 child inventory must be explicit')
    if operation == 'review_note_5_tests':
        if children:
            raise ValueError('Standalone Note5 review cannot contain unrelated subreviews')
        expected = replay(review_note_5_tests, inputs)
        if any((sha(payload.get(key)) != sha(value) for key, value in expected.items())):
            raise ValueError('Stored Note5 checks or exception contradict original inputs')
        return
    details = arguments['note_5_evidence']
    if details is None:
        if children or 'note_5_review' in payload:
            raise ValueError('Summary-only low-temperature review cannot invent a Note5 child')
    else:
        if not isinstance(details, Mapping) or 'design_minimum' in details or 'note_5_exception_applies' in inputs:
            raise ValueError('Stored Note5 detail conflicts with the original low-temperature invocation')
        child = payload.get('note_5_review')
        if not isinstance(child, Mapping) or len(children) != 1 or (not isinstance(children[0], Mapping)) or (children[0].get('operation') != 'review_note_5_tests') or (sha(children[0].get('result')) != sha(child)):
            raise ValueError('Stored low-temperature Note5 child inventory or projection differs')
        child_inputs = {'design_minimum': inputs['design_minimum'], **dict(details)}
        if child_inputs.get('material_context') is None:
            child_inputs['material_context'] = payload.get('material_context')
        if payload.get('material_context') is not None and child_inputs['material_context'] is not None and (not child_inputs['material_context'].same_provenance(payload['material_context'])):
            raise ValueError('Stored parent and explicit Note5 child context differ')
        validate_stored_case(dict(wrapper='review_note_5_tests', args=(), inputs=child_inputs, result=child), release, project_id)
        inputs['note_5_exception_applies'] = child['exception_applies']
    expected = replay(review_low_temperature_impact, inputs)
    if sha(payload.get('review')) != sha(expected):
        raise ValueError('Stored low-temperature fields contradict original inputs and Note5 evidence')
