"""Common leak-test checks and preparation under IP-10.5.2–IP-10.5.4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from enum import Enum
from fractions import Fraction
from .ip105_leak_review import _either, _finding
from .ip106_hydrostatic import _number
from .ip107_109_leak_tests import PressureUnit
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class PreparationEvidence:
    all_required_joints_and_connections_examined: bool | None = None
    applicable_heat_treatment_complete_before_test: bool | None = None
    test_fluid_thermal_expansion_possible: bool | None = None
    excessive_pressure_precautions_taken: bool | None = None
    near_ductile_brittle_transition: bool | None = None
    brittle_fracture_considered: bool | None = None
    required_joints_welds_and_bonds_exposed: bool | None = None
    sensitive_test_required: bool | None = None
    primed_or_painted_before_test: bool | None = None
    temporary_liquid_load_support_required: bool | None = None
    temporary_liquid_load_support_provided: bool | None = None

def _conditional(field, clause, applies, evidence, page):
    if applies is False:
        return Finding(field, clause, 'not_applicable', page)
    return _finding(field, clause, evidence if applies is True else None, page)

def review_preparation(evidence: PreparationEvidence, *, hold_minutes: Fraction | None=None, preliminary_air_gage_pressure=None, preliminary_pressure_unit: PressureUnit | None=None, component_test_configuration=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate_preparation_inputs(evidence, hold_minutes, preliminary_air_gage_pressure, component_test_configuration)
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    hold_ok = None if hold_minutes is None else _number(hold_minutes, 'hold minutes') >= 10
    painted = evidence.primed_or_painted_before_test
    additional = []
    if preliminary_air_gage_pressure is not None or preliminary_pressure_unit is not None:
        if not isinstance(preliminary_pressure_unit, PressureUnit):
            raise ValueError('preliminary_pressure_unit must be a PressureUnit')
        limit = 170 if preliminary_pressure_unit is PressureUnit.KPA else 25
        pressure = None if preliminary_air_gage_pressure is None else _number(preliminary_air_gage_pressure, 'preliminary air pressure', positive=True)
        additional.append(_finding('preliminary_air_pressure_within_limit', 'IP-10.5.2(a)(3)', None if pressure is None else pressure <= limit))
    if component_test_configuration is not None:
        if component_test_configuration not in ('separate', 'assembled'):
            raise ValueError('component_test_configuration must be separate or assembled')
        additional.append(Finding('component_test_configuration', 'IP-10.5.2(c)(1)', 'permitted', 133))
    return (_finding('minimum_10_minute_hold', 'IP-10.5.2(b)(1)', hold_ok), _finding('all_required_joints_and_connections_examined', 'IP-10.5.2(b)(1)', evidence.all_required_joints_and_connections_examined), _finding('applicable_heat_treatment_complete_before_test', 'IP-10.5.2(b)(2)', evidence.applicable_heat_treatment_complete_before_test), _conditional('excessive_pressure_precautions_taken', 'IP-10.5.2(a)(2)', evidence.test_fluid_thermal_expansion_possible, evidence.excessive_pressure_precautions_taken, _piping_reference_rc3('rc3:b3112.ip105_preparation:71:116')), _conditional('brittle_fracture_considered', 'IP-10.5.2(b)(3)', evidence.near_ductile_brittle_transition, evidence.brittle_fracture_considered, _piping_reference_rc3('rc3:b3112.ip105_preparation:73:101')), _finding('required_joints_welds_and_bonds_exposed', 'IP-10.5.3(a)', evidence.required_joints_welds_and_bonds_exposed, _piping_reference_rc3('rc3:b3112.ip105_preparation:75:67')), _conditional('unpainted_before_sensitive_test', 'IP-10.5.3(a)', evidence.sensitive_test_required, None if painted is None else not painted, _piping_reference_rc3('rc3:b3112.ip105_preparation:77:63')), _conditional('temporary_liquid_load_support_provided', 'IP-10.5.3(b)', evidence.temporary_liquid_load_support_required, evidence.temporary_liquid_load_support_provided, _piping_reference_rc3('rc3:b3112.ip105_preparation:80:70')), *additional)

class IsolationMethod(str, Enum):
    DISCONNECTED = 'disconnected'
    BLIND = 'blind'
    VALVE = 'valve'
    OTHER = 'other'

def review_excluded_equipment(*, method: IsolationMethod | None=None, effective_isolation: bool | None=None, valve_and_closure_suitable_for_test_pressure: bool | None=None) -> tuple[Finding, ...]:
    """Assess equipment outside the test boundary under IP-10.5.4."""
    if method is not None and (not isinstance(method, IsolationMethod)):
        raise ValueError('method must be an IsolationMethod')
    clause = 'IP-10.5.4'
    findings = [_finding('disconnected_or_effectively_isolated', clause, True if method is IsolationMethod.DISCONNECTED else effective_isolation, _piping_reference_rc3('rc3:b3112.ip105_preparation:102:98'))]
    if method is IsolationMethod.VALVE:
        findings.append(_finding('valve_and_closure_suitable_for_test_pressure', clause, valve_and_closure_suitable_for_test_pressure, 134))
    if method is None:
        findings.append(_finding('isolation_method_known', clause, None, 134))
    return tuple(findings)

def _validate_preparation_inputs(evidence, hold_minutes, preliminary_pressure, configuration):
    if type(evidence) is not PreparationEvidence:
        raise ValueError('Provide native PreparationEvidence')
    for value in (hold_minutes, preliminary_pressure):
        if isinstance(value, Enum):
            raise ValueError('Preparation quantities cannot be an Enum domain')
    if hold_minutes is not None and _number(hold_minutes, 'hold minutes') < 0:
        raise ValueError('Hold minutes must be nonnegative')
    if configuration is not None and (not isinstance(configuration, str) or isinstance(configuration, Enum)):
        raise ValueError('Component test configuration requires its string role')

def _preparation_call(wrapper, inputs, args, *, entry_point='review_preparation'):
    """Resolve only the two existing preparation execution paths."""
    from collections.abc import Mapping
    if wrapper == 'review_ip_positioned_leak_test_preparation':
        if not isinstance(args, (tuple, list)) or not args or args[0] != entry_point:
            return None
        if tuple(args) != (entry_point,) or not isinstance(inputs, Mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip105_preparation:132:29'))
        return ((), dict(inputs))
    if wrapper == 'evaluate_registered_function' and isinstance(inputs, Mapping):
        if inputs.get('python_module') != __name__ or inputs.get('entry_point') != entry_point:
            return None
        if not isinstance(args, (tuple, list)) or args:
            raise ValueError('Registered preparation uses its nested call arguments')
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Preparation requires tuple arguments and mapping inputs')
        return (call_args, {} if values is None else dict(values))
    return None

def validate_context(wrapper, inputs, args, unit_basis):
    expansion = _preparation_call(wrapper, inputs, args, entry_point='review_expansion_joint_test')
    if expansion is not None:
        if unit_basis.get('pressure_basis') not in (None, 'gauge'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip105_preparation:150:29'))
        return
    resolved = _preparation_call(wrapper, inputs, args)
    if resolved is None:
        return
    _, values = resolved
    if values.get('hold_minutes') is not None and unit_basis.get('time') not in (None, 'min', 'minute', 'minutes'):
        raise ValueError('Preparation hold is in minutes and conflicts with the evaluation time basis')
    unit = values.get('preliminary_pressure_unit')
    if unit is not None or values.get('preliminary_air_gage_pressure') is not None:
        if unit_basis.get('pressure_basis') not in (None, 'gauge'):
            raise ValueError('Preliminary air gauge pressure conflicts with the evaluation pressure basis')
        if isinstance(unit, PressureUnit):
            compatible = ('kPa',) if unit is PressureUnit.KPA else ('psi', 'psig')
            if unit_basis.get('pressure') is not None and unit_basis['pressure'] not in compatible:
                raise ValueError('Preliminary air pressure unit conflicts with the evaluation pressure unit')

def validate_stored_case(case):
    """Replay preparation without treating construction or source pages as approval."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args = (case.get('wrapper'), case.get('inputs'), case.get('args', ()))
    resolved = _preparation_call(wrapper, inputs, args)
    if resolved is None:
        payload = case.get('result')
        candidates = [inputs]
        for container in (inputs, payload):
            if isinstance(container, Mapping):
                candidates.append(container.get('call_inputs'))
                nested_args = container.get('call_args', ())
                if isinstance(nested_args, (tuple, list)) and any((type(value) is PreparationEvidence for value in nested_args)):
                    raise ValueError('Preparation evidence is paired with the wrong stored operation')
        if any((isinstance(value, Mapping) and type(value.get('evidence')) is PreparationEvidence for value in candidates)):
            raise ValueError('Preparation evidence is paired with the wrong stored operation')
        return
    clause, payload = (case.get('clause_id'), case.get('result'))
    if clause not in ('IP-10.5.2', 'IP-10.5.3') or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored preparation requires its native clause and result envelope')
    call_args, values = resolved
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != clause or payload.get('requested_clause_id') != clause or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'review_preparation') or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored preparation contradicts its owned call identity or inputs')
    try:
        signature(review_preparation).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored preparation inputs do not match the callable') from exc
    expected = review_preparation(*call_args, **values)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored preparation findings contradict declared inputs')
    if wrapper == 'review_ip_positioned_leak_test_preparation' or 'findings' in payload:
        if codec.dumps(payload.get('findings')) != codec.dumps(expected):
            raise ValueError('Stored preparation top-level findings contradict the review')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping):
        raise ValueError('Stored preparation lacks its applicable sources')
    for source_clause, page in _piping_reference('b3112.ip105_preparation:215:31'):
        lines = sources.get(source_clause)
        if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines)):
            raise ValueError('Stored preparation lacks an applicable source page')

