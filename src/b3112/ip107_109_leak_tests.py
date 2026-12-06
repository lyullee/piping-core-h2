"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from .ip105_leak_review import _finding
from .ip106_hydrostatic import _number

class PressureUnit(str, Enum):
    KPA = 'kPa'
    PSI = 'psi'

@owned_record
@dataclass(frozen=True)
class PneumaticPressures:
    test_gage_pressure: Fraction
    maximum_relief_set_pressure: Fraction
    preliminary_check_pressure: Fraction
    final_examination_pressure: Fraction
    unit: PressureUnit
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:27:20')

@owned_record
@dataclass(frozen=True)
class SensitivePressures:
    minimum_test_gage_pressure: Fraction
    preliminary_check_pressure: Fraction
    unit: PressureUnit
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:36:20')

def _preliminary_pressure(test_pressure, unit):
    if not isinstance(unit, PressureUnit):
        raise ValueError('unit must be a PressureUnit')
    return min(test_pressure / 2, 170 if unit is PressureUnit.KPA else 25)

def pneumatic_pressures(design_gage_pressure, unit: PressureUnit) -> PneumaticPressures:
    """See the public API and extraction documentation."""
    design = _pressure_number(design_gage_pressure, _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:47:52'), positive=True)
    test = Fraction(_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:48:20'), _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:48:24')) * design
    preliminary = _preliminary_pressure(test, unit)
    relief_increment = 345 if unit is PressureUnit.KPA else 50
    return PneumaticPressures(test, test + min(relief_increment, test / 10), preliminary, design, unit)

def sensitive_pressures(design_gage_pressure, selected_test_gage_pressure, unit: PressureUnit) -> SensitivePressures:
    """See the public API and extraction documentation."""
    design = _pressure_number(design_gage_pressure, _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:58:52'), positive=True)
    selected = _pressure_number(selected_test_gage_pressure, 'selected test pressure', positive=True)
    preliminary = _preliminary_pressure(selected, unit)
    minimum = min(105 if unit is PressureUnit.KPA else 15, design / 4)
    return SensitivePressures(minimum, preliminary, unit)

def review_pneumatic_test(design_gage_pressure, unit: PressureUnit, *, relief_set_pressure=None, achieved_test_pressure=None, brittle_failure_precautions_met: bool | None=None, air_or_nonflammable_nontoxic_gas: bool | None=None, preliminary_check_and_joint_examination_met: bool | None=None, gradual_pressurization_and_step_holds_met: bool | None=None, reduced_to_design_pressure_and_examined_per_ip1052b1: bool | None=None):
    """Review observed pressures and evidence against IP-10.7."""
    limits = pneumatic_pressures(design_gage_pressure, unit)
    relief_ok = None if relief_set_pressure is None else _pressure_number(relief_set_pressure, _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:77:46'), positive=True) <= limits.maximum_relief_set_pressure
    test_ok = None if achieved_test_pressure is None else _pressure_number(achieved_test_pressure, 'achieved test pressure', positive=True) == limits.test_gage_pressure
    return tuple((_finding(field, clause, value, 135) for field, clause, value in (('brittle_failure_precautions_met', 'IP-10.7.1', brittle_failure_precautions_met), ('relief_set_pressure', 'IP-10.7.2', relief_ok), ('air_or_nonflammable_nontoxic_gas', 'IP-10.7.3', air_or_nonflammable_nontoxic_gas), ('achieved_test_pressure', 'IP-10.7.4', test_ok), ('preliminary_check_and_joint_examination_met', 'IP-10.7.5', preliminary_check_and_joint_examination_met), ('gradual_pressurization_and_step_holds_met', 'IP-10.7.5', gradual_pressurization_and_step_holds_met), ('reduced_to_design_pressure_and_examined_per_ip1052b1', 'IP-10.7.5', reduced_to_design_pressure_and_examined_per_ip1052b1))))

def review_combined_test(*, pneumatic_requirements_met: bool | None=None, maximum_liquid_gage_pressure=None, applicable_liquid_pressure_limit=None):
    """See the public API and extraction documentation."""
    actual = None if maximum_liquid_gage_pressure is None else _pressure_number(maximum_liquid_gage_pressure, 'maximum liquid pressure', positive=True)
    limit = None if applicable_liquid_pressure_limit is None else _pressure_number(applicable_liquid_pressure_limit, 'liquid pressure limit', positive=True)
    liquid_ok = None if actual is None or limit is None else actual <= limit
    return (_finding('pneumatic_requirements_met', 'IP-10.8', pneumatic_requirements_met, _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:105:86')), _finding('liquid_pressure_within_ip106_limit', 'IP-10.8', liquid_ok, _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:106:77')))

def review_sensitive_test(design_gage_pressure, selected_test_gage_pressure, unit: PressureUnit, *, gas_and_bubble_or_demonstrated_equivalent: bool | None=None, detection_limit_atm_ml_per_s=None, preliminary_check_pressure=None, preliminary_check_completed: bool | None=None, gradual_pressurization_and_step_holds_met: bool | None=None):
    """Supply the smallest detectable leak rate under the actual test conditions."""
    pressures = sensitive_pressures(design_gage_pressure, selected_test_gage_pressure, unit)
    sensitivity = None if detection_limit_atm_ml_per_s is None else _pressure_number(detection_limit_atm_ml_per_s, 'detection limit', positive=True) <= Fraction(_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:120:101'), _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:120:104'))
    preliminary = None if preliminary_check_pressure is None else _pressure_number(preliminary_check_pressure, 'preliminary check pressure', positive=True) == pressures.preliminary_check_pressure
    return tuple((_finding(field, 'IP-10.9', value, 135) for field, value in (('gas_and_bubble_or_demonstrated_equivalent', gas_and_bubble_or_demonstrated_equivalent), ('detection_limit_under_test_conditions', sensitivity), ('selected_test_gage_pressure', selected_test_gage_pressure >= pressures.minimum_test_gage_pressure), ('preliminary_check_pressure', preliminary), ('preliminary_check_completed', preliminary_check_completed), ('gradual_pressurization_and_step_holds_met', gradual_pressurization_and_step_holds_met))))

