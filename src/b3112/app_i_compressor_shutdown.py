"""Compressor station electrical, fire protection and ESD review."""
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class ElectricalEvidence:
    nfpa70_met_as_commercial_equipment_permits: bool | None = None
    energized_hazardous_area_installations_present: bool | None = None
    energized_hazardous_area_installations_meet_class_i_division_1: bool | None = None
    fire_protection_recommendations_met: bool | None = None
    fire_pumps_present: bool | None = None
    fire_pumps_unaffected_by_esd: bool | None = None

@owned_record
@dataclass(frozen=True)
class ShutdownEvidence:
    esd_installed: bool | None = None
    all_hydrogen_blocked_from_station: bool | None = None
    station_piping_can_be_blown_down: bool | None = None
    all_compression_and_hydrogen_fired_equipment_stops: bool | None = None
    required_electrical_facilities_deenergized: bool | None = None
    blowdown_to_safe_unconfined_location: bool | None = None
    controls_near_exit_gates: bool | None = None
    distribution_shutdown_outside_buildings: bool | None = None

@owned_record
@dataclass(frozen=True)
class ShutdownLocation:
    outside_hydrogen_area: bool | None = None
    distance_from_station_limits_ft: Fraction | None = None
    independently_operable: bool | None = None
    location_id: str | None = None

def _validate(evidence):
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')

def _finding(field, clause, value, *, recommended=False, applies=True):
    status = {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}
    return Finding(field, clause, 'not_applicable' if applies is False else status[value if applies else None], 171)

def review_electrical_and_fire_protection(evidence: ElectricalEvidence) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate(evidence)
    return (_finding('nfpa70_met_as_commercial_equipment_permits', 'I-1.2', evidence.nfpa70_met_as_commercial_equipment_permits), _finding('energized_hazardous_area_installations_meet_class_i_division_1', 'I-1.2', evidence.energized_hazardous_area_installations_meet_class_i_division_1, applies=evidence.energized_hazardous_area_installations_present), _finding('fire_protection_recommendations_met', 'I-1.3.1', evidence.fire_protection_recommendations_met, recommended=True), _finding('fire_pumps_unaffected_by_esd', 'I-1.3.1', evidence.fire_pumps_unaffected_by_esd, applies=evidence.fire_pumps_present))

def review_emergency_shutdown(evidence: ShutdownEvidence, *, transmission_station: bool, supplies_distribution_directly: bool, locations: tuple[ShutdownLocation, ...] | None=None, location_basis=None) -> tuple[Finding, ...]:
    """Review a station and its distinct documented ESD control locations.

    The electrical evidence covers deenergization with the source exceptions
    for emergency lighting and equipment protection.
    Distinct IDs alone do not prove two physical locations. Supply documented
    location_basis records; legacy declarations remain needs_evidence.
    """
    _validate(evidence)
    if any((type(flag) is not bool for flag in (transmission_station, supplies_distribution_directly))):
        raise ValueError('Station applicability flags must be bool')
    checks = []
    if transmission_station:
        clause = 'I-1.3.2.1(a)'
        for name in _piping_reference('b3112.app_i_compressor_shutdown:91:20'):
            checks.append(_finding(name, clause, getattr(evidence, name)))
        from .shutdown_binding import assess_locations
        enough = assess_locations(locations, location_basis)['enough']
        checks.append(_finding('two_independently_operable_locations_outside_hydrogen_area_within_500_ft', clause, enough))
        checks.append(_finding('controls_near_exit_gates', clause, evidence.controls_near_exit_gates, recommended=True))
    elif location_basis is not None:
        raise ValueError('Location basis requires the transmission-station scope')
    if supplies_distribution_directly:
        clause = 'I-1.3.2.1(b)'
        checks.extend((_finding('distribution_shutdown_outside_buildings', clause, evidence.distribution_shutdown_outside_buildings), _finding('all_hydrogen_blocked_from_station', clause, evidence.all_hydrogen_blocked_from_station)))
    return tuple(checks)
