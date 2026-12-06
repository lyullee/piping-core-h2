"""Production weld hardness evidence under PL-3.19.8(c)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import ceil
from operator import eq, ge, lt
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .ip1043_acceptance import HardnessScale, review_production_hardness
from .ip96_hardness import POSITIONS
from .pl231_reinforcement import _dimension
from .pl319_inspection import _check

def minimum_production_sample(*, weld_count: int, design_hoop_stress, smys, design_pressure_psig, cyclic_service: bool, sampling_rules: tuple[dict, ...] | None=None) -> int:
    """See the public API and extraction documentation."""
    return review_production_sample(weld_count=weld_count, design_hoop_stress=design_hoop_stress, smys=smys, design_pressure_psig=design_pressure_psig, cyclic_service=cyclic_service, sampling_rules=sampling_rules).minimum_weld_count

@owned_record
@dataclass(frozen=True)
class ProductionSampleReview:
    minimum_weld_count: int
    minimum_sample_percent: int
    governing_rule_indices: tuple[int, ...] = ()
    design_hoop_stress_fraction_of_smys: Fraction | None = None
    sample_count_finding: Finding | None = None

def _validate_sampling_rules(rules):
    if not isinstance(rules, (tuple, list)) or not rules:
        raise ValueError('Sampling rules must be a nonempty record inventory')
    units = _piping_reference('b3112.pl3198_hardness:42:12')
    for rule in rules:
        if not isinstance(rule, Mapping):
            raise ValueError('A sampling rule must be a mapping')
        rate = rule.get('minimum_sample_percent')
        if type(rate) is not int or not 0 < rate <= 100:
            raise ValueError('Minimum sample percent must be a native integer in (0,100]')
        conditions = rule.get('any_of')
        if not isinstance(conditions, (tuple, list)) or not conditions:
            raise ValueError('A sampling rule needs explicit conditions')
        for condition in conditions:
            if not isinstance(condition, Mapping):
                raise ValueError('A sampling condition must be a mapping')
            quantity, operator = (condition.get('quantity'), condition.get('operator'))
            unit = condition.get('unit')
            if type(quantity) is not str or quantity not in units or type(operator) is not str or (operator not in ('eq', 'ge', 'lt')):
                raise ValueError('Unknown sampling quantity or comparison')
            if unit != units[quantity] or (unit is not None and type(unit) is not str):
                raise ValueError('Sampling quantity has an incompatible unit')
            value = condition.get('value')
            if quantity == 'cyclic_service':
                if operator != 'eq' or type(value) is not bool:
                    raise ValueError('Cyclic sampling conditions require native Boolean equality')
            else:
                _dimension(value, 'sampling condition threshold', allow_zero=True)

def review_production_sample(*, weld_count: int, design_hoop_stress, smys, design_pressure_psig, cyclic_service: bool, hardness_tested_weld_count: int | None=None, sampling_rules: tuple[dict, ...] | None=None) -> ProductionSampleReview:
    """Return the governing sampling percentage and rounded weld count."""
    if type(weld_count) is not int or weld_count < 0 or type(cyclic_service) is not bool:
        raise ValueError('Provide a nonnegative weld count and a cyclic service flag')
    if hardness_tested_weld_count is not None and (type(hardness_tested_weld_count) is not int or not 0 <= hardness_tested_weld_count <= weld_count):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl3198_hardness:81:25'))
    hoop = _dimension(design_hoop_stress, _piping_reference_rc3('rc3:b3112.pl3198_hardness:82:42'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    hoop_fraction = hoop / strength
    pressure = _dimension(design_pressure_psig, _piping_reference_rc3('rc3:b3112.pl3198_hardness:85:48'), allow_zero=True)
    governing = ()
    if sampling_rules is None:
        percent = 100 if pressure >= 2000 or cyclic_service else 20 if hoop_fraction >= Fraction(_piping_reference_rc3('rc3:b3112.pl3198_hardness:88:97'), _piping_reference_rc3('rc3:b3112.pl3198_hardness:88:100')) else 5
    else:
        _validate_sampling_rules(sampling_rules)
        values = {('design_hoop_stress', 'percent_smys'): _piping_reference_rc3('rc3:b3112.pl3198_hardness:92:52') * hoop_fraction, ('design_pressure', 'psig'): pressure, ('cyclic_service', None): cyclic_service}
        comparisons = {'eq': eq, 'ge': ge, 'lt': lt}
        applicable = [(index, rule['minimum_sample_percent']) for index, rule in enumerate(sampling_rules) if any((comparisons[condition['operator']](values[condition['quantity'], condition.get('unit')], condition['value']) for condition in rule['any_of']))]
        if not applicable:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl3198_hardness:105:29'))
        percent = max((rate for _, rate in applicable))
        governing = tuple((index for index, rate in applicable if rate == percent))
    minimum = ceil(Fraction(percent * weld_count, _piping_reference_rc3('rc3:b3112.pl3198_hardness:108:50')))
    field = 'hardness_tested_weld_count_meets_minimum'
    clause = 'PL-3.19.8(c)(1)'
    if weld_count == 0:
        finding = Finding(field, clause, 'not_applicable', 169)
    else:
        meets_minimum = None if hardness_tested_weld_count is None else hardness_tested_weld_count >= minimum
        finding = _check(field, clause, meets_minimum, 169)
    return ProductionSampleReview(minimum, percent, governing, hoop_fraction, finding)

@owned_record
@dataclass(frozen=True)
class HardnessLocation:
    id: str
    weld_bhn: Fraction | None = None
    left_haz_bhn: Fraction | None = None
    right_haz_bhn: Fraction | None = None
    angle_degrees: Fraction | None = None

def production_hardness_limit(engineering_maximum_bhn=None) -> Fraction:
    """Return the applicable upper bound for production hardness readings."""
    code_limit = Fraction(_piping_reference_rc3('rc3:b3112.pl3198_hardness:131:26'))
    if engineering_maximum_bhn is None:
        return code_limit
    return min(code_limit, _dimension(engineering_maximum_bhn, 'engineering maximum BHN'))

def minimum_survey_locations(nps) -> int:
    """See the public API and extraction documentation."""
    size = _dimension(nps, 'NPS')
    return 1 if size <= 6 else 2 if size <= 12 else 3

def review_production_survey(*, nps, locations: tuple[HardnessLocation, ...], portable_astm_a833_or_e110_met: bool | None=None, alternate_technique_specified_and_followed: bool | None=None, multiple_locations_meet_specified_angular_layout: bool | None=None, pwht_required_by_material_rule: bool | None=None, measured_after_pwht: bool | None=None, engineering_maximum_bhn=None) -> tuple[Finding, ...]:
    """Review BHN readings and optional angles relative to the survey's 0° reference."""
    minimum = minimum_survey_locations(nps)
    if not isinstance(locations, (tuple, list)) or any((not isinstance(loc, HardnessLocation) for loc in locations)):
        raise ValueError('Provide native HardnessLocation records')
    for location in locations:
        if type(location.id) is not str or not location.id.strip():
            raise ValueError('Location IDs must be nonempty native strings')
        if location.angle_degrees is not None:
            _dimension(location.angle_degrees, 'measurement angle', allow_zero=True)
    if len({loc.id for loc in locations}) != len(locations) or any((not loc.id for loc in locations)):
        raise ValueError('Location IDs must be nonempty and unique')
    methods = (portable_astm_a833_or_e110_met, alternate_technique_specified_and_followed)
    for value in (*methods, multiple_locations_meet_specified_angular_layout, pwht_required_by_material_rule, measured_after_pwht):
        if value is not None and type(value) is not bool:
            raise ValueError('Survey evidence must be bool or None')
    method_ok = True if True in methods else None if None in methods else False
    prefix = 'PL-3.19.8(c)'
    findings = [_check('hardness_test_performed', prefix, True if any((reading is not None for location in locations for reading in (location.weld_bhn, location.left_haz_bhn, location.right_haz_bhn))) else None, _piping_reference_rc3('rc3:b3112.pl3198_hardness:175:21')), _check('permitted_hardness_test_method', prefix + '(2)', method_ok, _piping_reference_rc3('rc3:b3112.pl3198_hardness:176:76')), _check('minimum_locations_met', prefix + '(3)(-a)', len(locations) >= minimum, _piping_reference_rc3('rc3:b3112.pl3198_hardness:177:87'))]
    if len(locations) > 1:
        layout_ok = multiple_locations_meet_specified_angular_layout
        angles = [_dimension(location.angle_degrees, 'measurement angle', allow_zero=True) for location in locations if location.angle_degrees is not None]
        if angles:
            if len(set(angles)) != len(angles) or any((angle not in _piping_reference('b3112.pl3198_hardness:182:67') for angle in angles)):
                layout_ok = False
            elif len(angles) == len(locations) and layout_ok is not False:
                layout_ok = True
        findings.append(_check('specified_angular_layout_met', prefix + '(3)(-b)', layout_ok, 169))
    else:
        status = 'not_applicable' if minimum == 1 else 'needs_evidence'
        findings.append(Finding('specified_angular_layout_met', prefix + '(3)(-b)', status, 169))
    if pwht_required_by_material_rule is False:
        findings.append(Finding('hardness_measured_after_pwht', prefix + '(4)(-c)', 'not_applicable', 169))
    else:
        findings.append(_check('hardness_measured_after_pwht', prefix + '(4)(-c)', measured_after_pwht if pwht_required_by_material_rule else None, 169))
    limit = production_hardness_limit(engineering_maximum_bhn)
    checks = []
    for location in locations:
        for zone in ('weld_bhn', 'left_haz_bhn', 'right_haz_bhn'):
            reading = getattr(location, zone)
            field = f'{location.id}.{zone}'
            if reading is None:
                findings.append(_check(field, prefix + '(3)(-b)', None, 169))
                checks.append(None)
            else:
                meets_limit = _dimension(reading, field) <= limit
                findings.append(_check(field, prefix + '(4)(-d)', meets_limit, 169))
                checks.append(meets_limit)
    findings.append(_check('all_weld_and_haz_readings_present', prefix + '(3)(-b)', bool(checks) and None not in checks, 169))
    within_limit = False if False in checks else None if not checks or None in checks else True
    findings.append(_check('production_readings_within_hardness_limit', prefix + '(4)(-d)', within_limit, 169))
    return tuple(findings)

