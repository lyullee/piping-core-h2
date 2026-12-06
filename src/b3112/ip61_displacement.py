"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from decimal import Context, Decimal, localcontext, MAX_EMAX, MIN_EMIN
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import isqrt
from .system_analysis import SystemAnalysisRecord, AnalysisBoundary, boundary
PI = Decimal(_piping_reference_rc3('rc3:b3112.ip61_displacement:14:13'))

@owned_record
@dataclass(frozen=True)
class ReducingBranch:
    mean_radius: Decimal
    branch_nominal_wall: Decimal
    header_nominal_wall: Decimal

@owned_record
@dataclass(frozen=True)
class DisplacementInput:
    in_plane_moment_range: Decimal
    out_of_plane_moment_range: Decimal
    torsional_moment_range: Decimal
    in_plane_sif: Decimal
    out_of_plane_sif: Decimal
    pipe_section_modulus: Decimal
    allowable_range: Decimal
    equivalent_cycles: int | None = None
    reducing_branch: ReducingBranch | None = None
    analysis_record: SystemAnalysisRecord | None = None
    analysis_case_id: str | None = None
    component_id: str | None = None

@owned_record
@dataclass(frozen=True)
class DisplacementReview:
    bending_stress_range: Decimal
    torsional_stress_range: Decimal
    displacement_stress_range: Decimal
    bending_section_modulus: Decimal
    margin: Decimal
    stress_range_meets: bool
    full_examination_required: bool | None
    equations: tuple[str, ...]
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip61_displacement:51:33')
    analysis_boundary: AnalysisBoundary = field(default_factory=lambda: boundary('local_stress_postprocessing'))

