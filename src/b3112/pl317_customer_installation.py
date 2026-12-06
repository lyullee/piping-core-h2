"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact

@owned_record
@dataclass(frozen=True)
class CustomerInstallationEvidence:
    metering_and_associated_facilities_above_grade_and_protected: bool | None = None
    protected_against_vandalism_and_damage: bool | None = None
    rapid_deterioration_likely: bool | None = None
    proven_deterioration_protection: bool | None = None
    equipment_may_induce_vacuum: bool | None = None
    downstream_backpressure_regulator_installed: bool | None = None
    equipment_may_induce_backpressure: bool | None = None
    equipment_connected_to_oxygen_or_compressed_air: bool | None = None
    downstream_check_valve_or_equivalent_installed: bool | None = None
    service_or_relief_vents_required: bool | None = None
    vents_terminate_outdoors_with_rain_and_insect_resistant_fittings: bool | None = None
    discharge_free_and_away_from_building_openings: bool | None = None
    regulator_may_be_submerged_in_flood: bool | None = None
    antiflood_breather_installed: bool | None = None
    undue_stresses_prevented: bool | None = None
    lead_or_easily_damaged_connections_absent: bool | None = None
    standard_weight_close_all_thread_nipples_absent: bool | None = None
    flood_vent_extension_present: bool | None = None

def review_customer_installation(evidence: CustomerInstallationEvidence, *, maximum_operating_pressure=None, manufacturer_meter_pressure_rating=None, vent_end_elevation=None, expected_flood_elevation=None) -> tuple[Finding, ...]:
    """Review the metering installation using common pressure units and elevation datum."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    maximum = None if maximum_operating_pressure is None else _dimension(maximum_operating_pressure, _piping_reference_rc3('rc3:b3112.pl317_customer_installation:45:101'), allow_zero=True)
    rating = None if manufacturer_meter_pressure_rating is None else _dimension(manufacturer_meter_pressure_rating, 'meter rating')
    vent = None if vent_end_elevation is None else _exact(vent_end_elevation)
    flood = None if expected_flood_elevation is None else _exact(expected_flood_elevation)
    pressure_ok = None if maximum_operating_pressure is None or manufacturer_meter_pressure_rating is None else maximum <= rating
    sources = (evidence.equipment_may_induce_backpressure, evidence.equipment_connected_to_oxygen_or_compressed_air)
    check_valve_applies = True if True in sources else None if None in sources else False
    extension = evidence.flood_vent_extension_present
    above_flood = False if extension is False else None
    if extension is not False and vent_end_elevation is not None and (expected_flood_elevation is not None):
        above_flood = vent > flood
    routes = (evidence.antiflood_breather_installed, above_flood)
    flood_ok = True if True in routes else None if None in routes else False
    vents = evidence.service_or_relief_vents_required
    rules = (('metering_above_grade_and_protected', '(a)', True, evidence.metering_and_associated_facilities_above_grade_and_protected), ('meter_pressure_within_manufacturer_rating', '(b)', True, pressure_ok), ('protected_against_vandalism_and_damage', '(c)', True, evidence.protected_against_vandalism_and_damage), ('proven_deterioration_protection', '(d)', evidence.rapid_deterioration_likely, evidence.proven_deterioration_protection), ('downstream_backpressure_regulator_installed', '(e)(1)', evidence.equipment_may_induce_vacuum, evidence.downstream_backpressure_regulator_installed), ('downstream_check_valve_or_equivalent_installed', '(e)(2)', check_valve_applies, evidence.downstream_check_valve_or_equivalent_installed), ('outdoor_weather_and_insect_resistant_vents', '(f)', vents, evidence.vents_terminate_outdoors_with_rain_and_insect_resistant_fittings), ('discharge_free_and_away_from_building_openings', '(f)', vents, evidence.discharge_free_and_away_from_building_openings), ('antiflood_breather_or_vent_above_flood', '(f)', evidence.regulator_may_be_submerged_in_flood, flood_ok), ('undue_stresses_prevented', '(g)', True, evidence.undue_stresses_prevented), ('lead_or_easily_damaged_connections_absent', '(g)', True, evidence.lead_or_easily_damaged_connections_absent), (_piping_reference('b3112.pl317_customer_installation:76:9'), '(g)', True, evidence.standard_weight_close_all_thread_nipples_absent))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(field, 'PL-3.17' + clause, 'not_applicable' if applies is False else statuses[value if applies else None], 165) for field, clause, applies, value in rules))