def review_as_welded_survey_requirement(*, as_welded: bool, p1_carbon_steel_saw_or_fcaw: bool | None=None, carbon_steel_filler_at_least_1_6_percent_mn: bool | None=None, survey_completed: bool | None=None) -> tuple[Finding, ...]:
    """Check the two explicit non-PWHT production survey triggers."""
    if type(as_welded) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl3198_hardness:226:25'))
    if survey_completed is not None and type(survey_completed) is not bool:
        raise ValueError('survey_completed must be bool or None')
    findings = []
    for suffix, applies in (('a', p1_carbon_steel_saw_or_fcaw), ('b', carbon_steel_filler_at_least_1_6_percent_mn)):
        if applies is not None and type(applies) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
        clause = f'PL-3.19.8(c)(4)(-{suffix})'
        if not as_welded or applies is False:
            findings.append(Finding('as_welded_survey_completed', clause, 'not_applicable', 169))
        else:
            findings.append(_check('as_welded_survey_completed', clause, survey_completed if applies else None, 169))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class WeldingQualificationReview:
    findings: tuple[Finding, ...]
    hardness_limit: Decimal | Fraction | None
    method: str
    hardness_limit_source: str | None

def review_welding_qualification(**inputs) -> tuple[Finding, ...]:
    """Return findings for one WPS/PQR hardness survey."""
    return evaluate_welding_qualification(**inputs).findings

