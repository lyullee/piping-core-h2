"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from .ip34_design_evidence import Finding
_MEASURES = _piping_reference('b3112.app_iii_safeguarding:5:12')

def review_safeguarding_measures(*, selected=None, implementation_evidence=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    selected = {} if selected is None else selected
    implementation_evidence = {} if implementation_evidence is None else implementation_evidence
    known = {field for field, _, _ in _MEASURES}
    unknown = (selected.keys() | implementation_evidence.keys()) - known
    if unknown:
        raise ValueError(f'Unknown safeguarding measures: {sorted(unknown)}')
    findings = []
    for field, clause, page in _MEASURES:
        selection, verified = (selected.get(field), implementation_evidence.get(field))
        if any((value is not None and type(value) is not bool for value in (selection, verified))):
            raise ValueError(f'{field}: selection and implementation must be bool or None')
        if verified is not None and selection is not True:
            raise ValueError(f'{field}: select the measure before recording implementation evidence')
        if selection is False:
            status = 'not_applicable'
        else:
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[verified]
        findings.append(Finding(field, clause, status, page))
    return tuple(findings)

def review_safeguarding(*, code_requires_safeguarding=None, designer_identifies_safeguarding_need=None, safeguarding_suitable_and_effective=None, engineered_safeguards_needed=None, engineered_safeguards_provided=None, severe_operating_conditions_considered=None, potential_release_quantity_considered=None, environmental_conditions_considered=None, personnel_exposure_and_damage_sources_considered=None, electrostatic_ignition_controls_considered=None, inherent_piping_safety_considered=None) -> tuple[Finding, ...]:
    """Review documented applicability, adequacy, and the six design considerations."""
    triggers = (code_requires_safeguarding, designer_identifies_safeguarding_need)
    if any((value is not None and type(value) is not bool for value in triggers)):
        raise ValueError('Safeguarding triggers must be bool or None')
    required = True if True in triggers else None if None in triggers else False
    checks = (('safeguarding_suitable_and_effective', 'III-1', required, safeguarding_suitable_and_effective), ('engineered_safeguards_provided', 'III-1', engineered_safeguards_needed, engineered_safeguards_provided), ('severe_operating_conditions_considered', 'III-2(a)', True, severe_operating_conditions_considered), ('potential_release_quantity_considered', 'III-2(b)', True, potential_release_quantity_considered), ('environmental_conditions_considered', 'III-2(c)', True, environmental_conditions_considered), ('personnel_exposure_and_damage_sources_considered', 'III-2(d)', True, personnel_exposure_and_damage_sources_considered), ('electrostatic_ignition_controls_considered', 'III-2(e)', True, electrostatic_ignition_controls_considered), ('inherent_piping_safety_considered', 'III-2(f)', True, inherent_piping_safety_considered))
    findings = []
    for field, clause, applies, value in checks:
        if any((item is not None and type(item) is not bool for item in (applies, value))):
            raise ValueError(f'{field} evidence and applicability must be bool or None')
        if applies is False:
            status = 'not_applicable'
        elif applies is None or value is None:
            status = 'needs_evidence'
        elif value:
            status = 'met'
        else:
            status = 'recommended_action' if clause.startswith('III-2') else 'not_met'
        findings.append(Finding(field, clause, status, 179))
    return tuple(findings)
