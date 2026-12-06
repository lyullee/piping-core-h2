"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl25_thermal import SteelProperty, SteelPropertySource, _exact, _temperature_f, elastic_modulus

@owned_record
@dataclass(frozen=True)
class FlexibilityEvidence:
    unrestrained: bool | None = None
    flexibility_adequate: bool | None = None
    reasonable_doubt_about_flexibility: bool | None = None
    formal_calculation_performed: bool | None = None
    flexibility_provision_adequate: bool | None = None
    bellows_used: bool | None = None
    anchors_or_ties_adequate: bool | None = None
    full_system_and_restraints_modeled: bool | None = None
    stress_intensification_included: bool | None = None
    nominal_dimensions_and_joint_factor_one: bool | None = None
    full_temperature_range_and_equipment_movements_included: bool | None = None
    full_thermal_displacements_weight_and_external_loads_included: bool | None = None
    attached_equipment_and_support_capacity_considered: bool | None = None
    cold_spring_credited: bool | None = None
    effective_cold_spring_method_specified_and_used: bool | None = None

@owned_record
@dataclass(frozen=True)
class FlexibilityReview:
    required_modulus: SteelProperty | None
    findings: tuple[Finding, ...]

def review_flexibility(source: SteelPropertySource, evidence: FlexibilityEvidence, *, minimum_operating_temperature_f: Fraction | None=None, flexibility_modulus_used_million_psi: Fraction | None=None, reaction_modulus_used_million_psi: Fraction | None=None) -> FlexibilityReview:
    """See the public API and extraction documentation."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if minimum_operating_temperature_f is not None:
        minimum_operating_temperature_f = _temperature_f(minimum_operating_temperature_f)
    for value in (flexibility_modulus_used_million_psi, reaction_modulus_used_million_psi):
        if value is not None and _exact(value) <= 0:
            raise ValueError('Supplied elastic modulus must be positive')
    findings = []
    if evidence.unrestrained is not True:
        status = 'not_applicable' if evidence.unrestrained is False else 'needs_evidence'
        findings.append(Finding('unrestrained_piping', 'PL-2.5.1', status, 142))
    required = None if evidence.unrestrained is not True or minimum_operating_temperature_f is None else elastic_modulus(source, minimum_operating_temperature_f)

    def add(field, clause, value, applies=True):
        if False in (evidence.unrestrained, applies):
            status = 'not_applicable'
        else:
            active = evidence.unrestrained is True and applies is True
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value if active else None]
        findings.append(Finding(field, clause, status, 143))
    for field, clause in _piping_reference('b3112.pl253_flexibility:70:25'):
        add(field, clause, getattr(evidence, field))
    add('formal_calculation_performed', 'PL-2.5.3(a)', evidence.formal_calculation_performed, evidence.reasonable_doubt_about_flexibility)
    add('anchors_or_ties_adequate', 'PL-2.5.3(b)', evidence.anchors_or_ties_adequate, evidence.bellows_used)
    for field, paragraph in _piping_reference('b3112.pl253_flexibility:80:28'):
        add(field, f'PL-2.5.3({paragraph})', getattr(evidence, field), evidence.formal_calculation_performed)
    for field, clause, value, applies in (('flexibility_modulus_used', 'PL-2.5.3(g)', flexibility_modulus_used_million_psi, evidence.formal_calculation_performed), ('reaction_modulus_used', 'PL-2.5.4(b)', reaction_modulus_used_million_psi, True)):
        matches = None if value is None or required is None else _exact(value) == required.value
        add(field, clause, matches, applies)
    add('effective_cold_spring_method_specified_and_used', 'PL-2.5.3(h)', evidence.effective_cold_spring_method_specified_and_used, evidence.cold_spring_credited)
    return FlexibilityReview(required, tuple(findings))