def external_pressure_test_minimum(external_differential_pressure, unit: PressureUnit) -> Fraction:
    """Calculate the minimum internal gauge pressure under IP-10.5.2(d)."""
    if not isinstance(unit, PressureUnit):
        raise ValueError('unit must be a PressureUnit')
    differential = _number(external_differential_pressure, _piping_reference_rc3('rc3:b3112.ip105_preparation:230:59'), positive=True)
    return max(Fraction(_piping_reference_rc3('rc3:b3112.ip105_preparation:231:24'), _piping_reference_rc3('rc3:b3112.ip105_preparation:231:27')) * differential, 105 if unit is PressureUnit.KPA else 15)

def review_flanged_joint_exemption(*, connects_previously_tested_components_or_subassemblies: bool | None=None, blank_or_blind_isolates_equipment_or_piping: bool | None=None) -> Finding:
    """Assess the two permitted grounds for omitting the flange leak test."""
    clause = 'IP-10.5.2(c)(2)'
    for name, value in (('connects_previously_tested_components_or_subassemblies', connects_previously_tested_components_or_subassemblies), ('blank_or_blind_isolates_equipment_or_piping', blank_or_blind_isolates_equipment_or_piping)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    return _finding('flanged_joint_exemption_eligible', clause, _either(connects_previously_tested_components_or_subassemblies, blank_or_blind_isolates_equipment_or_piping))

@owned_record
@dataclass(frozen=True)
class JacketTestEvidence:
    internal_line_tested_on_more_critical_design_basis: bool | None = None
    incomplete_jacket_needed_for_visual_access: bool | None = None
    internal_line_tested_before_jacket_completion: bool | None = None
    engineering_design_specifies_alternative_jacket_test: bool | None = None
    jacket_test_per_ip1051_on_jacket_design_pressure: bool | None = None
    jacket_test_per_engineering_design: bool | None = None

def review_jacketed_piping(evidence: JacketTestEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(evidence) is not JacketTestEvidence:
        raise ValueError('Provide native JacketTestEvidence')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    override = evidence.engineering_design_specifies_alternative_jacket_test
    jacket_ok = None
    if override is True:
        jacket_ok = evidence.jacket_test_per_engineering_design
    elif override is False:
        jacket_ok = evidence.jacket_test_per_ip1051_on_jacket_design_pressure
    return (_finding('internal_line_tested_on_more_critical_design_basis', 'IP-10.5.2(e)(1)', evidence.internal_line_tested_on_more_critical_design_basis, _piping_reference_rc3('rc3:b3112.ip105_preparation:278:78')), _conditional('internal_line_tested_before_jacket_completion', 'IP-10.5.2(e)(1)', evidence.incomplete_jacket_needed_for_visual_access, evidence.internal_line_tested_before_jacket_completion, _piping_reference_rc3('rc3:b3112.ip105_preparation:281:77')), _finding('jacket_test_on_applicable_basis', 'IP-10.5.2(e)(2)', jacket_ok, _piping_reference_rc3('rc3:b3112.ip105_preparation:282:82')))

def validate_stored_jacket_case(case):
    """Recompute distinct line, access-timing and selected jacket-basis findings."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args = (case.get('wrapper'), case.get('inputs'), case.get('args', ()))
    resolved = _preparation_call(wrapper, inputs, args, entry_point='review_jacketed_piping')
    if resolved is None:
        payload = case.get('result')
        candidates = [inputs]
        for container in (inputs, payload):
            if isinstance(container, Mapping):
                candidates.append(container.get('call_inputs'))
                nested_args = container.get('call_args', ())
                if isinstance(nested_args, (tuple, list)) and any((type(value) is JacketTestEvidence for value in nested_args)):
                    raise ValueError('Jacket evidence is paired with the wrong stored operation')
        if any((isinstance(value, Mapping) and type(value.get('evidence')) is JacketTestEvidence for value in candidates)):
            raise ValueError('Jacket evidence is paired with the wrong stored operation')
        return
    payload = case.get('result')
    if case.get('clause_id') != 'IP-10.5.2' or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored jacket test requires its native clause and result envelope')
    call_args, values = resolved
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != 'IP-10.5.2' or payload.get('requested_clause_id') != 'IP-10.5.2' or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'review_jacketed_piping') or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored jacket test contradicts its owned call identity or inputs')
    try:
        signature(review_jacketed_piping).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored jacket-test inputs do not match the callable') from exc
    expected = review_jacketed_piping(*call_args, **values)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored jacket-test findings contradict declared inputs')
    if wrapper == 'review_ip_positioned_leak_test_preparation' or 'findings' in payload:
        if codec.dumps(payload.get('findings')) != codec.dumps(expected):
            raise ValueError('Stored jacket-test top findings contradict the review')
    sources = payload.get('source_lines')
    lines = sources.get('IP-10.5.2') if isinstance(sources, Mapping) else None
    if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip105_preparation:334:96')) for line in lines)):
        raise ValueError('Stored jacket test lacks its applicable source page')

@owned_record
@dataclass(frozen=True)
class ExpansionJointTestEvidence:
    external_main_anchors_required: bool
    self_restrained_and_manufacturer_shop_tested: bool
    sensitive_test_required: bool
    installed_during_test: bool
    temporary_joint_or_anchor_restraint_used: bool
    main_anchor_loads_limited_by_temporary_restraint: bool | None = None
    anchor_load_restraint_necessary: bool | None = None

def review_expansion_joint_test(evidence: ExpansionJointTestEvidence, *, system_test_gage_pressure, actual_system_test_gage_pressure, bellows_design_gage_pressure=None, manufacturer_test_gage_pressure=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate_expansion_test_inputs(evidence, system_test_gage_pressure, actual_system_test_gage_pressure, bellows_design_gage_pressure, manufacturer_test_gage_pressure)
    for index, field in enumerate(fields(evidence)):
        value = getattr(evidence, field.name)
        if type(value) is not bool and (index < 5 or value is not None):
            raise ValueError(f'{field.name} requires boolean evidence')
    target = _number(system_test_gage_pressure, _piping_reference_rc3('rc3:b3112.ip105_preparation:369:48'), positive=True)
    actual = _number(actual_system_test_gage_pressure, 'actual test pressure', positive=True)
    installed = evidence.installed_during_test
    bellows = bellows_design_gage_pressure is not None
    bellows_limit = None
    if bellows:
        bellows_limit = Fraction(_piping_reference_rc3('rc3:b3112.ip105_preparation:375:33'), _piping_reference_rc3('rc3:b3112.ip105_preparation:375:36')) * _number(bellows_design_gage_pressure, 'bellows design pressure', positive=True)
    unrestrained_pressure = target if bellows_limit is None else min(target, bellows_limit)
    higher_pressure = actual > unrestrained_pressure
    required_pressure = unrestrained_pressure if installed else target
    bellows_removed_for_higher_test = bellows and higher_pressure and (not installed)
    included_or_eligible = installed or (not evidence.sensitive_test_required and evidence.self_restrained_and_manufacturer_shop_tested) or (not evidence.sensitive_test_required and bellows_removed_for_higher_test)
    if evidence.external_main_anchors_required:
        included_or_eligible = installed or (not evidence.sensitive_test_required and bellows_removed_for_higher_test)
    findings = [_finding('tested_in_place_or_eligible_for_exclusion', 'IP-10.5.3(c)(1)-(2)', included_or_eligible, _piping_reference_rc3('rc3:b3112.ip105_preparation:389:107')), _finding('applicable_test_pressure_reached', 'IP-10.5.3(c)(3)', actual >= required_pressure, _piping_reference_rc3('rc3:b3112.ip105_preparation:390:101'))]
    if not higher_pressure or not bellows:
        findings.append(_conditional(_piping_reference('b3112.ip105_preparation:393:37'), 'IP-10.5.3(c)(3)', installed, not evidence.temporary_joint_or_anchor_restraint_used, 134))
    if bellows and installed:
        within_manufacturer_limit = None if manufacturer_test_gage_pressure is None else actual <= _number(manufacturer_test_gage_pressure, 'manufacturer test pressure', positive=True)
        findings.append(_finding('within_manufacturer_test_pressure', 'IP-10.5.3(c)(3)', within_manufacturer_limit, 134))
        if higher_pressure:
            restraints_effective = evidence.main_anchor_loads_limited_by_temporary_restraint if evidence.temporary_joint_or_anchor_restraint_used else False
            findings.append(_conditional('main_anchor_loads_limited_if_necessary', 'IP-10.5.3(d)', evidence.anchor_load_restraint_necessary, restraints_effective, 134))
    return tuple(findings)

def _validate_expansion_test_inputs(evidence, target, actual, bellows, manufacturer):
    if type(evidence) is not ExpansionJointTestEvidence:
        raise ValueError('Provide native ExpansionJointTestEvidence')
    for name, value, required in ((_piping_reference_rc3('rc3:b3112.ip105_preparation:417:9'), target, True), ('actual test pressure', actual, True), ('bellows design pressure', bellows, False), ('manufacturer test pressure', manufacturer, False)):
        if required or value is not None:
            if isinstance(value, Enum):
                raise ValueError(f'{name} cannot be an Enum domain')
            _number(value, name, positive=True)

def validate_stored_expansion_case(case):
    """Replay expansion inclusion, pressure limits and restraint findings."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args = (case.get('wrapper'), case.get('inputs'), case.get('args', ()))
    resolved = _preparation_call(wrapper, inputs, args, entry_point='review_expansion_joint_test')
    if resolved is None:
        payload = case.get('result')
        candidates = [inputs]
        for container in (inputs, payload):
            if isinstance(container, Mapping):
                candidates.append(container.get('call_inputs'))
                nested_args = container.get('call_args', ())
                if isinstance(nested_args, (tuple, list)) and any((type(value) is ExpansionJointTestEvidence for value in nested_args)):
                    raise ValueError('Expansion-test evidence is paired with the wrong stored operation')
        if any((isinstance(value, Mapping) and type(value.get('evidence')) is ExpansionJointTestEvidence for value in candidates)):
            raise ValueError('Expansion-test evidence is paired with the wrong stored operation')
        return
    payload = case.get('result')
    if case.get('clause_id') != 'IP-10.5.3' or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored expansion test requires its native clause and result envelope')
    call_args, values = resolved
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != 'IP-10.5.3' or payload.get('requested_clause_id') != 'IP-10.5.3' or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'review_expansion_joint_test') or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored expansion test contradicts its owned call identity or inputs')
    try:
        signature(review_expansion_joint_test).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored expansion-test inputs do not match the callable') from exc
    expected = review_expansion_joint_test(*call_args, **values)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored expansion-test findings contradict declared inputs')
    if wrapper == 'review_ip_positioned_leak_test_preparation' or 'findings' in payload:
        if codec.dumps(payload.get('findings')) != codec.dumps(expected):
            raise ValueError('Stored expansion-test top findings contradict the review')
    sources = payload.get('source_lines')
    lines = sources.get('IP-10.5.3') if isinstance(sources, Mapping) else None
    if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip105_preparation:474:96')) for line in lines)):
        raise ValueError('Stored expansion test lacks its applicable source page')