def _pressure_number(value, name, *, positive=False):
    if isinstance(value, Enum):
        raise ValueError(f'{name} cannot be an Enum domain')
    return _number(value, name, positive=positive)

def _pressure_call(wrapper, inputs, args):
    from collections.abc import Mapping
    clauses = _piping_reference('b3112.ip107_109_leak_tests:142:14')
    if wrapper == 'review_ip_positioned_pressure_leak_test':
        if not isinstance(args, (tuple, list)) or not args or args[0] not in clauses or (not args[0].startswith('review_')):
            return None
        if not isinstance(inputs, Mapping):
            raise ValueError('Pressure-test review requires mapping inputs')
        return (args[_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:150:20')], tuple(args[_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:150:35'):]), dict(inputs), clauses[args[_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:150:68')]])
    if wrapper == 'evaluate_registered_function' and isinstance(inputs, Mapping):
        entry = inputs.get('entry_point')
        if inputs.get('python_module') != __name__ or entry not in clauses:
            return None
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if not isinstance(args, (tuple, list)) or args or type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Pressure-test calculation requires tuple arguments and mapping inputs')
        return (entry, call_args, {} if values is None else dict(values), clauses[entry])
    return None

def validate_context(wrapper, inputs, args, unit_basis):
    from inspect import signature
    resolved = _pressure_call(wrapper, inputs, args)
    if resolved is None:
        return
    entry, call_args, values, _ = resolved
    if unit_basis.get('pressure_basis') not in (None, 'gauge'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:170:25'))
    try:
        bound = signature(globals()[entry]).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Pressure-test inputs do not match the callable') from exc
    if 'unit' in bound.arguments:
        unit = bound.arguments['unit']
        if not isinstance(unit, PressureUnit) or unit_basis.get('pressure') not in (None, unit.value):
            raise ValueError('Pressure-test unit conflicts with the evaluation pressure unit')

def validate_stored_case(case):
    """Replay complete pressure criteria/reviews and their existing owned envelopes."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args, payload = (case.get('wrapper'), case.get('inputs'), case.get('args', ()), case.get('result'))
    resolved = _pressure_call(wrapper, inputs, args)
    if resolved is None:
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), (PneumaticPressures, SensitivePressures)):
            raise ValueError('Pressure-criteria result is paired with the wrong stored operation')
        return
    entry, call_args, values, clauses = resolved
    if case.get('clause_id') not in clauses or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored pressure-test calculation requires its native clause/result envelope')
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != case['clause_id'] or payload.get('requested_clause_id') != case['clause_id'] or (payload.get('python_module') != __name__) or (payload.get('entry_point') != entry) or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored pressure-test calculation contradicts its owned call identity or inputs')
    handler = globals()[entry]
    try:
        signature(handler).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored pressure-test inputs do not match the callable') from exc
    expected = handler(*call_args, **values)
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored pressure-test result contradicts declared inputs')
    if 'findings' in payload and codec.dumps(payload['findings']) != codec.dumps(expected):
        raise ValueError('Stored pressure-test top-level findings contradict the complete review')
    sources = payload.get('source_lines')
    if not isinstance(sources, Mapping) or any((not isinstance(sources.get(clause), (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip107_109_leak_tests:220:100')) for line in sources[clause])) for clause in clauses)):
        raise ValueError('Stored pressure-test result lacks an applicable source clause/page')