def evaluate_welding_qualification(*, method: str, readings: tuple[tuple[str, Decimal], ...], after_pwht: bool, material_group: str | None=None, aluminum: bool=False, design_hoop_stress=None, smys=None, wps_includes_pwht: bool | None=None, alternate_method_permitted: bool | None=None, test_procedure_conforms: bool | None=None, standard_positions_equally_spaced: bool | None=None, alternate_survey_specified: bool=False, alternate_survey_completed: bool | None=None, other_limit: Decimal | None=None, other_limit_source: str | None=None, reported_on_wps_pqr: bool | None=None) -> WeldingQualificationReview:
    """Review one WPS/PQR hardness survey on its documented measurement scale."""
    for value in (after_pwht, aluminum, alternate_survey_specified):
        if type(value) is not bool:
            raise ValueError('Applicability flags must be bool')
    if type(method) is not str or not method.strip():
        raise ValueError('Hardness method must be a nonempty native string')
    for value in (wps_includes_pwht, alternate_method_permitted, test_procedure_conforms, standard_positions_equally_spaced, alternate_survey_completed, reported_on_wps_pqr):
        if value is not None and type(value) is not bool:
            raise ValueError('Qualification evidence must be bool or None')
    if material_group is not None and (type(material_group) is not str or not material_group.strip()):
        raise ValueError('Material group must be a nonempty native string')
    if design_hoop_stress is not None:
        _dimension(design_hoop_stress, _piping_reference_rc3('rc3:b3112.pl3198_hardness:279:39'), allow_zero=True)
    if smys is not None:
        _dimension(smys, 'SMYS')
    if other_limit is not None:
        _dimension(other_limit, 'hardness limit')
    if other_limit_source is not None and (type(other_limit_source) is not str or not other_limit_source.strip()):
        raise ValueError('Limit source must be a nonempty native string')
    positions = dict(readings)
    if len(positions) != len(readings) or any((type(name) is not str or not name.strip() for name in positions)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl3198_hardness:288:25'))
    if any((not isinstance(value, Decimal) or not value.is_finite() or value < 0 for value in positions.values())):
        raise ValueError('Hardness readings must be finite nonnegative Decimals')
    clause = 'PL-3.19.8(a)'
    findings = []

    def add(field, suffix, value):
        findings.append(_check(field, clause + suffix, value, 168))
    add('hardness_test_performed', '', True if positions else None)
    if aluminum:
        add('astm_b648_method', '', method == 'ASTM B648')
    elif method == 'HRC':
        within_stress = None if design_hoop_stress is None or smys is None else 3 * _dimension(design_hoop_stress, _piping_reference_rc3('rc3:b3112.pl3198_hardness:302:47'), allow_zero=True) <= 2 * _dimension(smys, 'SMYS')
        add('hrc_design_stress_at_most_two_thirds_smys', '', within_stress)
        add('hrc_wps_includes_pwht', '', wps_includes_pwht)
    elif method not in ('HV5', 'HV10', '15N'):
        add('alternate_method_permitted', '', alternate_method_permitted)
    add('test_procedure_conforms', '', test_procedure_conforms)
    if alternate_survey_specified:
        add('alternate_survey_completed', '', alternate_survey_completed if readings else None)
    else:
        add('nine_standard_positions_present', '', POSITIONS <= positions.keys())
        add('standard_positions_equally_spaced', '', standard_positions_equally_spaced)
    scale = {'HV5': HardnessScale.VICKERS, 'HV10': HardnessScale.VICKERS, '15N': HardnessScale.ROCKWELL}.get(method)
    if after_pwht and material_group is not None and (scale is not None) and (not aluminum):
        limit = review_production_hardness(material_group, scale, positions).limit
    else:
        limit = None
    source = 'Table IP-10.4.3-2' if limit is not None else None
    if limit is None and other_limit is not None:
        if not isinstance(other_limit_source, str) or not other_limit_source.strip():
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl3198_hardness:323:29'))
        limit = _dimension(other_limit, 'hardness limit')
        source = other_limit_source
    add('hardness_limit_established', '(1)', True if limit is not None else None)
    if limit is not None:
        for name, value in positions.items():
            add(f'{name}.within_hardness_limit', '(1)', value <= limit)
    add('reported_on_wps_pqr', '(2)', reported_on_wps_pqr)
    return WeldingQualificationReview(tuple(findings), limit, method, source)

def review_other_hardness(*, subject: str, test_performed: bool | None=None, prescribed_method_scope_and_limits_met: bool | None=None, aluminum: bool=False, material_listed_in_gr2111: bool | None=None) -> tuple[Finding, ...]:
    """Review brazing qualifications and design/specification-controlled surveys."""
    rules = _piping_reference('b3112.pl3198_hardness:338:12')
    if type(subject) is not str or subject not in rules:
        raise ValueError('Unknown hardness test subject')
    if type(aluminum) is not bool or (material_listed_in_gr2111 is not None and type(material_listed_in_gr2111) is not bool):
        raise ValueError('Invalid material applicability flags')
    for value in (test_performed, prescribed_method_scope_and_limits_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Hardness test evidence must be bool or None')
    clause = f'PL-3.19.8({rules[subject]})'
    page = 168 if subject == 'brazing_qualification' else 169
    field = 'prescribed_method_scope_and_limits_met'
    if subject == 'brazing_qualification':
        if aluminum:
            field = 'astm_b648_met'
        elif material_listed_in_gr2111 is True:
            field = 'astm_e92_method_scope_and_limits_met'
        else:
            field = 'brazing_hardness_test_basis_established'
            prescribed_method_scope_and_limits_met = None
    return (_check('hardness_test_performed', clause, test_performed, page), _check(field, clause, prescribed_method_scope_and_limits_met, page))
