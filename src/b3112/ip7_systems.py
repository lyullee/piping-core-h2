"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from .ip34_design_evidence import Finding

def _finding(field, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 121)

def _validate(evidence, expected_type):
    if type(evidence) is not expected_type:
        raise ValueError(f'Expected native {expected_type.__name__}')
    for field, value in vars(evidence).items():
        _finding(field, 'IP-7', value)

@owned_record
@dataclass(frozen=True)
class InstrumentEvidence:
    instrument_connection_piping: bool | None = None
    instrument_or_sealed_responsive_tubing: bool | None = None
    applicable_code_requirements_met: bool | None = None
    small_connection: bool | None = None
    mechanical_strength_and_fatigue_considered: bool | None = None
    hydrogen_blowdown_or_bleed: bool | None = None
    safe_disposal_considered: bool | None = None

def review_instrument(evidence: InstrumentEvidence) -> tuple[Finding, ...]:
    _validate(evidence, InstrumentEvidence)
    if evidence.instrument_or_sealed_responsive_tubing is True or evidence.instrument_connection_piping is False:
        return (Finding('scope', 'IP-7.1.1', 'not_applicable', _piping_reference_rc3('rc3:b3112.ip7_systems:39:63')),)
    if evidence.instrument_connection_piping is None or evidence.instrument_or_sealed_responsive_tubing is None:
        return (_finding('scope', 'IP-7.1.1', None),)
    return (_finding('applicable_code_requirements_met', 'IP-7.1.2', evidence.applicable_code_requirements_met), *_conditional(evidence, 'small_connection', 'mechanical_strength_and_fatigue_considered', 'IP-7.1.2(a)'), *_conditional(evidence, 'hydrogen_blowdown_or_bleed', 'safe_disposal_considered', 'IP-7.1.2(b)'))

def _conditional(evidence, selector, field, clause):
    applies = getattr(evidence, selector)
    if applies is False:
        return ()
    if applies is None:
        return (_finding(selector, clause, None),)
    return (_finding(field, clause, getattr(evidence, field)),)

@owned_record
@dataclass(frozen=True)
class StopValveEvidence:
    full_area: bool | None = None
    capacity_and_operation_preserved: bool | None = None
    worst_simultaneous_closure_preserves_capacity: bool | None = None
    lockable_or_sealable_in_either_position: bool | None = None

def review_stop_valve(evidence: StopValveEvidence) -> tuple[Finding, ...]:
    """Check the two independent alternative sets for relief stop valves."""
    _validate(evidence, StopValveEvidence)
    area_ok = True if evidence.full_area is True else evidence.capacity_and_operation_preserved if evidence.full_area is False else True if evidence.capacity_and_operation_preserved is True else None
    alternatives = (evidence.worst_simultaneous_closure_preserves_capacity, evidence.lockable_or_sealable_in_either_position)
    control_ok = True if True in alternatives else None if None in alternatives else False
    return (_finding('area_or_capacity_and_operation', 'IP-7.2.1(a)–(b)', area_ok), _finding('closure_control_or_locking', 'IP-7.2.1(c)–(d)', control_ok))

@owned_record
@dataclass(frozen=True)
class DischargeEvidence:
    blockage_accumulation_prevented: bool | None = None
    atmospheric_discharge: bool | None = None
    no_impingement_and_directed_away_from_personnel: bool | None = None
    reactions_considered_and_strength_adequate: bool | None = None
    hydrogen_temperature_increase_considered: bool | None = None

def review_discharge(evidence: DischargeEvidence) -> tuple[Finding, ...]:
    _validate(evidence, DischargeEvidence)
    clause = 'IP-7.2.2'
    return (_finding('blockage_accumulation_prevented', clause, evidence.blockage_accumulation_prevented), *_conditional(evidence, 'atmospheric_discharge', 'no_impingement_and_directed_away_from_personnel', clause), _finding('reactions_considered_and_strength_adequate', clause, evidence.reactions_considered_and_strength_adequate), _finding('hydrogen_temperature_increase_considered', clause, evidence.hydrogen_temperature_increase_considered))

@owned_record
@dataclass(frozen=True)
class DeviceEvidence:
    required_by_ip213: bool | None = None
    bpvc_with_ip72_substitutions_met: bool | None = None
    all_protected_systems_in_capacity_basis: bool | None = None
    set_pressure_bpvc_met: bool | None = None
    maximum_relief_pressure_bpvc_met: bool | None = None

