"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from .enum_contracts import coerce_enum
from .ip32_coefficient import TemperatureUnit
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class SelectionEvidence:
    all_components_listed: bool | None = None
    unlisted_components_meet_ip224: bool | None = None
    joint_design_and_installation_factors_considered: bool | None = None
    facings_suitable: bool | None = None
    seating_load_compatible: bool | None = None
    gasket_material_suitable: bool | None = None
    temperature_far_from_ambient: bool = False
    gasket_subject_to_cold_flow: bool = False
    moderate_temperature_low_pressure_or_vacuum: bool = False
    facing_finish_considered: bool | None = None

def _finding(field, clause, value, page=110):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_flange_selection(evidence: SelectionEvidence) -> tuple[Finding, ...]:
    if type(evidence) is not SelectionEvidence:
        raise ValueError('evidence must be native SelectionEvidence')
    for name in ('temperature_far_from_ambient', 'gasket_subject_to_cold_flow', 'moderate_temperature_low_pressure_or_vacuum'):
        if type(getattr(evidence, name)) is not bool:
            raise ValueError(f'{name} must be bool')
    for field, value in vars(evidence).items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    checks = []
    if evidence.all_components_listed is False:
        checks.append(_finding('unlisted_components_meet_ip224', 'IP-5.3.1(b)', evidence.unlisted_components_meet_ip224, 109))
    else:
        checks.append(_finding('all_components_listed', 'IP-5.3.1(a)', evidence.all_components_listed, 109))
    for field, clause in _piping_reference('b3112.ip53_selection:49:25'):
        checks.append(_finding(field, clause, getattr(evidence, field), 110 if clause.endswith('(b)') else 109))
    for field, clause, page, needed in (('consider_joint_design_and_installation', 'IP-5.3.2', _piping_reference_rc3('rc3:b3112.ip53_selection:54:63'), evidence.joint_design_and_installation_factors_considered is not True), ('consider_gasket_resistant_to_cold_flow', 'IP-5.3.4(b)', _piping_reference_rc3('rc3:b3112.ip53_selection:56:66'), evidence.temperature_far_from_ambient), ('consider_full_face_gasket_on_flat_face', 'IP-5.3.4(c)', _piping_reference_rc3('rc3:b3112.ip53_selection:58:66'), evidence.gasket_subject_to_cold_flow and evidence.moderate_temperature_low_pressure_or_vacuum), ('consider_gasket_confining_facing', 'IP-5.3.4(c)', _piping_reference_rc3('rc3:b3112.ip53_selection:60:60'), evidence.gasket_subject_to_cold_flow and (not evidence.moderate_temperature_low_pressure_or_vacuum)), ('consider_facing_finish', 'IP-5.3.4(d)', _piping_reference_rc3('rc3:b3112.ip53_selection:62:50'), evidence.facing_finish_considered is not True)):
        if needed:
            checks.append(Finding(field, clause, 'recommendation', page))
    return tuple(checks)

@owned_record
@dataclass(frozen=True)
class FlangeBoltingInput:
    smys: Decimal
    stress_unit: str
    metal_temperature: Decimal
    temperature_unit: str
    metallic_gasket: bool
    b165_class: int | None = None
    thermal_cycling_relaxation_possible: bool | None = None
    strain_hardened_hardware: bool | None = None
    controlled_bolting_service: bool = False
    listed_bolting: bool | None = None
    bolting_route_met: bool | None = None
    gasket_seated_and_tightness_maintained: bool | None = None
    low_yield_tightness_calculation_met: bool | None = None
    carbon_steel: bool = False
    galvanized: bool | None = None
    matching_heavy_hex_nuts: bool | None = None
    restricted_flange_standard: bool = False
    both_flat_with_full_face_gasket: bool | None = None
    qualified_sequence_and_torque_limits: bool | None = None

@owned_record
@dataclass(frozen=True)
class BoltingSelection:
    low_yield_strength: bool
    carbon_steel_permission_applies: bool
    findings: tuple[Finding, ...]

