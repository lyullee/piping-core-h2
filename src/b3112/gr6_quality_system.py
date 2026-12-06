"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding
_REQUIREMENTS = _piping_reference('b3112.gr6_quality_system:5:16')
_FUNCTIONS = _piping_reference('b3112.gr6_quality_system:28:13')

def review_quality_system_functions(*, evidence=None, traceability_required=None, responsible_for_operation_and_maintenance=None, equipment_found_out_of_calibration=None, jurisdictional_testing_participation_required=None) -> tuple[Finding, ...]:
    """Review documented functions and event-dependent GR-6.3 requirements."""
    checks = [(field, 'GR-6.3' + suffix, page, True, False) for suffix, page, fields in _FUNCTIONS for field in fields]
    checks.extend((('complete_traceability_maintained_by_control_numbers_or_marks', 'GR-6.3(d)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:21:86'), traceability_required, False), ('applicable_gr5_requirements_included_in_qsp', 'GR-6.3(f)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:22:69'), responsible_for_operation_and_maintenance, False), ('previous_results_validity_assessed_and_documented', 'GR-6.3(g)(3)(-f)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:23:82'), equipment_found_out_of_calibration, False), ('required_jurisdictional_testing_participation_provided', 'GR-6.3(g)(5)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:24:83'), jurisdictional_testing_participation_required, False), ('numbering_includes_controlled_records', 'GR-6.3(h)(1)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:26:66'), True, True)))
    return _review_quality_evidence(checks, evidence)

def review_quality_system_program(*, evidence=None, identifying_change_practical=None) -> tuple[Finding, ...]:
    """Review the GR-6.1 program and GR-6.2 manual for one organization."""
    checks = [(field, clause, _piping_reference_rc3('rc3:b3112.gr6_quality_system:33:30'), True, False) for clause, fields in _REQUIREMENTS for field in fields]
    checks.extend((('project_and_jurisdictional_requirements_included', 'GR-6.1', _piping_reference_rc3('rc3:b3112.gr6_quality_system:35:71'), True, True), ('nature_of_change_identified', 'GR-6.2(c)', _piping_reference_rc3('rc3:b3112.gr6_quality_system:36:53'), identifying_change_practical, False)))
    return _review_quality_evidence(checks, evidence)

def _review_quality_evidence(checks, evidence):
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - {field for field, _, _, _, _ in checks}
    if unknown:
        raise ValueError(f'Unknown quality system evidence: {sorted(unknown)}')
    findings = []
    for field, clause, page, applies, advisory in checks:
        if applies is not None and type(applies) is not bool:
            raise ValueError(f'{field} applicability must be bool or None')
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        if applies is False:
            status = 'not_applicable'
        elif applies is None or value is None:
            status = 'needs_evidence'
        elif value:
            status = 'met'
        else:
            status = 'recommended_action' if advisory else 'not_met'
        findings.append(Finding(field, clause, status, page))
    return tuple(findings)
