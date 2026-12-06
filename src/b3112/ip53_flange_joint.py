"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass, fields
from decimal import Decimal
from .ip32_coefficient import TemperatureUnit
from .ip34_design_evidence import Finding
from .ip4_components import BoltingEvidence, review_bolting, _validate_bolting_evidence

@owned_record
@dataclass(frozen=True)
class FlangeJointEvidence:
    different_ratings: bool | None = None
    joint_rating_within_lower_rating: bool | None = None
    torque_protects_lower_rated_flange: bool | None = None
    metallic_to_nonmetallic: bool | None = None
    both_flat_faced: bool | None = None
    full_face_gasket: bool | None = None
    gasket_ends_at_inner_bolt_edge: bool | None = None
    torque_protects_nonmetallic_flange: bool | None = None
    slip_on: bool | None = None
    cyclic_loading: bool | None = None
    double_welded: bool | None = None
    interweld_space_vented: bool | None = None
    many_large_temperature_cycles: bool | None = None
    socket_welding_flange: bool | None = None
    ip522b_met: bool | None = None
    threaded_flange: bool | None = None
    ip55_met: bool | None = None

def review_flange_joint(evidence: FlangeJointEvidence, *, temperature: Decimal | None=None, unit: TemperatureUnit=TemperatureUnit.CELSIUS, tapped_holes: BoltingEvidence | None=None) -> tuple[Finding, ...]:
    """Return service findings for flange configuration and assembly."""
    if type(evidence) is not FlangeJointEvidence:
        raise ValueError('evidence must be native FlangeJointEvidence')
    unit = coerce_enum(TemperatureUnit, unit, field='unit')
    if temperature is not None and (not isinstance(temperature, Decimal) or not temperature.is_finite()):
        raise ValueError('temperature must be a finite Decimal or None')
    if temperature is not None and temperature < (Decimal(_piping_reference_rc3('rc3:b3112.ip53_flange_joint:50:16')) if unit is TemperatureUnit.CELSIUS else Decimal(_piping_reference_rc3('rc3:b3112.ip53_flange_joint:50:75'))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip53_flange_joint:52:25'))
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    findings = []

    def add(field, clause, value):
        findings.append(Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 110))

    def require_if(selector, requirement, clause):
        active = getattr(evidence, selector)
        if active is None:
            add(selector, clause, None)
        elif active:
            add(requirement, clause, getattr(evidence, requirement))
    if tapped_holes is not None:
        _validate_bolting_evidence(tapped_holes)
        engagement = review_bolting(BoltingEvidence(False, True, nominal_thread_diameter=tapped_holes.nominal_thread_diameter, thread_engagement=tapped_holes.thread_engagement)).findings[0]
        findings.append(Finding(engagement.field, 'IP-5.3.6', engagement.status, 110))
    require_if('different_ratings', 'joint_rating_within_lower_rating', 'IP-5.3.7')
    require_if('different_ratings', 'torque_protects_lower_rated_flange', 'IP-5.3.7')
    if evidence.metallic_to_nonmetallic is True:
        findings.append(Finding('avoid_metal_to_nonmetal_joint', 'IP-5.3.8', 'recommendation', 110))
        add('both_flat_faced', 'IP-5.3.8', evidence.both_flat_faced)
        if evidence.full_face_gasket is not True:
            findings.append(Finding('prefer_full_face_gasket', 'IP-5.3.8', 'recommendation', 110))
        require_if('gasket_ends_at_inner_bolt_edge', 'torque_protects_nonmetallic_flange', 'IP-5.3.8')
    elif evidence.metallic_to_nonmetallic is None:
        add('metallic_to_nonmetallic', 'IP-5.3.8', None)
    if evidence.slip_on is True:
        threshold = -101 if unit is TemperatureUnit.CELSIUS else -150
        if evidence.cyclic_loading is True or (temperature is not None and temperature < threshold):
            add('double_welded', 'IP-5.3.9(a)', evidence.double_welded)
        elif evidence.cyclic_loading is None or temperature is None:
            add('double_weld_trigger', 'IP-5.3.9(a)', None)
        require_if('double_welded', 'interweld_space_vented', 'IP-5.3.9(b)')
        large = evidence.many_large_temperature_cycles
        add('slip_on_avoided_under_large_cycles', 'IP-5.3.9(c)', None if large is None else not large)
    elif evidence.slip_on is None:
        add('slip_on', 'IP-5.3.9', None)
    require_if('socket_welding_flange', 'ip522b_met', 'IP-5.3.10(a)')
    require_if('threaded_flange', 'ip55_met', 'IP-5.3.10(b)')
    return tuple(dict.fromkeys(findings))

def validate_stored_case(case):
    """Recheck declared flange joint findings without qualifying actual design."""
    if case.get('wrapper') != 'review_ip_flange_joint':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'evidence' in inputs) or set(inputs) - {'evidence', 'temperature', 'unit', 'tapped_holes'} or case.get('provider_bindings'):
        raise ValueError('Stored flange joint case has invalid input/result shape')
    if case.get('clause_id') not in {'IP-5.3.6', 'IP-5.3.7', 'IP-5.3.8', 'IP-5.3.9', 'IP-5.3.10'}:
        raise ValueError('Stored flange joint source scope differs')
    evidence = args[0] if args else inputs.get('evidence')
    expected = review_flange_joint(evidence, **{k: v for k, v in inputs.items() if k != 'evidence'})
    if native_codec().dumps(payload.get('findings')) != native_codec().dumps(expected):
        raise ValueError('Stored flange joint findings contradict declared inputs')
    sources = payload.get('source_lines')
    needed = {f.clause.split('(')[0] for f in expected}
    if not isinstance(sources, Mapping) or not needed <= sources.keys():
        raise ValueError('Stored flange joint result lacks applicable source groups')
