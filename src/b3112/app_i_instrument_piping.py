"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class InstrumentPipingEvidence:
    materials_suitable_for_service: bool | None = None
    takeoff_components_suitable_for_pressure_temperature_and_fatigue: bool | None = None
    shutoff_at_each_takeoff_as_near_as_practicable: bool | None = None
    blowdown_needed_for_safe_operation: bool | None = None
    required_blowdown_valves_installed: bool | None = None
    subject_to_clogging: bool | None = None
    suitable_cleaning_connections: bool | None = None
    manufacturer_specifies_pipe_or_tubing: bool | None = None
    installed_safety_at_least_code_equivalent: bool | None = None
    may_contain_liquids: bool | None = None
    protected_against_freezing_damage: bool | None = None
    liquids_may_accumulate: bool | None = None
    drains_or_drips_provided: bool | None = None
    arrangement_and_support_protect_against_operating_and_external_loads: bool | None = None
    corrosion_protection_provided: bool | None = None
    joints_suitable_for_pressure_and_temperature: bool | None = None
    screwed_end_valves_with_flared_flareless_or_compression_fittings: bool | None = None
    required_adapters_installed: bool | None = None
    slip_type_expansion_joints_absent: bool | None = None
    expansion_accommodated_by_piping_flexibility: bool | None = None
    all_joints_examined_with_hydrogen_detector_after_installation_and_fill: bool | None = None
    leaks_detected: bool | None = None
    detected_leaks_repaired_before_service_acceptance: bool | None = None

def review_instrument_piping(evidence: InstrumentPipingEvidence, *, permanently_closed_system: bool) -> tuple[Finding, ...]:
    """Review one instrument, control or sample piping scope."""
    if type(permanently_closed_system) is not bool:
        raise ValueError('permanently_closed_system must be bool')
    if not isinstance(evidence, InstrumentPipingEvidence):
        raise ValueError('evidence must be InstrumentPipingEvidence')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if permanently_closed_system:
        return (Finding('instrument_piping_scope', 'I-2.1.2', 'not_applicable', _piping_reference_rc3('rc3:b3112.app_i_instrument_piping:49:80')),)
    rules = ((_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:51:9'), 'materials_suitable_for_service', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:52:9'), 'takeoff_components_suitable_for_pressure_temperature_and_fatigue', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:53:9'), 'shutoff_at_each_takeoff_as_near_as_practicable', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:54:9'), 'required_blowdown_valves_installed', evidence.blowdown_needed_for_safe_operation), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:55:9'), 'suitable_cleaning_connections', evidence.subject_to_clogging), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:56:9'), 'installed_safety_at_least_code_equivalent', evidence.manufacturer_specifies_pipe_or_tubing), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:57:9'), 'protected_against_freezing_damage', evidence.may_contain_liquids), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:58:9'), 'drains_or_drips_provided', evidence.liquids_may_accumulate), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:59:9'), 'arrangement_and_support_protect_against_operating_and_external_loads', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:60:9'), 'corrosion_protection_provided', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:61:9'), 'joints_suitable_for_pressure_and_temperature', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:62:9'), 'required_adapters_installed', evidence.screwed_end_valves_with_flared_flareless_or_compression_fittings), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:63:9'), 'slip_type_expansion_joints_absent', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:64:9'), 'expansion_accommodated_by_piping_flexibility', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:65:9'), 'all_joints_examined_with_hydrogen_detector_after_installation_and_fill', True), (_piping_reference_rc3('rc3:b3112.app_i_instrument_piping:66:9'), 'detected_leaks_repaired_before_service_acceptance', evidence.leaks_detected))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(name, f'I-2.2.{paragraph}', 'not_applicable' if applies is False else statuses[getattr(evidence, name) if applies else None], 173) for paragraph, name, applies in rules))
