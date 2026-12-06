"""See the public API and extraction documentation."""
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def review_owner_inspection(*, required_examinations_verified_complete=None, required_testing_verified_complete=None, inspection_extent_sufficient=None, applicable_code_examination_requirements_met=None, applicable_design_examination_requirements_met=None, access_to_work_locations=None, right_to_audit_examinations=None, right_to_use_design_specified_examination_methods=None, right_to_review_required_certifications_and_records=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    responsibility = {'required_examinations_verified_complete': required_examinations_verified_complete, 'required_testing_verified_complete': required_testing_verified_complete, 'inspection_extent_sufficient': inspection_extent_sufficient, 'applicable_code_examination_requirements_met': applicable_code_examination_requirements_met, 'applicable_design_examination_requirements_met': applicable_design_examination_requirements_met}
    rights = {'access_to_work_locations': access_to_work_locations, 'right_to_audit_examinations': right_to_audit_examinations, 'right_to_use_design_specified_examination_methods': right_to_use_design_specified_examination_methods, 'right_to_review_required_certifications_and_records': right_to_review_required_certifications_and_records}
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for clause, checks in (('GR-4.2.1', responsibility), ('GR-4.2.2', rights)):
        for name, value in checks.items():
            if value is not None and type(value) is not bool:
                raise ValueError(f'{name} must be bool or None')
            findings.append(Finding(name, clause, statuses[value], 67))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class InspectorQualification:
    credited_education_years: int | None
    equivalent_experience_years: Fraction | None
    findings: tuple[Finding, ...]

def review_inspector_qualification(*, designated_by_owner=None, qualifying_role_confirmed=None, independence_requirement_met=None, qualifying_experience_years=None, abet_degree_work_completed_percent=None, inspection_delegated=None, delegates_qualified=None, inspector_role=None, represents_or_employed_by_contractor=None, owner_is_that_contractor=None) -> InspectorQualification:
    """Use qualifying work experience and completed ABET degree work."""
    roles = ('owner', 'owner_employee', 'engineering_or_scientific_organization_employee', 'recognized_insurance_or_inspection_company_agent_employee')
    flags = {'qualifying_role_confirmed': qualifying_role_confirmed, 'independence_requirement_met': independence_requirement_met, 'represents_or_employed_by_contractor': represents_or_employed_by_contractor, 'owner_is_that_contractor': owner_is_that_contractor}
    for name, value in flags.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    if inspector_role is not None:
        if type(inspector_role) is not str or not inspector_role.strip():
            raise ValueError('inspector_role must be a nonempty string or None')
        eligible = inspector_role in roles
        if qualifying_role_confirmed is not None and qualifying_role_confirmed != eligible:
            raise ValueError('Reported role qualification conflicts with inspector_role')
        qualifying_role_confirmed = eligible
    independent = None
    if represents_or_employed_by_contractor is False:
        independent = True
    elif represents_or_employed_by_contractor is True:
        independent = owner_is_that_contractor
    if independent is not None:
        if independence_requirement_met is not None and independence_requirement_met != independent:
            raise ValueError('Reported independence conflicts with the supplied relationships')
        independence_requirement_met = independent
    if any((isinstance(value, Enum) for value in (qualifying_experience_years, abet_degree_work_completed_percent))):
        raise ValueError('Inspector experience and education require native exact numbers')
    experience = None if qualifying_experience_years is None else _dimension(qualifying_experience_years, 'qualifying experience years', allow_zero=True)
    credit = None
    if abet_degree_work_completed_percent is not None:
        completed = _dimension(abet_degree_work_completed_percent, 'completed ABET degree work percent', allow_zero=True)
        if completed > 100:
            raise ValueError('Completed degree work must not exceed 100 percent')
        credit = completed // 20
    equivalent = None if experience is None or credit is None else experience + credit
    if experience is not None and experience >= 10:
        experience_ok = True
    elif equivalent is not None:
        experience_ok = equivalent >= 10
    elif experience is not None and experience + 5 < 10:
        experience_ok = False
    else:
        experience_ok = None
    checks = (('designated_by_owner', '(a)', designated_by_owner), ('qualifying_role_confirmed', '(a)', qualifying_role_confirmed), ('independence_requirement_met', '(a)', independence_requirement_met), ('minimum_equivalent_experience', '(b)', experience_ok), ('delegates_qualified', '(c)', delegates_qualified))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    if inspection_delegated is not None and type(inspection_delegated) is not bool:
        raise ValueError('inspection_delegated must be bool or None')
    findings = []
    for name, suffix, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
        outcome = statuses[value]
        if suffix == '(c)' and inspection_delegated is not True:
            outcome = 'not_applicable' if inspection_delegated is False else 'needs_evidence'
        findings.append(Finding(name, 'GR-4.2.3' + suffix, outcome, 67))
    return InspectorQualification(credit, equivalent, tuple(findings))
