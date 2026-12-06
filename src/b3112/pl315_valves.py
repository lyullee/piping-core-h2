"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _finding(field, clause, value, page=163, *, recommended=False, applies=True):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'PL-3.15.' + clause, {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value] if applies else 'not_applicable', page)

@owned_record
@dataclass(frozen=True)
class ValveSpacingReview:
    nominal_maximum_miles: int
    findings: tuple[Finding, ...]
    nominal_spacing_margin_miles: Fraction | None = None

def review_transmission_spacing(*, predominant_location_class: int, spacing_miles=None, sectionalizing_valves_installed_during_construction: bool | None=None, continuous_accessibility_primary: bool | None=None, other_spacing_factors_considered: bool | None=None, slight_adjustment_for_more_accessible_location_justified: bool | None=None, nominal_maximum_miles: int | None=None) -> ValveSpacingReview:
    """See the public API and extraction documentation."""
    if type(predominant_location_class) is not int or not 1 <= predominant_location_class <= 4:
        raise ValueError('predominant_location_class must be 1 through 4')
    if nominal_maximum_miles is not None and (type(nominal_maximum_miles) is not int or nominal_maximum_miles <= 0):
        raise ValueError('nominal_maximum_miles must be a positive integer')
    if slight_adjustment_for_more_accessible_location_justified is not None and type(slight_adjustment_for_more_accessible_location_justified) is not bool:
        raise ValueError('Adjustment justification must be bool or None')
    maximum = _piping_reference('b3112.pl315_valves:45:14')[predominant_location_class - 1] if nominal_maximum_miles is None else nominal_maximum_miles
    findings = [_finding('sectionalizing_valves_installed_during_construction', '1(a)', sectionalizing_valves_installed_during_construction), _finding('continuous_accessibility_primary', '1(a)', continuous_accessibility_primary), _finding('other_spacing_factors_considered', '1(a)', other_spacing_factors_considered)]
    spacing = None if spacing_miles is None else _dimension(spacing_miles, _piping_reference_rc3('rc3:b3112.pl315_valves:54:75'))
    margin = None if spacing is None else maximum - spacing
    within_limit = None if margin is None else margin >= 0
    findings.append(_finding('spacing_within_class_limit', f'1(b)({predominant_location_class})', within_limit))
    exception = _finding('slight_adjustment_for_more_accessible_location_justified', '1(c)', slight_adjustment_for_more_accessible_location_justified if within_limit is False else None)
    if within_limit is True:
        exception = Finding(exception.field, exception.clause, 'not_applicable', exception.pdf_page)
    findings.append(exception)
    findings.append(_finding('spacing_acceptable_after_adjustment', '1(c)' if within_limit is False else '1(b)', slight_adjustment_for_more_accessible_location_justified if within_limit is False else within_limit))
    return ValveSpacingReview(maximum, tuple(findings), nominal_spacing_margin_miles=margin)

def review_valve_ventilation(*, in_confined_space_or_vault: bool | None=None, adequate_ventilation: bool | None=None) -> Finding:
    clause = '1(d)'
    for value in (in_confined_space_or_vault, adequate_ventilation):
        if value is not None and type(value) is not bool:
            raise ValueError('Valve location and ventilation evidence must be bool or None')
    if in_confined_space_or_vault is False:
        return Finding('adequate_ventilation', 'PL-3.15.' + clause, 'not_applicable', 163)
    return _finding('adequate_ventilation', clause, adequate_ventilation if in_confined_space_or_vault else None)

