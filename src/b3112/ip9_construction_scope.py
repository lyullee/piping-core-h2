"""Scope and inherited construction requirements for Part IP, Chapter IP-9."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .ip34_design_evidence import Finding
from .app_a_design_guidance import review_cleaning_guidance
_REFERENCES = {'IP-9.2': ('GR-1.2',), 'IP-9.4': ('GR-1.4',), 'IP-9.5': ('GR-1.4(a)',), 'IP-9.6.1': ('GR-3.2',), 'IP-9.6.2': ('GR-3.3',), 'IP-9.7': ('GR-3.4',), **{f'IP-9.7.{n}': (f'GR-3.4.{n}',) for n in range(_piping_reference_rc3('rc3:b3112.ip9_construction_scope:13:54'), _piping_reference_rc3('rc3:b3112.ip9_construction_scope:13:57'))}, 'IP-9.7.7': ('GR-3.4.7', 'IP-5.2.2(b)', 'IP-5.2.2(c)'), 'IP-9.7.8': ('GR-3.4.8', 'IP-5.2.2(d)'), 'IP-9.8': ('GR-3.5',), 'IP-9.9': ('GR-3.6',), **{f'IP-9.9.{n}': (f'GR-3.6.{n}',) for n in range(_piping_reference_rc3('rc3:b3112.ip9_construction_scope:18:54'), _piping_reference_rc3('rc3:b3112.ip9_construction_scope:18:57'))}, 'IP-9.10': ('GR-3.7',), 'IP-9.11': ('GR-3.8',), 'IP-9.17': ('GR-3.4.12', 'GR-3.4.13', 'IP-6'), 'IP-9.18': (_piping_reference_rc3('rc3:b3112.ip9_construction_scope:22:16'),)}

def construction_references(clause: str) -> tuple[str, ...]:
    """Resolve the provisions inherited by a referral clause."""
    return _REFERENCES[clause]

def construction_referrals():
    """Return all reviewed IP-9 source clauses and their printed references."""
    return tuple(_REFERENCES.items())

def review_packaged_equipment_exclusion(*, excluded_by_part_ip_or_pl=None):
    """Review the GR-1.4(a) exclusion referred to by IP-9.5."""
    if excluded_by_part_ip_or_pl is not None and type(excluded_by_part_ip_or_pl) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip9_construction_scope:39:25'))
    return excluded_by_part_ip_or_pl

def review_piping_cleaning(*, design_requires_appendix_a_cleaning=None, adopted_cleaning_requirements_met=None, **guidance_evidence):
    """Track the design's adopted cleaning requirements alongside A-9.4 guidance."""
    for field, value in (('design_requires_appendix_a_cleaning', design_requires_appendix_a_cleaning), ('adopted_cleaning_requirements_met', adopted_cleaning_requirements_met)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    status = 'needs_evidence'
    if design_requires_appendix_a_cleaning is False:
        status = 'not_applicable'
    elif design_requires_appendix_a_cleaning is True and adopted_cleaning_requirements_met is not None:
        status = 'met' if adopted_cleaning_requirements_met else 'not_met'
    return (Finding('adopted_cleaning_requirements_met', 'IP-9.6', status, _piping_reference_rc3('rc3:b3112.ip9_construction_scope:57:75')), *review_cleaning_guidance(**guidance_evidence))

def review_construction_scope(*, ip9_requirements_met=None, applicable_gr1_requirements_met=None, applicable_ip2_requirements_met=None, applicable_part_ip_and_gr_requirements_met=None, applicable_mandatory_appendices_met=None, design_adopts_nonmandatory_appendices=None, adopted_appendices_met=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if design_adopts_nonmandatory_appendices is not None and type(design_adopts_nonmandatory_appendices) is not bool:
        raise ValueError('design_adopts_nonmandatory_appendices must be bool or None')
    checks = (('ip9_requirements_met', 'IP-9.1', ip9_requirements_met), ('applicable_gr1_requirements_met', 'IP-9.3', applicable_gr1_requirements_met), ('applicable_ip2_requirements_met', 'IP-9.3', applicable_ip2_requirements_met), ('applicable_part_ip_and_gr_requirements_met', 'IP-9.6', applicable_part_ip_and_gr_requirements_met), ('applicable_mandatory_appendices_met', 'IP-9.6', applicable_mandatory_appendices_met), ('adopted_appendices_met', 'IP-9.6', adopted_appendices_met))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, clause, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        status = statuses[value]
        if field == 'adopted_appendices_met' and design_adopts_nonmandatory_appendices is not True:
            status = 'not_applicable' if design_adopts_nonmandatory_appendices is False else 'needs_evidence'
        findings.append(Finding(field, clause, status, 124))
    return tuple(findings)

def review_construction_appendix(*, section, mandatory, applies, requirements_met=None):
    """Review one mandatory or design-adopted appendix under IP-9.6."""
    if type(mandatory) is not bool or any((value is not None and type(value) is not bool for value in (applies, requirements_met))):
        raise ValueError('Appendix applicability and compliance evidence must be bool or None')
    status = 'needs_evidence'
    if applies is False:
        status = 'not_applicable'
    elif applies is True and requirements_met is not None:
        status = 'met' if requirements_met else 'not_met'
    field = 'mandatory_appendix' if mandatory else 'design_adopted_appendix'
    return Finding(f'{field}_{section}', 'IP-9.6', status, 124)