def displacement_stress(design: DisplacementInput) -> DisplacementReview:
    """Use analyzed moment ranges and consistent force, length and stress units."""
    _validate_design(design)
    scope = boundary('local_stress_postprocessing', design.analysis_record)
    mi, mo, mt, ii, io, z, allowable = map(Fraction, (design.in_plane_moment_range, design.out_of_plane_moment_range, design.torsional_moment_range, design.in_plane_sif, design.out_of_plane_sif, design.pipe_section_modulus, design.allowable_range))
    numerator = (ii * mi) ** 2 + (io * mo) ** 2
    torsion_squared = (mt / z) ** 2
    branch = design.reducing_branch
    terms, precision = _piping_reference('b3112.ip61_displacement:62:50')
    while True:
        if branch is None:
            section = (z, z)
        else:
            wall = min(Fraction(branch.header_nominal_wall), ii * Fraction(branch.branch_nominal_wall))
            coefficient = Fraction(branch.mean_radius) ** 2 * wall
            section = tuple((coefficient * p for p in _pi_bounds(terms)))
        bending_squared = (numerator / section[_piping_reference_rc3('rc3:b3112.ip61_displacement:71:43')] ** _piping_reference_rc3('rc3:b3112.ip61_displacement:71:47'), numerator / section[_piping_reference_rc3('rc3:b3112.ip61_displacement:71:67')] ** _piping_reference_rc3('rc3:b3112.ip61_displacement:71:71'))
        stress_squared = tuple((v + torsion_squared for v in bending_squared))
        meets = _at_most(stress_squared, allowable ** 2)
        under_exam_limit = _at_most(stress_squared, (Fraction(_piping_reference_rc3('rc3:b3112.ip61_displacement:74:59'), _piping_reference_rc3('rc3:b3112.ip61_displacement:74:61')) * allowable) ** 2)
        if meets is not None and under_exam_limit is not None:
            bending = (_root_bounds(bending_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:76:50')], precision)[_piping_reference_rc3('rc3:b3112.ip61_displacement:76:64')], _root_bounds(bending_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:76:96')], precision)[_piping_reference_rc3('rc3:b3112.ip61_displacement:76:110')])
            stress = (_root_bounds(stress_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:77:48')], precision)[_piping_reference_rc3('rc3:b3112.ip61_displacement:77:62')], _root_bounds(stress_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:77:93')], precision)[_piping_reference_rc3('rc3:b3112.ip61_displacement:77:107')])
            residual = (allowable ** _piping_reference_rc3('rc3:b3112.ip61_displacement:78:33') - stress_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:78:50')], allowable ** _piping_reference_rc3('rc3:b3112.ip61_displacement:78:64') - stress_squared[_piping_reference_rc3('rc3:b3112.ip61_displacement:78:81')])
            denominator = (allowable + stress[_piping_reference_rc3('rc3:b3112.ip61_displacement:79:42')], allowable + stress[_piping_reference_rc3('rc3:b3112.ip61_displacement:79:62')])
            ratios = [a / b for a in residual for b in denominator]
            margin = (min(ratios), max(ratios))
            displayed = tuple((_rounded(v) for v in (bending, stress, section, margin)))
            if all((v is not None for v in displayed)):
                break
        terms *= 2
        precision *= 2
    bending, stress, section, margin = displayed
    examination = False if under_exam_limit else None if design.equivalent_cycles is None else design.equivalent_cycles > 7000
    return DisplacementReview(bending, _display(abs(mt) / (2 * z)), stress, section, margin, meets, examination, _piping_reference('b3112.ip61_displacement:86:8') if branch is None else _piping_reference('b3112.ip61_displacement:86:43'), analysis_boundary=scope)

def _validate_design(design):
    if type(design) is not DisplacementInput:
        raise ValueError('Expected native DisplacementInput')
    if design.analysis_record is not None and type(design.analysis_record) is not SystemAnalysisRecord:
        raise ValueError('Expected native SystemAnalysisRecord')
    if design.analysis_record is not None:
        record = design.analysis_record
        if any((not isinstance(v, str) or isinstance(v, Enum) or (not v.strip()) for v in (design.analysis_case_id, design.component_id))):
            raise ValueError('Stress case/component IDs require their nonempty string roles')
        if design.analysis_case_id not in record.load_case_ids or design.component_id not in record.component_ids:
            raise ValueError('Stress postprocessing case/component is outside the analysis model')
        frame = tuple((record.context.units[key] for key in ('length', 'force', 'moment', 'stress')))
        if frame not in _piping_reference('b3112.ip61_displacement:99:24'):
            raise ValueError('Stress postprocessing requires a supported coherent unit frame; convert explicitly upstream')
    elif design.analysis_case_id is not None or design.component_id is not None:
        raise ValueError('Stress case/component identity requires its analysis record')
    for name in _piping_reference('b3112.ip61_displacement:101:16'):
        value = getattr(design, name)
        if not isinstance(value, Decimal) or not value.is_finite() or (not name.endswith('_moment_range') and value <= 0):
            raise ValueError(f'Invalid {name}')
    cycles = design.equivalent_cycles
    if cycles is not None and (type(cycles) is not int or cycles < 0):
        raise ValueError('equivalent_cycles must be a nonnegative integer')
    branch = design.reducing_branch
    if branch is not None:
        if type(branch) is not ReducingBranch:
            raise ValueError('Expected native ReducingBranch')
        for value in (branch.mean_radius, branch.branch_nominal_wall, branch.header_nominal_wall):
            if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
                raise ValueError('Branch radius and wall dimensions must be positive finite Decimals')

@lru_cache(maxsize=16)
def _pi_bounds(terms):
    """Machin identity with exact alternating-series remainder enclosures."""

    def atan_bounds(a):
        total = Fraction(_piping_reference_rc3('rc3:b3112.ip61_displacement:124:23'))
        power = a
        for k in range(terms):
            total += Fraction(_piping_reference_rc3('rc3:b3112.ip61_displacement:126:28') if k % _piping_reference_rc3('rc3:b3112.ip61_displacement:126:35') == _piping_reference_rc3('rc3:b3112.ip61_displacement:126:38') else -_piping_reference_rc3('rc3:b3112.ip61_displacement:126:46'), (_piping_reference_rc3('rc3:b3112.ip61_displacement:126:49') * k + _piping_reference_rc3('rc3:b3112.ip61_displacement:126:53')) * power)
            power *= a * a
        following = Fraction(_piping_reference_rc3('rc3:b3112.ip61_displacement:127:27') if terms % _piping_reference_rc3('rc3:b3112.ip61_displacement:127:38') == _piping_reference_rc3('rc3:b3112.ip61_displacement:127:41') else -_piping_reference_rc3('rc3:b3112.ip61_displacement:127:49'), (_piping_reference_rc3('rc3:b3112.ip61_displacement:127:52') * terms + _piping_reference_rc3('rc3:b3112.ip61_displacement:127:60')) * power)
        return (min(total, total + following), max(total, total + following))
    a, b = (atan_bounds(_piping_reference_rc3('rc3:b3112.ip61_displacement:129:20')), atan_bounds(_piping_reference_rc3('rc3:b3112.ip61_displacement:129:35')))
    return (_piping_reference_rc3('rc3:b3112.ip61_displacement:130:11') * a[_piping_reference_rc3('rc3:b3112.ip61_displacement:130:16')] - _piping_reference_rc3('rc3:b3112.ip61_displacement:130:19') * b[_piping_reference_rc3('rc3:b3112.ip61_displacement:130:23')], _piping_reference_rc3('rc3:b3112.ip61_displacement:130:26') * a[_piping_reference_rc3('rc3:b3112.ip61_displacement:130:31')] - _piping_reference_rc3('rc3:b3112.ip61_displacement:130:34') * b[_piping_reference_rc3('rc3:b3112.ip61_displacement:130:38')])

def _root_bounds(value, precision):
    """Return rational bounds verified by exact squares,not Decimal rounding."""
    n, d = (isqrt(value.numerator), isqrt(value.denominator))
    if n * n == value.numerator and d * d == value.denominator:
        return (Fraction(n, d), Fraction(n, d))
    with localcontext(Context(prec=precision, Emax=MAX_EMAX, Emin=MIN_EMIN)):
        candidate = (Decimal(value.numerator) / Decimal(value.denominator)).sqrt()
        lower = upper = candidate
        while Fraction(lower) ** 2 > value:
            lower = lower.next_minus()
        while Fraction(upper) ** 2 < value:
            upper = upper.next_plus()
    return (Fraction(lower), Fraction(upper))

def _at_most(bounds, limit):
    if bounds[1] <= limit:
        return True
    if bounds[0] > limit:
        return False
    return None

def _rounded(bounds):
    a, b = map(_display, bounds)
    return a if a == b else None

def _display(value):
    with localcontext(Context(prec=34, Emax=MAX_EMAX, Emin=MIN_EMIN)):
        return Decimal(value.numerator) / Decimal(value.denominator)

def validate_call_scope(wrapper, inputs, args, *, project_id=None, system_id=None, release=None, unit_basis=None, unit_system=None):
    if wrapper in ('calculate_ip_displacement_from_moments', 'review_ip_displacement_and_examination'):
        design = args[0] if args else inputs.get('design')
        if not isinstance(design, DisplacementInput):
            return
        _validate_design(design)
        record = design.analysis_record
    elif wrapper == 'review_ip_displacement_joint_quality':
        stress = args[0] if args else inputs.get('stress')
        if type(stress) is not DisplacementReview:
            return
        from .ip61_joint_quality import _declared_trigger
        _declared_trigger(stress)
        record = stress.analysis_boundary.analysis_record
    else:
        return
    from .system_analysis import validate_analysis_binding
    validate_analysis_binding(analysis_record=record, project_id=project_id, system_id=system_id, release=release, unit_basis=unit_basis)
    frames = _piping_reference('b3112.ip61_displacement:175:11')
    if unit_system is not None:
        if record is not None:
            expected = 'SI' if record.context.units['length'] == 'mm' else 'US'
            if unit_system != expected:
                raise ValueError('Displacement analysis unit system conflicts with evaluation context')
        frames = frames[:1] if unit_system == 'SI' else frames[1:]
    if unit_basis is not None and (not any((all((unit_basis.get(k) in (None, v) for k, v in frame.items())) for frame in frames))):
        raise ValueError('Displacement force/moment/length/stress axes are not a supported coherent frame')

def validate_stored_case(case, *, project_id, release):
    if case.get('wrapper') != 'calculate_ip_displacement_from_moments':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'design' in inputs) or set(inputs) - {'design'} or case.get('provider_bindings') or (case.get('clause_id') != 'IP-6.1.5'):
        raise ValueError('Stored displacement case has invalid source/input/result shape')
    validate_call_scope(case['wrapper'], inputs, args, project_id=project_id, release=release)
    expected = displacement_stress(args[0] if args else inputs.get('design'))
    actual = payload.get('review')
    if type(actual) is not DisplacementReview or type(actual.stress_range_meets) is not bool or (actual.full_examination_required is not None and type(actual.full_examination_required) is not bool):
        raise ValueError('Stored displacement review requires native fields')
    for name in _piping_reference('b3112.ip61_displacement:201:16'):
        v = getattr(actual, name)
        if not isinstance(v, Decimal) or not v.is_finite():
            raise ValueError('Stored displacement numeric value is invalid')
    if type(actual.equations) is not tuple or any((type(v) is not str for v in actual.equations)) or type(actual.pdf_pages) is not tuple or any((type(v) is not int for v in actual.pdf_pages)) or (type(actual.analysis_boundary) is not AnalysisBoundary):
        raise ValueError('Stored displacement equation/page/boundary roles are invalid')
    if actual != expected or native_codec().dumps(payload.get('analysis_boundary')) != native_codec().dumps(expected.analysis_boundary):
        raise ValueError('Stored displacement stresses/decisions/boundary contradict declared design')
    if not payload.get('source_lines') or not payload.get('source_refs') or (not payload.get('rule_evidence')):
        raise ValueError('Stored displacement result lacks source evidence')
    equations = payload.get('source_equation_candidates')
    if not isinstance(equations, (tuple, list)) or not set(expected.equations) <= {r.get('equation_label') for r in equations if isinstance(r, Mapping)}:
        raise ValueError('Stored displacement result lacks governing equation sources')