def review_transmission_valves(*, block_valves_accessible_and_protected: bool | None=None, operating_device_accessible_to_authorized_persons: bool | None=None, valves_supported_against_piping_movement: bool | None=None, blowdown_discharge_without_undue_hazard: bool | None=None, each_section_can_blow_down_to_open_atmosphere_only: bool | None=None, emergency_blowdown_capacity_as_rapid_as_practicable: bool | None=None, automatic_valves_used: bool | None=None, automatic_valve_use_and_installation_determined_by_operator: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if automatic_valves_used is not None and type(automatic_valves_used) is not bool:
        raise ValueError('Automatic valve applicability must be bool or None')
    discretion = _finding('automatic_valve_use_and_installation_determined_by_operator', '3(a)(4)', automatic_valve_use_and_installation_determined_by_operator, 164)
    if automatic_valves_used is False:
        discretion = Finding(discretion.field, discretion.clause, 'not_applicable', discretion.pdf_page)
    return (*(_finding(field, clause, value, page) for field, clause, value, page in (('block_valves_accessible_and_protected', '3(a)(1)', block_valves_accessible_and_protected, _piping_reference_rc3('rc3:b3112.pl315_valves:100:100')), ('blowdown_discharge_without_undue_hazard', '3(a)(1)', blowdown_discharge_without_undue_hazard, _piping_reference_rc3('rc3:b3112.pl315_valves:101:104')), ('operating_device_accessible_to_authorized_persons', '3(a)(2)', operating_device_accessible_to_authorized_persons, _piping_reference_rc3('rc3:b3112.pl315_valves:103:60')), ('valves_supported_against_piping_movement', '3(a)(2)', valves_supported_against_piping_movement, _piping_reference_rc3('rc3:b3112.pl315_valves:104:106')), ('each_section_can_blow_down_to_open_atmosphere_only', '3(a)(3)', each_section_can_blow_down_to_open_atmosphere_only, _piping_reference_rc3('rc3:b3112.pl315_valves:106:61')), ('emergency_blowdown_capacity_as_rapid_as_practicable', '3(a)(3)', emergency_blowdown_capacity_as_rapid_as_practicable, _piping_reference_rc3('rc3:b3112.pl315_valves:108:62')))), discretion)

def review_distribution_valves(*, high_pressure_distribution: bool, main_valves_accessible_for_emergency_operation: bool | None=None, spacing_considers_pressure_size_local_conditions_and_consumers: bool | None=None, regulator_station_present: bool | None=None, regulator_station_inlet_valve_installed: bool | None=None, inlet_valve_can_be_operated_during_station_emergency: bool | None=None, buried_enclosure_present: bool | None=None, enclosure_does_not_transmit_loads_to_main: bool | None=None) -> tuple[Finding, ...]:
    """Review distribution-main valves and any regulator-station inlet valve."""
    if type(high_pressure_distribution) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl315_valves:123:25'))
    for value in (main_valves_accessible_for_emergency_operation, spacing_considers_pressure_size_local_conditions_and_consumers, regulator_station_present, regulator_station_inlet_valve_installed, inlet_valve_can_be_operated_during_station_emergency, buried_enclosure_present, enclosure_does_not_transmit_loads_to_main):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    findings = [_finding('main_valves_accessible_for_emergency_operation', '3(b)(2)', main_valves_accessible_for_emergency_operation, _piping_reference_rc3('rc3:b3112.pl315_valves:132:73'))]
    findings.extend((_finding('high_pressure_main_valves_accessible', _piping_reference_rc3('rc3:b3112.pl315_valves:134:57'), main_valves_accessible_for_emergency_operation, applies=high_pressure_distribution), _finding('spacing_considers_pressure_size_local_conditions_and_consumers', _piping_reference_rc3('rc3:b3112.pl315_valves:136:83'), spacing_considers_pressure_size_local_conditions_and_consumers if high_pressure_distribution else None, recommended=True, applies=high_pressure_distribution)))
    for field, evidence in (('regulator_station_inlet_valve_installed', regulator_station_inlet_valve_installed), ('inlet_valve_can_be_operated_during_station_emergency', inlet_valve_can_be_operated_during_station_emergency)):
        findings.append(_finding(field, '3(b)(1)', evidence if regulator_station_present else None, 164, applies=regulator_station_present is not False))
    findings.append(_finding('enclosure_does_not_transmit_loads_to_main', '3(b)(2)', enclosure_does_not_transmit_loads_to_main if buried_enclosure_present else None, 164, applies=buried_enclosure_present is not False))
    return tuple(findings)
