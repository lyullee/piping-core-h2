"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal
from enum import Enum
from .ip34_design_evidence import Finding

def _check(field, clause, value, page):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

@owned_record
@dataclass(frozen=True)
class TaperEvidence:
    npt_both_ends: bool | None = None
    engineering_design_specifies_joint: bool | None = None
    b1611_below_dn15: bool | None = None
    male_wall_schedule160_or_thicker: bool | None = None
    threaded_wall_stress_fraction_of_yield: Decimal | None = None
    anti_unscrewing_provided: bool | None = None
    indoor_hydrogen_gas: bool | None = None
    suitable_sealant: bool | None = None
    seal_welded: bool | None = None
    metals_known_and_procedures_suitable: bool | None = None
    sealant_used: bool | None = None
    full_circumference_covered: bool | None = None

def _nonnegative(name, value):
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError(f'{name} must be a finite nonnegative Decimal')

def _validate_thread_evidence(evidence, expected):
    if type(evidence) is not expected:
        raise ValueError(f'evidence must be native {expected.__name__}')
    for field in fields(expected):
        value = getattr(evidence, field.name)
        if field.name == 'threaded_wall_stress_fraction_of_yield':
            if value is not None:
                _nonnegative(field.name, value)
        elif value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')

def review_taper_threaded(pressure: Decimal, unit: str, evidence: TaperEvidence) -> tuple[Finding, ...]:
    _validate_thread_evidence(evidence, TaperEvidence)
    _nonnegative('pressure', pressure)
    if isinstance(unit, Enum):
        raise TypeError('unit requires its kPa/psig gauge pressure string role,not an Enum domain')
    if unit not in ('kPa', 'psig'):
        raise ValueError('Use gauge pressure in kPa or psig')
    for name, value in vars(evidence).items():
        if name != 'threaded_wall_stress_fraction_of_yield' and value is not None and (type(value) is not bool):
            raise ValueError(f'{name} must be bool or None')
    ratio = evidence.threaded_wall_stress_fraction_of_yield
    if ratio is not None:
        _nonnegative('threaded_wall_stress_fraction_of_yield', ratio)
    base = 'IP-5.5.1'
    findings = [_check('npt_both_ends', base, evidence.npt_both_ends, _piping_reference_rc3('rc3:b3112.ip54_58_joints:66:70'))]
    if evidence.npt_both_ends is not True:
        return tuple(findings)

    def add(name, item, value):
        findings.append(_check(name, f'{base}({item})', value, 111))
    lower, upper = _piping_reference('b3112.ip54_58_joints:71:19') if unit == 'kPa' else _piping_reference('b3112.ip54_58_joints:71:56')
    if pressure < lower:
        add('pressure_range', 'a', True)
    elif pressure <= upper:
        add('engineering_design_specifies_joint', 'b', evidence.engineering_design_specifies_joint)
    else:
        add('pressure_range', 'c', False)
    if evidence.b1611_below_dn15 is True:
        add('threaded_wall_stress_below_half_yield', 'd', None if ratio is None else ratio < Decimal(_piping_reference_rc3('rc3:b3112.ip54_58_joints:81:101')))
    elif evidence.b1611_below_dn15 is False:
        add('male_wall_schedule160_or_thicker', 'd', evidence.male_wall_schedule160_or_thicker)
    else:
        add('b1611_below_dn15', 'd', None)
    if evidence.anti_unscrewing_provided is not True:
        findings.append(Finding('consider_anti_unscrewing', f'{base}(d)', 'recommendation', 111))
    if evidence.indoor_hydrogen_gas and evidence.sealant_used:
        add('suitable_sealant', 'e', evidence.suitable_sealant)
    elif evidence.indoor_hydrogen_gas is not False and evidence.sealant_used is not False:
        add('indoor_hydrogen_gas' if evidence.indoor_hydrogen_gas is None else 'sealant_used', 'e', None)
    if evidence.seal_welded is True:
        add('metals_known_and_procedures_suitable', 'f', evidence.metals_known_and_procedures_suitable)
        add('sealant_excluded', 'f', None if evidence.sealant_used is None else not evidence.sealant_used)
        add('full_circumference_covered', 'f', evidence.full_circumference_covered)
    elif evidence.seal_welded is None:
        add('seal_welded', 'f', None)
    elif evidence.indoor_hydrogen_gas:
        findings.append(Finding('consider_seal_welding', f'{base}(f)', 'recommendation', 111))
    elif evidence.indoor_hydrogen_gas is None:
        add('indoor_hydrogen_gas', 'f', None)
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class StraightEvidence:
    seal_at_nonthread_surface: bool | None = None
    listed: bool | None = None
    ip382_qualified: bool | None = None
    ansi_interchange_standard_met: bool | None = None
    adequate_for_pressure_and_other_loads: bool | None = None
    proprietary_parts_not_intermixed: bool | None = None
    code_calculations_and_test_substantiation: bool | None = None

