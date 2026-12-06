"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class PressureBasis:
    """See the public API and extraction documentation."""
    id: str
    design_gage_pressure: Fraction
    design_temperature: Fraction
    test_temperature: Fraction
    value_at_design_temperature: Fraction | None = None
    value_at_test_temperature: Fraction | None = None

@owned_record
@dataclass(frozen=True)
class HydrostaticPressure:
    nominal_minimum: Fraction
    required_minimum: Fraction
    governing_basis_ids: tuple[str, ...]
    yield_reduction_applied: bool
    clause: str = 'IP-10.6.2'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip106_hydrostatic:37:33')

def _number(value, field, *, positive=False):
    if isinstance(value, (bool, str, float)):
        raise ValueError(f'{field} requires an exact numeric value')
    try:
        result = Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f'{field} requires a finite numeric value') from error
    if positive and result <= 0:
        raise ValueError(f'{field} must be positive')
    return result

@owned_record
@dataclass(frozen=True)
class YieldLimitedPressure:
    nominal_minimum: Fraction
    required_minimum: Fraction
    yield_reduction_applied: bool

def calculate_yield_limited_test_pressure(*, nominal_minimum, yield_limited_gage_pressure) -> YieldLimitedPressure:
    """See the public API and extraction documentation."""
    nominal = _hydro_number(nominal_minimum, 'nominal test pressure', positive=True)
    limit = _hydro_number(yield_limited_gage_pressure, 'yield-limited pressure', positive=True)
    required = min(nominal, limit)
    return YieldLimitedPressure(nominal, required, required < nominal)

def calculate_hydrostatic_pressure(bases: tuple[PressureBasis, ...], *, yield_limited_gage_pressure: Fraction | None=None, low_smys_carbon_steel_assembly_basis_id: str | None=None) -> HydrostaticPressure:
    """See the public API and extraction documentation."""
    bases = _validated_pressure_bases(bases, yield_limited_gage_pressure, low_smys_carbon_steel_assembly_basis_id)
    if not bases or any((not basis.id for basis in bases)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:85:25'))
    if len({basis.id for basis in bases}) != len(bases):
        raise ValueError('Pressure basis IDs must be unique')
    design_pressures = {}
    ratios = {}
    for basis in bases:
        design_pressures[basis.id] = _number(basis.design_gage_pressure, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:91:73'), positive=True)
        hot_design = _number(basis.design_temperature, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:92:55')) > _number(basis.test_temperature, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:93:36'))
        if hot_design:
            design_value = _number(basis.value_at_design_temperature, 'design-temperature value', positive=True)
            test_value = _number(basis.value_at_test_temperature, 'test-temperature value', positive=True)
            ratios[basis.id] = min(test_value / design_value, Fraction(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:97:71'), _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:97:75')))
    if low_smys_carbon_steel_assembly_basis_id is not None and low_smys_carbon_steel_assembly_basis_id not in ratios:
        raise ValueError('The selected assembly component must have an applicable temperature ratio')
    requirements = {}
    for basis_id, pressure in design_pressures.items():
        ratio = ratios.get(basis_id, 1)
        if basis_id in ratios and low_smys_carbon_steel_assembly_basis_id is not None:
            ratio = ratios[low_smys_carbon_steel_assembly_basis_id]
        requirements[basis_id] = Fraction(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:105:42'), _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:105:45')) * pressure * max(1, ratio)
    nominal = max(requirements.values())
    required = nominal
    if yield_limited_gage_pressure is not None:
        required = calculate_yield_limited_test_pressure(nominal_minimum=nominal, yield_limited_gage_pressure=yield_limited_gage_pressure).required_minimum
    return HydrostaticPressure(nominal, required, tuple((key for key, value in requirements.items() if value == nominal)), required < nominal)

