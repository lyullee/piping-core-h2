"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip34_design_evidence import Finding
LISTED_VALVE_STANDARDS = frozenset({'ASME B16.34', 'ASME B16.38', 'API 6D', 'API 609', 'API 600', 'API 602'})
VALVE_THREAD_STANDARDS = frozenset({'ASME B1.20.1', 'API 5B'})

class ValveTestProcedure(str, Enum):
    API_6D_C4 = _piping_reference_rc3('rc3:b3112.pl22_valves:19:16')
    API_598 = 'API 598'

@owned_record
@dataclass(frozen=True)
class ValveEvidence:
    manufacturing_standard: str | None = None
    conforms_to_manufacturing_standard: bool | None = None
    other_standard_authorized_by_code: bool | None = None
    within_manufacturer_service_recommendations: bool | None = None
    cast_or_ductile_iron_in_shell: bool | None = None
    purchased_to_api_6d: bool | None = None
    demonstrated_test_procedure: ValveTestProcedure | None = None
    demonstrated_with_helium: bool | None = None
    capable_of_passing_pressure_tests: bool | None = None
    threaded: bool | None = None
    thread_standard: str | None = None
    complies_with_thread_standard: bool | None = None

@owned_record
@dataclass(frozen=True)
class ValveReview:
    required_pressure_test: ValveTestProcedure | None
    findings: tuple[Finding, ...]

def _finding(field: str, paragraph: str, value: bool | None) -> Finding:
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, f'PL-2.2.2{paragraph}', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 138)

def _conformance(authorized: bool | None, complies: bool | None) -> bool | None:
    if authorized is False or complies is False:
        return False
    if authorized is None or complies is None:
        return None
    return True

def review_valve(evidence: ValveEvidence) -> ValveReview:
    """See the public API and extraction documentation."""
    for name in _piping_reference('b3112.pl22_valves:67:16'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    for name in ('manufacturing_standard', 'thread_standard'):
        value = getattr(evidence, name)
        if value is not None and (type(value) is not str or not value.strip()):
            raise ValueError(f'{name} must be a nonempty designation')
    procedure = evidence.demonstrated_test_procedure
    if procedure is not None and (not isinstance(procedure, ValveTestProcedure)):
        raise ValueError('demonstrated_test_procedure must be a ValveTestProcedure')
    standard = evidence.manufacturing_standard
    authorized = None
    if standard is not None:
        authorized = True if standard in LISTED_VALVE_STANDARDS else evidence.other_standard_authorized_by_code
    required = None
    if evidence.purchased_to_api_6d is not None:
        required = ValveTestProcedure.API_6D_C4 if evidence.purchased_to_api_6d else ValveTestProcedure.API_598
    shell = evidence.cast_or_ductile_iron_in_shell
    findings = [_finding('manufacturing_standard_conformance', '(a)(1)', _conformance(authorized, evidence.conforms_to_manufacturing_standard)), _finding('within_manufacturer_service_recommendations', '(a)', evidence.within_manufacturer_service_recommendations), _finding('shell_free_of_cast_or_ductile_iron', '(a)(2)', None if shell is None else not shell), _finding('required_pressure_test_procedure', '(a)(3)', None if required is None or procedure is None else procedure is required), _finding('demonstrated_with_helium', '(a)(3)', evidence.demonstrated_with_helium), _finding('capable_of_passing_pressure_tests', '(a)(3)', evidence.capable_of_passing_pressure_tests)]
    if evidence.threaded is True:
        thread = evidence.thread_standard
        allowed = None if thread is None else thread in VALVE_THREAD_STANDARDS
        findings.append(_finding('thread_standard_conformance', '(b)', _conformance(allowed, evidence.complies_with_thread_standard)))
    elif evidence.threaded is None:
        findings.append(_finding('thread_applicability_established', '(b)', None))
        findings.append(_finding('thread_standard_conformance', '(b)', None))
    else:
        findings.append(Finding('thread_standard_conformance', 'PL-2.2.2(b)', 'not_applicable', 138))
    return ValveReview(required, tuple(findings))

def review_pressure_reducing_device(*, valve_requirements_met_in_comparable_service: bool | None=None) -> Finding:
    """See the public API and extraction documentation."""
    return _finding('valve_requirements_met_in_comparable_service', '(c)', valve_requirements_met_in_comparable_service)
