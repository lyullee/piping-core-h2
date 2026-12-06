"""See the public API and extraction documentation."""
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class VaultEvidence:
    no_practicable_alternative: bool | None = None
    valves_present: bool | None = None
    concrete_vault_with_adequate_ventilation: bool | None = None
    structure_designed_and_built_for_imposed_loads: bool | None = None
    adequate_working_space: bool | None = None
    pressure_control_equipment_present: bool | None = None
    equipment_damage_protection_considered: bool | None = None
    pipe_penetrations_present: bool | None = None
    penetrations_prevent_fluid_passage_and_pipe_strain: bool | None = None
    equipment_and_pipe_suitably_supported: bool | None = None
    control_pipe_exposure_minimized: bool | None = None
    opening_locations_minimize_falling_object_hazard: bool | None = None
    controls_protected_from_foot_traffic: bool | None = None
    falling_cover_could_damage_equipment: bool | None = None
    circular_cover_or_equivalent_precautions: bool | None = None
    site_accessibility_considered: bool | None = None
    high_traffic_locations_avoided: bool | None = None
    flood_prone_locations_avoided: bool | None = None
    practical_separation_from_underground_utilities: bool | None = None
    top_ventilation_prevents_hydrogen_buildup: bool | None = None
    regulator_or_relief_vents_present: bool | None = None
    equipment_vents_separate_from_vault_ventilation: bool | None = None
    water_entry_minimized: bool | None = None
    equipment_operates_safely_when_submerged: bool | None = None
    hydrogen_piping_present: bool | None = None
    no_drain_connection_to_other_substructure: bool | None = None
    electrical_equipment_present: bool | None = None
    electrical_equipment_meets_nfpa70: bool | None = None
    control_piping_present: bool | None = None
    workers_can_step_on_controls_under_opening: bool | None = None

def review_vault(evidence: VaultEvidence) -> tuple[Finding, ...]:
    """Review a proposed or installed vault using design and inspection evidence."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    rules = (('no_practicable_alternative', '(a)', True, False), ('concrete_vault_with_adequate_ventilation', '(a)', evidence.valves_present, False), ('structure_designed_and_built_for_imposed_loads', '(b)(1)', True, False), ('adequate_working_space', '(b)(2)', True, False), ('equipment_damage_protection_considered', '(b)(3)', evidence.pressure_control_equipment_present, False), ('penetrations_prevent_fluid_passage_and_pipe_strain', '(b)(4)', evidence.pipe_penetrations_present, False), ('equipment_and_pipe_suitably_supported', '(b)(4)', True, False), ('control_pipe_exposure_minimized', '(b)(4)', evidence.control_piping_present is not False, False), ('opening_locations_minimize_falling_object_hazard', '(b)(5)', True, False), ('controls_protected_from_foot_traffic', '(b)(5)', True, False), ('circular_cover_or_equivalent_precautions', '(b)(6)', evidence.falling_cover_could_damage_equipment, True), ('site_accessibility_considered', '(c)', True, False), ('high_traffic_locations_avoided', '(c)(1)', True, True), ('flood_prone_locations_avoided', '(c)(2)', True, True), ('practical_separation_from_underground_utilities', '(c)(3)', True, True), ('top_ventilation_prevents_hydrogen_buildup', '(d)', True, False), ('equipment_vents_separate_from_vault_ventilation', '(d)', evidence.regulator_or_relief_vents_present, False), ('water_entry_minimized', '(e)(1)', True, False), ('equipment_operates_safely_when_submerged', '(e)(1)', True, False), ('no_drain_connection_to_other_substructure', '(e)(2)', evidence.hydrogen_piping_present, False), ('electrical_equipment_meets_nfpa70', '(e)(3)', evidence.electrical_equipment_present, False))
    findings = []
    for field, paragraph, applies, recommendation in rules:
        if applies is False:
            status = 'not_applicable'
        else:
            value = getattr(evidence, field) if applies is True else None
            if field == 'controls_protected_from_foot_traffic' and evidence.workers_can_step_on_controls_under_opening is False:
                value = True
            failure = 'recommendation_not_met' if recommendation else 'not_met'
            status = {True: 'met', False: failure, None: 'needs_evidence'}[value]
        findings.append(Finding(field, f'PL-3.16{paragraph}', status, 164))
    return tuple(findings)
