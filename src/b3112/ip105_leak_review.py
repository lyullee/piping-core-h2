"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip34_design_evidence import Finding

class LeakTestMethod(str, Enum):
    HYDROSTATIC = 'hydrostatic'
    PNEUMATIC = 'pneumatic'
    COMBINED = 'hydrostatic_pneumatic'
    ALTERNATIVE = 'alternative'

@owned_record
@dataclass(frozen=True)
class LeakTestRoute:
    method: LeakTestMethod
    procedure_clause: str
    supplemental_clause: str | None
    findings: tuple[Finding, ...]

def _finding(field, clause, value, page=133):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_route(method: LeakTestMethod, *, ip104_examinations_and_repairs_complete: bool | None=None, before_initial_operation: bool | None=None, hydrostatic_impracticable: bool | None=None, pneumatic_impracticable: bool | None=None, sensitive_leak_test_complete: bool | None=None, hydrostatic_visually_observed_per_bpvc_v_article_10: bool | None=None) -> LeakTestRoute:
    """See the public API and extraction documentation."""
    if not isinstance(method, LeakTestMethod):
        raise ValueError('method must be LeakTestMethod')
    for name, value in (('ip104_examinations_and_repairs_complete', ip104_examinations_and_repairs_complete), ('before_initial_operation', before_initial_operation), ('hydrostatic_impracticable', hydrostatic_impracticable), ('pneumatic_impracticable', pneumatic_impracticable), ('sensitive_leak_test_complete', sensitive_leak_test_complete), ('hydrostatic_visually_observed_per_bpvc_v_article_10', hydrostatic_visually_observed_per_bpvc_v_article_10)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    findings = [_finding('ip104_examinations_and_repairs_complete', 'IP-10.5.1', ip104_examinations_and_repairs_complete), _finding('before_initial_operation', 'IP-10.5.1', before_initial_operation)]
    procedure = {LeakTestMethod.HYDROSTATIC: 'IP-10.6', LeakTestMethod.PNEUMATIC: 'IP-10.7', LeakTestMethod.COMBINED: 'IP-10.8', LeakTestMethod.ALTERNATIVE: 'IP-10.10'}[method]
    supplemental = None
    if method is LeakTestMethod.HYDROSTATIC:
        findings.append(_finding('hydrostatic_visually_observed_per_bpvc_v_article_10', 'IP-10.5.1', hydrostatic_visually_observed_per_bpvc_v_article_10))
    else:
        clause = 'IP-10.5.1(b)' if method is LeakTestMethod.ALTERNATIVE else 'IP-10.5.1(a)'
        findings.append(_finding('hydrostatic_impracticable', clause, hydrostatic_impracticable))
        if method is LeakTestMethod.ALTERNATIVE:
            supplemental = 'IP-10.9'
            findings.extend((_finding('pneumatic_impracticable', clause, pneumatic_impracticable), _finding('sensitive_leak_test_complete', clause, sensitive_leak_test_complete)))
    return LeakTestRoute(method, procedure, supplemental, tuple(findings))

def _either(first, second):
    if first is True or second is True:
        return True
    if first is None or second is None:
        return None
    return False

def review_closure_weld_exemption(*, joined_systems_or_components_successfully_tested: bool | None=None, in_process_examination_per_ip10452f: bool | None=None, passed_full_radiography_per_ip10453: bool | None=None, passed_full_ultrasonic_per_ip10456: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    clause = 'IP-10.5.2(c)(3)'
    for name, value in (('passed_full_radiography_per_ip10453', passed_full_radiography_per_ip10453), ('passed_full_ultrasonic_per_ip10456', passed_full_ultrasonic_per_ip10456)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    return (_finding('joined_systems_or_components_successfully_tested', clause, joined_systems_or_components_successfully_tested), _finding('in_process_examination_per_ip10452f', clause, in_process_examination_per_ip10452f), _finding('passed_full_radiography_or_ultrasonic', clause, _either(passed_full_radiography_per_ip10453, passed_full_ultrasonic_per_ip10456), _piping_reference_rc3('rc3:b3112.ip105_leak_review:107:99')))

def review_post_test_change(*, affected_piping_retested: bool | None=None, minor_repair_or_addition: bool | None=None, owner_waived_retest: bool | None=None, precautions_for_sound_construction_taken: bool | None=None) -> Finding:
    """See the public API and extraction documentation."""
    evidence = {'affected_piping_retested': affected_piping_retested, 'minor_repair_or_addition': minor_repair_or_addition, 'owner_waived_retest': owner_waived_retest, 'precautions_for_sound_construction_taken': precautions_for_sound_construction_taken}
    for name, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    waiver_conditions = (minor_repair_or_addition, owner_waived_retest, precautions_for_sound_construction_taken)
    waiver = False if False in waiver_conditions else None if None in waiver_conditions else True
    return _finding('retested_or_valid_waiver', 'IP-10.5.2(f)', _either(affected_piping_retested, waiver), 134)

def validate_stored_case(case):
    """Recompute all route fields through either registered execution wrapper."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper = case.get('wrapper')
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    positioned = wrapper == 'review_ip_positioned_leak_test_preparation'
    registered = wrapper == 'evaluate_registered_function'
    selected = positioned and isinstance(args, (tuple, list)) and bool(args) and (args[0] == 'review_route') or (registered and isinstance(inputs, Mapping) and (inputs.get('python_module') == __name__) and (inputs.get('entry_point') == 'review_route'))
    typed_result = isinstance(payload, Mapping) and type(payload.get('review')) is LeakTestRoute
    if not selected and (not typed_result):
        return
    if not (positioned or registered) or not isinstance(inputs, Mapping) or (not isinstance(args, (tuple, list))) or (not isinstance(payload, Mapping)) or (type(payload.get('review')) is not LeakTestRoute) or (case.get('clause_id') != 'IP-10.5.1') or case.get('provider_bindings'):
        raise ValueError('Stored leak-test route requires native input, result and clause roles')
    codec = native_codec()
    if positioned:
        if tuple(args) != ('review_route',):
            raise ValueError('Stored positioned leak-test route has the wrong operation')
        call_args, values = ((), dict(inputs))
    else:
        allowed = {'clause_id', 'python_module', 'entry_point', 'call_args', 'call_inputs'}
        if args or set(inputs) - allowed or inputs.get('clause_id') != 'IP-10.5.1' or (inputs.get('python_module') != __name__) or (inputs.get('entry_point') != 'review_route'):
            raise ValueError('Stored registered leak-test route has the wrong function identity')
        call_args, values = (inputs.get('call_args', ()), inputs.get('call_inputs'))
        if type(call_args) is not tuple or (values is not None and (not isinstance(values, Mapping))):
            raise ValueError('Stored registered route requires tuple arguments and mapping inputs')
        values = {} if values is None else dict(values)
        owned = payload.get('call_inputs')
        if not isinstance(owned, Mapping) or set(owned) != set(values) or any((codec.dumps(owned[k]) != codec.dumps(v) for k, v in values.items())) or (codec.dumps(payload.get('call_args')) != codec.dumps(call_args)) or (payload.get('requested_clause_id') != 'IP-10.5.1') or (payload.get('python_module') != __name__) or (payload.get('entry_point') != 'review_route') or (payload.get('engineering_qualification') != 'not_evaluated'):
            raise ValueError('Stored registered route contradicts its owned call identity or inputs')
    try:
        signature(review_route).bind(*call_args, **values)
    except TypeError as exc:
        raise ValueError('Stored leak-test route inputs do not match the callable') from exc
    expected = review_route(*call_args, **values)
    if codec.dumps(payload['review']) != codec.dumps(expected):
        raise ValueError('Stored leak-test route fields contradict declared inputs')
    if positioned or 'findings' in payload:
        if codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
            raise ValueError('Stored leak-test route findings contradict the review')
    sources = payload.get('source_lines')
    lines = sources.get('IP-10.5.1') if isinstance(sources, Mapping) else None
    if not isinstance(lines, (tuple, list)) or not any((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip105_leak_review:190:96')) for line in lines)):
        raise ValueError('Stored leak-test route lacks its applicable source page')