def review_joint_vessel_test(*, piping_test_pressure: Fraction, vessel_test_pressure: Fraction, piping_pressure_per_ip1062b: Fraction | None=None, separation_impracticable: bool | None=None, owner_approval: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    piping = _number(piping_test_pressure, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:124:43'), positive=True)
    vessel = _number(vessel_test_pressure, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:125:43'), positive=True)
    if piping <= vessel:
        return (Finding('joint_test_at_piping_test_pressure', 'IP-10.6.3(a)', 'met', _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:127:85')),)
    findings = []
    threshold_met = None
    if piping_pressure_per_ip1062b is not None:
        reference = _number(piping_pressure_per_ip1062b, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:131:57'), positive=True)
        threshold_met = vessel >= Fraction(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:132:43'), _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:132:47')) * reference
    for name, value in (('separation_impracticable', separation_impracticable), ('owner_approval', owner_approval), ('vessel_pressure_at_least_77_percent_of_ip1062b', threshold_met)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        findings.append(Finding(name, 'IP-10.6.3(b)', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 135))
    return tuple(findings)

def review_test_fluid(*, water: bool, water_damage_or_adverse_effect_possible: bool | None=None, suitable_and_nontoxic: bool | None=None, flammable: bool | None=None, flash_point: Fraction | None=None, temperature_unit: str='C', environment_considered: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(water) is not bool:
        raise ValueError('water must be bool')
    if temperature_unit not in ('C', 'F'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:155:25'))
    checks = {'water_damage_or_adverse_effect_possible': water_damage_or_adverse_effect_possible, 'suitable_and_nontoxic': suitable_and_nontoxic, 'flammable': flammable, 'environment_considered': environment_considered}
    for name, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    if water:
        water_allowed = None if water_damage_or_adverse_effect_possible is None else not water_damage_or_adverse_effect_possible
        checks = {'water_allowed': water_allowed}
    else:
        del checks['environment_considered']
        del checks['flammable']
        if flammable is None:
            checks['flammability_classified'] = None
        elif flammable:
            minimum = 49 if temperature_unit == 'C' else 120
            checks['minimum_flash_point'] = None if flash_point is None else _number(flash_point, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:176:70')) >= minimum
            checks['environment_considered'] = environment_considered
    return tuple((Finding(name, 'IP-10.6.1', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 134) for name, value in checks.items()))

def _hydro_number(value, name, *, positive=False):
    if isinstance(value, Enum):
        raise ValueError(f'{name} cannot be an Enum domain')
    return _number(value, name, positive=positive)

def _basis_id(value):
    return isinstance(value, str) and (not isinstance(value, Enum)) and bool(value.strip())

def _validated_pressure_bases(bases, yield_limit, assembly_id):
    if not isinstance(bases, (tuple, list)):
        raise ValueError('Pressure bases require an ordered sequence of native PressureBasis records')
    bases = tuple(bases)
    if not bases:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:200:25'))
    for basis in bases:
        if type(basis) is not PressureBasis or not _basis_id(basis.id):
            raise ValueError('Provide native PressureBasis records with nonempty string IDs')
        _hydro_number(basis.design_gage_pressure, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:204:50'), positive=True)
        _hydro_number(basis.design_temperature, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:205:48'))
        _hydro_number(basis.test_temperature, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:206:46'))
        for name in ('value_at_design_temperature', 'value_at_test_temperature'):
            value = getattr(basis, name)
            if value is not None:
                _hydro_number(value, name, positive=True)
    if yield_limit is not None:
        _hydro_number(yield_limit, 'yield-limited pressure', positive=True)
    if assembly_id is not None and (not _basis_id(assembly_id)):
        raise ValueError('Assembly basis selection requires a nonempty string ID')
    return bases

def validate_hydrostatic_result(result):
    """Check result roles and invariants without asserting origin or qualification."""
    if type(result) is not HydrostaticPressure:
        raise ValueError('Provide a native IP-10.6.2 HydrostaticPressure result')
    nominal = _hydro_number(result.nominal_minimum, 'nominal minimum', positive=True)
    required = _hydro_number(result.required_minimum, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:223:54'), positive=True)
    if required > nominal or type(result.yield_reduction_applied) is not bool or result.yield_reduction_applied != (required < nominal):
        raise ValueError('Hydrostatic result pressures and reduction flag contradict each other')
    ids = result.governing_basis_ids
    if not isinstance(ids, (tuple, list)) or not ids or any((not _basis_id(value) for value in ids)) or (len(set(ids)) != len(ids)):
        raise ValueError('Hydrostatic result requires unique identified governing bases')
    if not _basis_id(result.clause) or result.clause != 'IP-10.6.2' or (not isinstance(result.pdf_pages, (tuple, list))) or (len(result.pdf_pages) != 2) or any((type(page) is not int for page in result.pdf_pages)) or (tuple(result.pdf_pages) != _piping_reference('b3112.ip106_hydrostatic:239:42')):
        raise ValueError('Hydrostatic result has the wrong clause or page roles')
    return result

def _hydrostatic_call(wrapper, inputs, args):
    from collections.abc import Mapping
    if wrapper == 'review_ip_positioned_hydrostatic_test':
        if not isinstance(args, (tuple, list)) or not args or args[0] != 'calculate_hydrostatic_pressure':
            return None
        if tuple(args) != ('calculate_hydrostatic_pressure',) or not isinstance(inputs, Mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:245:29'))
        return ((), dict(inputs))
    if wrapper == 'evaluate_registered_function' and isinstance(inputs, Mapping):
        if inputs.get('python_module') != __name__ or inputs.get('entry_point') != 'calculate_hydrostatic_pressure':
            return None
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if not isinstance(args, (tuple, list)) or args or type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Hydrostatic calculation requires tuple arguments and mapping inputs')
        return (call_args, {} if values is None else dict(values))
    return None

def validate_context(wrapper, inputs, args, unit_basis):
    if _yield_limited_call(wrapper, inputs, args) is not None and unit_basis.get('pressure_basis') not in (None, 'gauge'):
        raise ValueError('Yield-limited gauge pressure conflicts with the evaluation pressure basis')
    if _hydrostatic_call(wrapper, inputs, args) is not None and unit_basis.get('pressure_basis') not in (None, 'gauge'):
        raise ValueError('Hydrostatic gauge pressure conflicts with the evaluation pressure basis')

def validate_stored_case(case):
    """Recompute all six result fields and preserve owned-call/source roles."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args, payload = (case.get('wrapper'), case.get('inputs'), case.get('args', ()), case.get('result'))
    resolved = _hydrostatic_call(wrapper, inputs, args)
    if resolved is None:
        if isinstance(payload, Mapping) and type(payload.get('review')) is HydrostaticPressure:
            raise ValueError('Hydrostatic result is paired with the wrong stored operation')
        return
    if case.get('clause_id') != 'IP-10.6.2' or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored hydrostatic calculation requires its native clause/result envelope')
    call_args, values = resolved
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != 'IP-10.6.2' or payload.get('requested_clause_id') != 'IP-10.6.2' or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'calculate_hydrostatic_pressure') or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored hydrostatic calculation contradicts its owned call identity or inputs')
    try:
        signature(calculate_hydrostatic_pressure).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored hydrostatic inputs do not match the callable') from exc
    actual = validate_hydrostatic_result(payload.get('review'))
    expected = calculate_hydrostatic_pressure(*call_args, **values)
    if codec.dumps(actual) != codec.dumps(expected):
        raise ValueError('Stored hydrostatic result fields contradict declared inputs')
    sources = payload.get('source_lines')
    lines = sources.get('IP-10.6.2') if isinstance(sources, Mapping) else None
    if not isinstance(lines, (tuple, list)) or any((not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines)) for page in _piping_reference('b3112.ip106_hydrostatic:308:20'))):
        raise ValueError('Stored hydrostatic calculation lacks an applicable source page')
    equations = payload.get('source_equation_candidates')
    if not isinstance(equations, (tuple, list)) or not any((isinstance(row, Mapping) and row.get('equation_label') == '24' and (row.get('clause_id') == 'IP-10.6.2') and (type(row.get('pdf_page')) is int) and (row['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:310:31')) for row in equations)):
        raise ValueError('Stored hydrostatic calculation lacks its equation24 source role')

def _yield_limited_call(wrapper, inputs, args):
    from collections.abc import Mapping
    entry = 'calculate_yield_limited_test_pressure'
    if wrapper == 'review_ip_positioned_leak_test_preparation':
        if not isinstance(args, (tuple, list)) or not args or args[0] != entry:
            return None
        if tuple(args) != (entry,) or not isinstance(inputs, Mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip106_hydrostatic:322:29'))
        return ((), dict(inputs))
    if wrapper == 'evaluate_registered_function' and isinstance(inputs, Mapping):
        if inputs.get('python_module') != __name__ or inputs.get('entry_point') != entry:
            return None
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if not isinstance(args, (tuple, list)) or args or type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Yield-limited calculation requires tuple arguments and mapping inputs')
        return (call_args, {} if values is None else dict(values))
    return None

def validate_yield_limited_result(result):
    """Check native result invariants without asserting actual yield eligibility."""
    if type(result) is not YieldLimitedPressure:
        raise ValueError('Provide a native YieldLimitedPressure result')
    nominal = _hydro_number(result.nominal_minimum, 'nominal minimum', positive=True)
    required = _hydro_number(result.required_minimum, _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:340:54'), positive=True)
    if required > nominal or type(result.yield_reduction_applied) is not bool or result.yield_reduction_applied != (required < nominal):
        raise ValueError('Yield-limited result pressures and reduction flag contradict each other')
    return result

def validate_stored_yield_case(case):
    """Recompute the three standalone reduction fields from the owned inputs."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, inputs, args, payload = (case.get('wrapper'), case.get('inputs'), case.get('args', ()), case.get('result'))
    resolved = _yield_limited_call(wrapper, inputs, args)
    if resolved is None:
        if isinstance(payload, Mapping) and type(payload.get('review')) is YieldLimitedPressure:
            raise ValueError('Yield-limited result is paired with the wrong stored operation')
        return
    if case.get('clause_id') != 'IP-10.5.2' or case.get('provider_bindings') or (not isinstance(payload, Mapping)):
        raise ValueError('Stored yield-limited calculation requires its native clause/result envelope')
    call_args, values = resolved
    codec = native_codec()
    if wrapper == 'evaluate_registered_function':
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        owned = payload.get('call_inputs')
        if set(inputs) - allowed or inputs.get('clause_id') != 'IP-10.5.2' or payload.get('requested_clause_id') != 'IP-10.5.2' or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'calculate_yield_limited_test_pressure') or (payload.get('engineering_qualification') != 'not_evaluated') or (not isinstance(owned, Mapping)) or (set(owned) != set(values)) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)):
            raise ValueError('Stored yield-limited calculation contradicts its owned call identity or inputs')
    try:
        signature(calculate_yield_limited_test_pressure).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored yield-limited inputs do not match the callable') from exc
    actual = validate_yield_limited_result(payload.get('review'))
    expected = calculate_yield_limited_test_pressure(*call_args, **values)
    if codec.dumps(actual) != codec.dumps(expected):
        raise ValueError('Stored yield-limited result contradicts declared inputs')
    sources = payload.get('source_lines')
    lines = sources.get('IP-10.5.2') if isinstance(sources, Mapping) else None
    if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip106_hydrostatic:384:96')) for line in lines)):
        raise ValueError('Stored yield-limited calculation lacks its applicable source page')