def review_straight_threaded(evidence: StraightEvidence) -> tuple[Finding, ...]:
    _validate_thread_evidence(evidence, StraightEvidence)
    base = 'IP-5.5.2'
    results = [_check('seal_at_nonthread_surface', base, evidence.seal_at_nonthread_surface, _piping_reference_rc3('rc3:b3112.ip54_58_joints:120:93'))]
    if evidence.listed is None:
        return (*results, _check('listed', base, None, _piping_reference_rc3('rc3:b3112.ip54_58_joints:122:55')))
    listed = _check('listed', base, evidence.listed, 111).status == 'met'
    clause, page = (f'{base}(a)' if listed else f'{base}(b)', _piping_reference_rc3('rc3:b3112.ip54_58_joints:124:63'))
    names = ('ip382_qualified', 'ansi_interchange_standard_met') if listed else ('ip382_qualified', 'adequate_for_pressure_and_other_loads', 'proprietary_parts_not_intermixed', 'code_calculations_and_test_substantiation')
    results.extend((_check(name, clause, getattr(evidence, name), page) for name in names))
    results.append(Finding('additional_requirements_to_be_determined', clause, 'source_open_item', page))
    return tuple(results)

@owned_record
@dataclass(frozen=True)
class TubingEvidence:
    suitable_for_tubing: bool | None = None
    within_pressure_temperature_limits: bool | None = None
    listed: bool | None = None
    mechanical_strength_ip21_met: bool | None = None
    ip382_qualified: bool | None = None
    assembly_and_service_factors_considered: bool | None = None
    mixed_manufacturers: bool | None = None
    engineering_design_permits_mating: bool | None = None

def review_tubing_joint(evidence: TubingEvidence) -> tuple[Finding, ...]:
    _validate_thread_evidence(evidence, TubingEvidence)
    base = 'IP-5.5.3'
    names = ['suitable_for_tubing', 'within_pressure_temperature_limits']
    results = [_check(name, base, getattr(evidence, name), 111) for name in names]
    if evidence.listed is None:
        results.append(_check('listed', base, None, 111))
        clause = base
    else:
        listed = _check('listed', base, evidence.listed, 111).status == 'met'
        clause = f"{base}({('a' if listed else 'b')})"
    results.append(_check('mechanical_strength_ip21_met', clause, evidence.mechanical_strength_ip21_met, 111))
    if evidence.listed is False:
        for name in ('ip382_qualified', 'assembly_and_service_factors_considered'):
            results.append(_check(name, clause, getattr(evidence, name), 111))
        if evidence.mixed_manufacturers is not False:
            name = 'engineering_design_permits_mating' if evidence.mixed_manufacturers else 'mixed_manufacturers'
            results.append(_check(name, clause, getattr(evidence, name), 111))
    return tuple(results)

def review_expanded_joint(*, separation_prevented=None, safeguarded=None, tightness_considered=None):
    return (_check('separation_prevented', 'IP-5.4(a)', separation_prevented, _piping_reference_rc3('rc3:b3112.ip54_58_joints:169:78')), _check('safeguarded', 'IP-5.4(a)', safeguarded, _piping_reference_rc3('rc3:b3112.ip54_58_joints:170:60')), _check('tightness_considered', 'IP-5.4(b)', tightness_considered, _piping_reference_rc3('rc3:b3112.ip54_58_joints:171:78')))

