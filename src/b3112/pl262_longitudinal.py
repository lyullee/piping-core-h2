"""Longitudinal stress components and restrained summation under PL-2.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from math import comb, isqrt
from collections.abc import Mapping
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .ip34_design_evidence import Finding
from .ip61_displacement import PI
from .evaluation import Evaluation, CheckResult, boolean_status
from .provenance import SourceSnapshot, ProvenanceIdentity

@owned_record
@dataclass(frozen=True)
class RestraintReview:
    restrained: bool | None
    finding: Finding

def review_axial_restraint(*, steel_piping=None, axial_movement_prevented=None, bends_present=None, flexure_at_bends_prevented=None) -> RestraintReview:
    """Classify documented restraint behavior under PL-2.6.1.

    Supply assessed movement in each applicable mode. A known free mode
    establishes the unrestrained route. Set bends_present=False for a
    straight section with no applicable bend flexure.
    """
    for value in (steel_piping, axial_movement_prevented, bends_present, flexure_at_bends_prevented):
        if value is not None and type(value) is not bool:
            raise ValueError('Restraint evidence must be bool or None')
    restrained = None
    status = 'not_applicable' if steel_piping is False else 'needs_evidence'
    if steel_piping is True:
        bend_restraint = True if bends_present is False else flexure_at_bends_prevented
        movement = (axial_movement_prevented, bend_restraint)
        if False in movement:
            restrained = False
        elif all(movement):
            restrained = True
        if restrained is not None:
            status = 'classified'
    return RestraintReview(restrained, Finding('axial_restraint_classification', 'PL-2.6.1', status, 143))

@owned_record
@dataclass(frozen=True)
class StraightPipeSection:
    metal_area: Fraction
    section_modulus: Fraction

def straight_pipe_section(*, outside_diameter, wall_thickness) -> StraightPipeSection:
    """Compute properties of a uniform circular annulus using one length unit."""
    diameter = _dimension(outside_diameter, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:61:44'))
    wall = _dimension(wall_thickness, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:62:38'))
    bore = diameter - 2 * wall
    if bore <= 0:
        raise ValueError('Wall thickness must leave a positive bore')
    area = Fraction(PI) * wall * (diameter - wall)
    section = area * (diameter ** 2 + bore ** 2) / (8 * diameter)
    return StraightPipeSection(area, section)

def nominal_hoop_stress(*, internal_gauge_pressure, nominal_od, nominal_wall) -> Fraction:
    """See the public API and extraction documentation."""
    pressure = _dimension(internal_gauge_pressure, 'internal gauge pressure', allow_zero=True)
    diameter = _dimension(nominal_od, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:74:38'))
    wall = _dimension(nominal_wall, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:75:36'))
    if 2 * wall >= diameter:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:77:25'))
    return pressure * diameter / (2 * wall)

def pressure_stress(hoop_stress, *, restrained: bool) -> Fraction:
    """See the public API and extraction documentation."""
    if type(restrained) is not bool:
        raise ValueError('restrained must be bool')
    hoop = _dimension(hoop_stress, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:85:35'), allow_zero=True)
    return hoop * (Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:86:28'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:86:31')) if restrained else Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:86:63'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:86:66')))

def restrained_thermal_stress(*, modulus, expansion_coefficient, installation_temperature, operating_temperature) -> Fraction:
    """See the public API and extraction documentation."""
    elastic = _dimension(modulus, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:92:34'))
    alpha = _dimension(expansion_coefficient, 'expansion coefficient', allow_zero=True)
    return elastic * alpha * (_exact(installation_temperature) - _exact(operating_temperature))

def review_restrained_thermal_stress_cases(*, modulus, expansion_coefficient, installation_temperature, minimum_operating_temperature, maximum_operating_temperature) -> dict[str, Fraction]:
    """Return signed PL-2.6.2(c) stresses at both operating extremes."""
    cold = _exact(minimum_operating_temperature)
    hot = _exact(maximum_operating_temperature)
    if cold > hot:
        raise ValueError('Minimum operating temperature cannot exceed maximum')
    return {name: restrained_thermal_stress(modulus=modulus, expansion_coefficient=expansion_coefficient, installation_temperature=installation_temperature, operating_temperature=temperature) for name, temperature in (('minimum_operating_stress', cold), ('maximum_operating_stress', hot))}

def straight_bending_stress(moment, section_modulus) -> Fraction:
    """See the public API and extraction documentation."""
    return _exact(moment) / _dimension(section_modulus, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:117:56'))

def component_bending_stress(*, in_plane_moment, out_of_plane_moment, torsional_moment, in_plane_sif, out_of_plane_sif, section_modulus) -> Decimal:
    """Return the resultant stress magnitude under PL-2.6.2(e)."""
    return review_component_bending(in_plane_moment=in_plane_moment, out_of_plane_moment=out_of_plane_moment, torsional_moment=torsional_moment, in_plane_sif=in_plane_sif, out_of_plane_sif=out_of_plane_sif, section_modulus=section_modulus).bending_stress

@owned_record
@dataclass(frozen=True)
class ComponentBendingReview:
    in_plane_multiplier: Fraction
    out_of_plane_multiplier: Fraction
    bending_stress: Decimal

def review_component_bending(*, in_plane_moment, out_of_plane_moment, torsional_moment, in_plane_sif, out_of_plane_sif, section_modulus) -> ComponentBendingReview:
    """Return the effective multipliers and resultant stress under PL-2.6.2(e)."""
    multiplier_i, multiplier_o, stress_squared = _component_bending_terms(in_plane_moment=in_plane_moment, out_of_plane_moment=out_of_plane_moment, torsional_moment=torsional_moment, in_plane_sif=in_plane_sif, out_of_plane_sif=out_of_plane_sif, section_modulus=section_modulus)
    with localcontext(Context(prec=34)):
        stress = (Decimal(stress_squared.numerator) / Decimal(stress_squared.denominator)).sqrt()
    return ComponentBendingReview(multiplier_i, multiplier_o, stress)

def _component_bending_terms(*, in_plane_moment, out_of_plane_moment, torsional_moment, in_plane_sif, out_of_plane_sif, section_modulus):
    """Keep the exact squared resultant separate from its legacy Decimal display."""
    multiplier_i = max(1, Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:153:35'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:153:38')) * _dimension(in_plane_sif, 'in-plane SIF'))
    multiplier_o = max(1, Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:154:35'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:154:38')) * _dimension(out_of_plane_sif, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:154:72')))
    resultant_squared = (multiplier_i * _exact(in_plane_moment)) ** 2 + (multiplier_o * _exact(out_of_plane_moment)) ** 2 + _exact(torsional_moment) ** 2
    stress_squared = resultant_squared / _dimension(section_modulus, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:158:69')) ** 2
    return (multiplier_i, multiplier_o, stress_squared)

def _quadratic(rational, coefficient=0, radicand=0):
    """Represent q+c*sqrt(r) with rational components, reducing exact roots."""
    q, c, r = map(Fraction, (rational, coefficient, radicand))
    if r < 0:
        raise ValueError('Negative squared stress')
    n, d = (isqrt(r.numerator), isqrt(r.denominator))
    if n * n == r.numerator and d * d == r.denominator:
        return (q + c * Fraction(n, d), Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:167:82')), Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:167:94')))
    return (q, c, r) if c else (q, Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:168:41')), Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:168:53')))

def _quadratic_sign(value):
    q, c, r = value
    sign = lambda x: (x > 0) - (x < 0)
    if not c or not r:
        return sign(q)
    if not q:
        return sign(c)
    if sign(q) == sign(c):
        return sign(q)
    return sign(q) * sign(q * q - c * c * r)

def _quadratic_compare(left, right):
    """Order two quadratic expressions, with sign gates before squaring."""
    q, c, r = left
    other, d, s = right
    q -= other
    d = -d
    a = _quadratic_sign((q, c, r))
    b = (d > 0) - (d < 0) if s else 0
    if not b:
        return a
    if not a:
        return b
    if a == b:
        return a
    squared_difference = (q * q + c * c * r - d * d * s, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:187:40') * q * c, r)
    return a * _quadratic_sign(squared_difference)

def _quadratic_signed_tenth(value):
    """Exact signed tenth power: common ordering with square/fifth-root checks."""
    q, c, r = value
    constant = radical = Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:193:42'))
    for k in range(11):
        term = comb(10, k) * q ** (10 - k) * c ** k * r ** (k // 2)
        if k % 2:
            radical += term
        else:
            constant += term
    sign = _quadratic_sign(value)
    return _quadratic(sign * constant, sign * radical, r)

def validate_component_display_binding(case, results):
    """A rounded component ResultRef is not an exact scalar stress input.

    Preserve lossless rational component references. Irrational/rounded ones
    require the raw-component Snapshot path; do not silently certify a display.
    Apply the same gate during execution and strict stored-report validation.
    """
    if case.get('wrapper') != 'evaluate_pl_stress':
        return
    args = case.get('args', ())
    inputs = case.get('inputs', {})
    operation = args[0] if args else inputs.get('operation')
    if operation not in ('restrained', 'unrestrained', 'restrained_biaxial'):
        return
    field = 'bending_magnitude' if operation == 'restrained_biaxial' else 'bending'
    source = case.get('input_sources', {}).get(field)
    if not isinstance(source, Mapping):
        return
    upstream = results.get(source.get('case_id'), {})
    if upstream.get('wrapper') != 'evaluate_pl_stress':
        return
    source_args = upstream.get('args', ())
    raw = dict(upstream.get('inputs', {}))
    source_operation = source_args[0] if source_args else raw.get('operation')
    path = source.get('field')
    path = (path,) if isinstance(path, str) else tuple(path or ())
    expected_path = _piping_reference('b3112.pl262_longitudinal:219:18').get(source_operation)
    if expected_path is None or path != expected_path:
        return
    raw.pop('operation', None)
    squared = _component_bending_terms(**raw)[2]
    root = _quadratic(0, 1, squared)
    if root[1] or _exact(inputs[field]) != root[0]:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:227:25'))

def validate_pressure_stored_case(case):
    """Recheck the pure pressure component; a new checksum cannot certify new math."""
    if case.get('wrapper') != 'evaluate_pl_stress':
        return
    args = tuple(case.get('args', ()))
    values = dict(case.get('inputs', {}))
    operation = args[0] if args else values.get('operation')
    if operation != 'pressure':
        return
    from inspect import signature
    from .codec import native_codec
    values.pop('operation', None)
    bound = signature(pressure_stress).bind(*(args[1:] if args else ()), **values)
    expected = pressure_stress(*bound.args, **bound.kwargs)
    result = case.get('result')
    if not isinstance(result, Mapping) or native_codec().dumps(result.get('review')) != native_codec().dumps(expected):
        raise ValueError('Stored pressure stress component differs from its declared inputs')

def external_axial_stress(axial_force, pipe_metal_area) -> Fraction:
    """Return signed axial stress under PL-2.6.2(f)."""
    return _exact(axial_force) / _dimension(pipe_metal_area, 'pipe metal area')

@owned_record
@dataclass(frozen=True)
class RestrainedStressReview:
    longitudinal_stress: Fraction | None
    maximum_permitted_stress: Fraction
    meets_maximum: bool | None
    clause: str = _piping_reference_rc3('rc3:b3112.pl262_longitudinal:257:18')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl262_longitudinal:258:20')
    construction_residual_stress_included: bool | None = None

    def evaluate_upper_bound(self, target_id):
        """See the public API and extraction documentation."""
        inconsistent = False
        try:
            maximum = _exact(self.maximum_permitted_stress)
            if maximum <= 0:
                raise ValueError('Stress limit must be positive')
            if self.longitudinal_stress is not None:
                stress = _exact(self.longitudinal_stress)
                if self.meets_maximum is not None:
                    inconsistent = type(self.meets_maximum) is not bool or self.meets_maximum != (stress <= maximum)
        except ValueError:
            inconsistent = True
        if inconsistent:
            check = CheckResult(target_id, 'signed_upper_bound', 'error', 'Stress values or the declared comparison are inconsistent.')
        elif self.longitudinal_stress is None and self.meets_maximum is not None:
            check = CheckResult(target_id, 'signed_upper_bound', 'error', 'A resolved comparison requires its stress value.')
        else:
            check = CheckResult(target_id, 'signed_upper_bound', boolean_status(self.meets_maximum), 'Stress summation or its required inputs are unresolved.' if self.meets_maximum is None else '', {'longitudinal_stress': self.longitudinal_stress, 'maximum_permitted_stress': self.maximum_permitted_stress, 'compression_stability': 'not_evaluated', 'clause': self.clause})
        checks = [check]
        if self.clause == _piping_reference_rc3('rc3:b3112.pl262_longitudinal:288:24'):
            include = self.construction_residual_stress_included
            decided = type(include) is bool
            state = 'met' if decided else 'needs_evidence' if include is None else 'error'
            checks.append(CheckResult(target_id, 'residual_stress_decision', state, '' if decided else 'Construction residual-stress inclusion requires bool or an unresolved None.', {'included': self.construction_residual_stress_included}))
        return Evaluation('PL_longitudinal_signed_upper_bound', (target_id,), tuple(checks))

def review_restrained_stress(*, pressure, thermal, external_axial, bending, smys, temperature_derating_factor, include_construction_residual_stress: bool | None=None, construction_residual_stress=None) -> RestrainedStressReview:
    """See the public API and extraction documentation."""
    total = sum(map(_exact, (pressure, thermal, external_axial, bending)), Fraction())
    maximum = Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:309:23'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:309:26')) * _derated_smys(smys, temperature_derating_factor)
    include = include_construction_residual_stress
    if include is not None and type(include) is not bool:
        raise ValueError('Residual stress inclusion must be bool or None')
    if construction_residual_stress is not None:
        if include is not True:
            raise ValueError('Select residual stress inclusion before supplying its value')
        total += _exact(construction_residual_stress)
    elif include is True:
        return RestrainedStressReview(None, maximum, None, construction_residual_stress_included=True)
    return RestrainedStressReview(total, maximum, total <= maximum, construction_residual_stress_included=include)

def review_unrestrained_stress(*, pressure, external_axial, bending, smys, temperature_derating_factor) -> RestrainedStressReview:
    """Compare the signed longitudinal stress against the PL-2.6.5 upper limit."""
    total = sum(map(_exact, (pressure, external_axial, bending)), Fraction())
    maximum = Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:328:23'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:328:26')) * _derated_smys(smys, temperature_derating_factor)
    return RestrainedStressReview(total, maximum, total <= maximum, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:329:68'), 145)

def _derated_smys(smys, factor):
    strength = _dimension(smys, 'SMYS')
    derating = _dimension(factor, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:334:34'))
    if derating > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:336:25'))
    return strength * derating

@owned_record
@dataclass(frozen=True)
class BiaxialStressReview:
    method: str
    combined_stresses: tuple[Decimal, Decimal]
    maximum_permitted_stress: Fraction
    meets_maximum: bool
    clause: str = 'PL-2.6.4'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl262_longitudinal:348:20')
    maximum_utilization_squared: Fraction | None = None
    straight_section: bool = True

def review_restrained_biaxial(*, hoop, pressure, thermal, external_axial, bending_magnitude, smys, temperature_derating_factor, load_duration: str, method: str, k=None, straight_section: bool=True) -> BiaxialStressReview:
    """Evaluate one simultaneous operating load case for straight restrained pipe.

    Combined stresses are returned for tensile bending followed by compressive bending.
    The caller supplies stresses for a straight section.
    """
    if straight_section is not True:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:363:25'))
    caps = {'long_duration': Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:364:38'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:364:41')), 'occasional_nonperiodic_short': Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:364:87'))}
    if type(load_duration) is not str or load_duration not in caps:
        raise ValueError('Select a supported load duration')
    if type(method) is not str or method not in ('absolute_difference', 'von_mises'):
        raise ValueError('Select a PL-2.6.4(a) method')
    cap = caps[load_duration]
    factor = cap if k is None else _dimension(k, 'k')
    if factor > cap:
        raise ValueError('k exceeds the applicable duration cap')
    maximum = factor * _derated_smys(smys, temperature_derating_factor)
    hoop = _dimension(hoop, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:374:28'), allow_zero=True)
    bending = _dimension(bending_magnitude, 'bending magnitude', allow_zero=True)
    base = sum(map(_exact, (pressure, thermal, external_axial)), Fraction())
    stresses = (base + bending, base - bending)
    if method == 'absolute_difference':
        squared = tuple(((hoop - longitudinal) ** 2 for longitudinal in stresses))
    else:
        squared = tuple((longitudinal ** 2 - longitudinal * hoop + hoop ** 2 for longitudinal in stresses))
    with localcontext(Context(prec=34)):
        values = tuple(((Decimal(item.numerator) / Decimal(item.denominator)).sqrt() for item in squared))
    utilization_squared = max(squared) / maximum ** 2
    return BiaxialStressReview(method, values, maximum, utilization_squared <= 1, maximum_utilization_squared=utilization_squared)

@owned_record
@dataclass(frozen=True)
class BiaxialLoadCase:
    hoop: Fraction
    pressure: Fraction
    thermal: Fraction
    external_axial: Fraction
    bending_magnitude: Fraction
    load_duration: str
    k: Fraction | None = None

@owned_record
@dataclass(frozen=True)
class BiaxialLoadCasesReview(ProvenanceIdentity):
    case_results: dict[str, BiaxialStressReview]
    governing_case_ids: tuple[str, ...]
    meets_maximum: bool

    def __post_init__(self):
        object.__setattr__(self, 'case_results', SourceSnapshot(self.case_results))
        object.__setattr__(self, 'governing_case_ids', tuple(self.governing_case_ids))

def review_biaxial_load_cases(*, load_cases: dict[str, BiaxialLoadCase], smys, temperature_derating_factor, method: str, straight_section: bool=True) -> BiaxialLoadCasesReview:
    """Review separately identified concurrent combinations under PL-2.6.4(e).

    The caller supplies the applicable combinations based on load simultaneity.
    """
    if not isinstance(load_cases, Mapping) or not load_cases or any((type(case_id) is not str or not case_id.strip() for case_id in load_cases)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:423:25'))
    results = {}
    for case_id, case in load_cases.items():
        if not isinstance(case, BiaxialLoadCase):
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:427:29'))
        results[case_id] = review_restrained_biaxial(hoop=case.hoop, pressure=case.pressure, thermal=case.thermal, external_axial=case.external_axial, bending_magnitude=case.bending_magnitude, smys=smys, temperature_derating_factor=temperature_derating_factor, load_duration=case.load_duration, method=method, k=case.k, straight_section=straight_section)
    worst = max((result.maximum_utilization_squared for result in results.values()))
    governing = tuple((case_id for case_id, result in results.items() if result.maximum_utilization_squared == worst))
    return BiaxialLoadCasesReview(results, governing, worst <= 1)

@owned_record
@dataclass(frozen=True)
class LocalCircumferentialStressReview(RestrainedStressReview):

    @property
    def circumferential_stress(self) -> Fraction:
        return self.longitudinal_stress

def review_local_circumferential_stress(*, pressure_hoop, through_wall_bending, smys, temperature_derating_factor) -> LocalCircumferentialStressReview:
    """Compare the sum at the evaluated fiber under PL-2.6.8(b)."""
    total = _dimension(pressure_hoop, _piping_reference_rc3('rc3:b3112.pl262_longitudinal:451:38'), allow_zero=True) + _exact(through_wall_bending)
    maximum = Fraction(_piping_reference_rc3('rc3:b3112.pl262_longitudinal:452:23'), _piping_reference_rc3('rc3:b3112.pl262_longitudinal:452:26')) * _derated_smys(smys, temperature_derating_factor)
    return LocalCircumferentialStressReview(total, maximum, total <= maximum, 'PL-2.6.8(b)', 145)