@owned_record
@dataclass(frozen=True)
class DeviceReview:
    findings: tuple[Finding, ...]
    bpvc_included: tuple[str, ...] = ('UG-125(c)', 'UG-126', 'UG-127', 'UG-132–UG-136')
    bpvc_excluded: tuple[str, ...] = ('UG-135(e)', 'UG-136(c)')
    substitutions: tuple[tuple[str, str], ...] = _piping_reference('b3112.ip7_systems:114:49')

def review_device(evidence: DeviceEvidence) -> DeviceReview:
    _validate(evidence, DeviceEvidence)
    checks = list(_conditional(evidence, 'required_by_ip213', 'bpvc_with_ip72_substitutions_met', 'IP-7.2.3(a)'))
    for field, clause in _piping_reference('b3112.ip7_systems:122:25'):
        checks.append(_finding(field, clause, getattr(evidence, field)))
    return DeviceReview(tuple(checks))

def review_relief_system(*, stop_valve_present=None, stop_valve=None, discharge=DischargeEvidence(), device=DeviceEvidence()):
    """Review one relief path under IP-7.2, with evidence for each applicable subsection."""
    if stop_valve_present is not None and type(stop_valve_present) is not bool:
        raise ValueError('stop_valve_present must be bool or None')
    if stop_valve is not None and stop_valve_present is False:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip7_systems:133:25'))
    if stop_valve_present is True or stop_valve is not None:
        valve_findings = review_stop_valve(StopValveEvidence() if stop_valve is None else stop_valve)
    else:
        status = 'not_applicable' if stop_valve_present is False else 'needs_evidence'
        valve_findings = (Finding('stop_valve_present', 'IP-7.2.1', status, _piping_reference_rc3('rc3:b3112.ip7_systems:138:76')),)
    device_review = review_device(device)
    findings = valve_findings + review_discharge(discharge) + device_review.findings
    statuses = {finding.status for finding in findings}
    status = next((value for value in ('not_met', 'needs_evidence', 'met') if value in statuses), 'not_applicable')
    return {'findings': findings, 'system_findings': (Finding('relief_path_requirements_met', 'IP-7.2', status, _piping_reference_rc3('rc3:b3112.ip7_systems:146:86')),), 'device_review': device_review}

def validate_stored_case(case):
    """Replay IP7 declarations, summary precedence and BPVC referral metadata."""
    routes = {'review_ip_instrument_piping': (review_instrument, {'IP-7.1.1', 'IP-7.1.2'}), 'review_ip_relief_stop_valve': (review_stop_valve, {'IP-7.2.1'}), 'review_ip_relief_discharge': (review_discharge, {'IP-7.2.2'}), 'review_ip_relief_device': (review_device, {'IP-7.2.3'}), 'review_ip_relief_system': (review_relief_system, {'IP-7.2'})}
    wrapper = case.get('wrapper')
    if wrapper not in routes:
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    fn, clauses = routes[wrapper]
    system = wrapper == 'review_ip_relief_system'
    allowed = {'stop_valve_present', 'stop_valve', 'discharge', 'device'} if system else {'evidence'}
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > (0 if system else 1) or (args and 'evidence' in inputs) or set(inputs) - allowed or (not isinstance(payload, Mapping)) or case.get('provider_bindings') or (case.get('clause_id') not in clauses):
        raise ValueError('Stored IP7 case has invalid source/input/result shape')
    codec = native_codec()
    if system:
        expected = fn(**inputs)
        if type(payload.get('device_review')) is not DeviceReview:
            raise ValueError('Stored relief system requires native DeviceReview')
        for key in ('findings', 'system_findings', 'device_review'):
            if codec.dumps(payload.get(key)) != codec.dumps(expected[key]):
                raise ValueError('Stored relief summary/device metadata contradict declared inputs')
        needed = {'IP-7.2', 'IP-7.2.1', 'IP-7.2.2', 'IP-7.2.3'}
    else:
        expected = fn(args[0] if args else inputs.get('evidence'))
        if wrapper == 'review_ip_relief_device':
            if type(payload.get('review')) is not DeviceReview or codec.dumps(payload['review']) != codec.dumps(expected):
                raise ValueError('Stored BPVC references/substitutions/findings contradict declared device')
            expected = expected.findings
        if codec.dumps(payload.get('findings')) != codec.dumps(expected):
            raise ValueError('Stored IP7 findings contradict declared inputs')
        needed = {finding.clause.split('(')[0] for finding in expected}
    sources = payload.get('source_lines')
    proof = payload.get('rule_evidence')
    scope_only = wrapper == 'review_ip_instrument_piping' and len(expected) == 1 and (expected[0].field == 'scope')
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or (not isinstance(proof, (tuple, list))) or (not proof and (not scope_only)):
        raise ValueError('Stored IP7 result lacks applicable source evidence')