def review_prohibited_joint(kind: str) -> Finding:
    clause = {'caulked': 'IP-5.6', 'soldered': 'IP-5.7.1', 'soldered_fillet': 'IP-5.7.1'}[kind]
    return _check(kind, clause, False, 111)

def review_brazed_joint(*, conditions_within_class300=None, fabrication_provisions_met=None, safeguarded=None, possible_fire_exposure=None, filler_melting_point_considered=None, fillet_joint=None):
    results = [_check('conditions_within_class300', 'IP-5.7.2(a)', conditions_within_class300, _piping_reference_rc3('rc3:b3112.ip54_58_joints:183:88')), _check('fabrication_provisions_met', 'IP-5.7.2(b)', fabrication_provisions_met, _piping_reference_rc3('rc3:b3112.ip54_58_joints:184:88')), _check('safeguarded', 'IP-5.7.2(b)', safeguarded, _piping_reference_rc3('rc3:b3112.ip54_58_joints:185:58'))]
    applicability = _check('possible_fire_exposure', 'IP-5.7.2(b)', possible_fire_exposure, 112)
    if possible_fire_exposure is True:
        results.append(_check('filler_melting_point_considered', 'IP-5.7.2(b)', filler_melting_point_considered, 112))
    elif possible_fire_exposure is None:
        results.append(applicability)
    _check('fillet_joint', 'IP-5.7.2(c)', fillet_joint, 112)
    results.append(_check('fillet_joint_excluded', 'IP-5.7.2(c)', None if fillet_joint is None else not fillet_joint, 112))
    return tuple(results)

def review_special_joint(*, ip382_qualified=None, separation_resisted_under_service_loads=None, mechanical_or_welded_interlock=None, bell_or_gland_excluded=None):
    return (_check('ip382_qualified', 'IP-5.8', ip382_qualified, _piping_reference_rc3('rc3:b3112.ip54_58_joints:200:61')), Finding('additional_requirements_to_be_determined', 'IP-5.8', 'source_open_item', _piping_reference_rc3('rc3:b3112.ip54_58_joints:201:90')), _check('separation_resisted_under_service_loads', 'IP-5.8(a)', separation_resisted_under_service_loads, _piping_reference_rc3('rc3:b3112.ip54_58_joints:202:112')), _check('mechanical_or_welded_interlock', 'IP-5.8(b)', mechanical_or_welded_interlock, _piping_reference_rc3('rc3:b3112.ip54_58_joints:203:94')), _check('bell_or_gland_excluded', 'IP-5.8(c)', bell_or_gland_excluded, _piping_reference_rc3('rc3:b3112.ip54_58_joints:204:78')))

def validate_stored_case(case):
    """Replay declared service-joint routes without qualifying actual design."""
    if case.get('wrapper') != 'review_ip_service_joint':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'kind' in inputs) or case.get('provider_bindings'):
        raise ValueError('Stored service joint case has invalid input/result shape')
    kind = args[0] if args else inputs.get('kind')
    if not isinstance(kind, str) or isinstance(kind, Enum):
        raise ValueError('Stored service joint requires its literal kind role')
    handlers = {'expanded': ('IP-5.4', review_expanded_joint), 'taper_threaded': ('IP-5.5.1', review_taper_threaded), 'straight_threaded': ('IP-5.5.2', review_straight_threaded), 'tubing': ('IP-5.5.3', review_tubing_joint), 'brazed': ('IP-5.7.2', review_brazed_joint), 'special': ('IP-5.8', review_special_joint)}
    remaining = {k: v for k, v in inputs.items() if k != 'kind'}
    if kind in {'caulked', 'soldered', 'soldered_fillet'}:
        if remaining:
            raise ValueError('Prohibited service joint takes no evidence')
        clause = 'IP-5.6' if kind == 'caulked' else 'IP-5.7.1'
        expected = (review_prohibited_joint(kind),)
    elif kind in handlers:
        clause, handler = handlers[kind]
        expected = handler(**remaining)
    else:
        raise ValueError('Unknown stored service joint kind')
    if case.get('clause_id') != clause:
        raise ValueError('Stored service joint kind and source scope differ')
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored service joint findings contradict declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or not {f.clause.split('(')[0] for f in expected} <= sources.keys():
        raise ValueError('Stored service joint result lacks applicable source groups')