def review_flange_bolting(data: FlangeBoltingInput) -> BoltingSelection:
    if type(data) is not FlangeBoltingInput:
        raise ValueError('data must be native FlangeBoltingInput')
    for name in ('smys', 'metal_temperature'):
        value = getattr(data, name)
        if not isinstance(value, Decimal) or not value.is_finite() or (name == 'smys' and value <= 0):
            raise ValueError(f'Invalid {name}')
    if isinstance(data.stress_unit, Enum):
        raise TypeError('stress_unit requires its MPa/ksi string role, not an Enum domain')
    unit = coerce_enum(TemperatureUnit, data.temperature_unit, field='temperature_unit')
    if data.stress_unit not in ('MPa', 'ksi'):
        raise ValueError('Use MPa or ksi and C or F')
    if data.metal_temperature < (Decimal(_piping_reference_rc3('rc3:b3112.ip53_selection:113:41')) if unit is TemperatureUnit.CELSIUS else Decimal(_piping_reference_rc3('rc3:b3112.ip53_selection:113:100'))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip53_selection:114:25'))
    if data.b165_class is not None and (type(data.b165_class) is not int or data.b165_class <= 0):
        raise ValueError('b165_class must be a positive integer or None')
    for name, value in vars(data).items():
        if name in {'smys', 'metal_temperature', 'stress_unit', 'temperature_unit', 'b165_class'}:
            continue
        if type(value) is not bool and (value is not None or name in {'metallic_gasket', 'controlled_bolting_service', 'carbon_steel', 'restricted_flange_standard'}):
            raise ValueError(f'Invalid {name}')
    low = data.smys <= (207 if data.stress_unit == 'MPa' else 30)
    t_min, t_max = _piping_reference('b3112.ip53_selection:124:19') if data.temperature_unit == 'C' else _piping_reference('b3112.ip53_selection:124:67')
    permission = data.carbon_steel and (not data.metallic_gasket) and (data.b165_class is not None) and (data.b165_class <= 300) and (t_min <= data.metal_temperature <= t_max)
    checks = []
    if data.controlled_bolting_service:
        checks.append(Finding('consider_controlled_bolting', 'IP-5.3.5(a)', 'recommendation', 110))
    if data.thermal_cycling_relaxation_possible is True:
        checks.append(_finding('strain_hardened_hardware', 'IP-5.3.5(b)', data.strain_hardened_hardware))
    elif data.thermal_cycling_relaxation_possible is None:
        checks.append(_finding('thermal_cycling_relaxation_possible', 'IP-5.3.5(b)', None))
    route = 'IP-5.3.5' if data.listed_bolting is None else 'IP-5.3.5(d)' if data.listed_bolting else 'IP-5.3.5(e)'
    checks.append(_finding('bolting_route_met', route, data.bolting_route_met if data.listed_bolting is not None else None))
    checks.append(_finding('gasket_seated_and_tightness_maintained', 'IP-5.3.5(f)', data.gasket_seated_and_tightness_maintained))
    if low and (data.metallic_gasket or (data.b165_class or 0) >= 400):
        checks.append(_finding('low_yield_tightness_calculation_met', 'IP-5.3.5(g)(1)', data.low_yield_tightness_calculation_met))
    elif low and data.b165_class is None:
        checks.append(_finding('low_yield_class_scope', 'IP-5.3.5(g)(1)', None))
    if permission and data.galvanized is not False:
        checks.append(_finding('matching_heavy_hex_nuts' if data.galvanized else 'galvanized', 'IP-5.3.5(g)(2)', data.matching_heavy_hex_nuts if data.galvanized else None))
    if data.carbon_steel:
        permission_status = 'permitted' if permission else 'not_covered'
        if not data.metallic_gasket and t_min <= data.metal_temperature <= t_max and (data.b165_class is None):
            permission_status = 'needs_evidence'
        checks.append(Finding('carbon_steel_bolting_permission', 'IP-5.3.5(g)(2)', permission_status, 110))
    if data.restricted_flange_standard:
        alternatives = (data.both_flat_with_full_face_gasket, data.qualified_sequence_and_torque_limits)
        allowed = True if low or True in alternatives else None if None in alternatives else False
        checks.append(_finding('restricted_flange_bolting', 'IP-5.3.5(g)(3)', allowed))
    return BoltingSelection(low, permission, tuple(checks))

def validate_stored_case(case):
    """Recheck locally declared selection/bolting decisions without source approval."""
    wrapper = case.get('wrapper')
    if wrapper not in {'review_ip_flange_selection', 'review_ip_flange_bolting'}:
        return
    from collections.abc import Mapping
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'evidence' in inputs) or set(inputs) - {'evidence'} or case.get('provider_bindings'):
        raise ValueError('Stored flange selection/bolting case has invalid input/result shape')
    evidence = args[0] if args else inputs.get('evidence')
    codec = native_codec()
    if wrapper == 'review_ip_flange_selection':
        if case.get('clause_id') not in {'IP-5.3.1', 'IP-5.3.2', 'IP-5.3.3', 'IP-5.3.4'}:
            raise ValueError('Stored flange selection source scope differs')
        expected = review_flange_selection(evidence)
    else:
        if case.get('clause_id') != 'IP-5.3.5':
            raise ValueError('Stored flange bolting source scope differs')
        result = review_flange_bolting(evidence)
        expected = result.findings
        if codec.dumps(payload.get('review')) != codec.dumps(result):
            raise ValueError('Stored bolting flags/findings contradict declared inputs')
    if codec.dumps(payload.get('findings')) != codec.dumps(expected):
        raise ValueError('Stored flange findings contradict declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or not {f.clause.split('(')[0] for f in expected} <= sources.keys():
        raise ValueError('Stored flange selection/bolting result lacks applicable source groups')
