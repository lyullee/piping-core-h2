"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value, page=172):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_station_piping(*, instrument_control_or_sample_piping: bool, steel_piping_through_main_connection: bool | None=None, referenced_design_factor_met: bool | None=None, applicable_pl374_installation_met: bool | None=None, small_addition_to_operating_station: bool | None=None, operating_conditions_make_testing_impracticable: bool | None=None, tested_after_installation_per_pl3105_class3: bool | None=None, emergency_valves_and_controls_identified_by_signs: bool | None=None, important_pressure_piping_function_identified: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(instrument_control_or_sample_piping) is not bool:
        raise ValueError('Specify whether this is instrument, control or sample piping')
    test_conditions = (small_addition_to_operating_station, operating_conditions_make_testing_impracticable)
    for value in (*test_conditions, tested_after_installation_per_pl3105_class3):
        if value is not None and type(value) is not bool:
            raise ValueError('Testing evidence must be bool or None')
    findings = []
    if not instrument_control_or_sample_piping:
        findings.extend((_check('steel_piping_through_main_connection', 'I-1.4.1(a)', steel_piping_through_main_connection), _check('referenced_design_factor_met', 'I-1.4.1(a)', referenced_design_factor_met)))
    findings.append(_check('applicable_pl374_installation_met', 'I-1.4.1(b)', applicable_pl374_installation_met))
    if all(test_conditions):
        findings.append(Finding('postinstallation_test', 'I-1.4.1(c)', 'not_applicable', 172))
    else:
        tested = tested_after_installation_per_pl3105_class3
        if tested is False and False not in test_conditions:
            tested = None
        findings.append(_check('tested_after_installation_per_pl3105_class3', 'I-1.4.1(c)', tested))
    findings.extend((_check('emergency_valves_and_controls_identified_by_signs', 'I-1.4.1(d)', emergency_valves_and_controls_identified_by_signs), _check('important_pressure_piping_function_identified', 'I-1.4.1(d)', important_pressure_piping_function_identified)))
    return tuple(findings)

def review_fuel_piping(*, serves_buildings_or_residential_areas: bool | None=None, master_shutoff_outside_buildings_and_residential_areas: bool | None=None, pressure_limiting_devices_provided: bool | None=None, normal_operating_pressure=None, maop=None, peak_limited_pressure=None, engine_or_driven_equipment_maintenance_applies: bool | None=None, fuel_cannot_enter_power_cylinders_and_actuate_parts: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for value in (serves_buildings_or_residential_areas, engine_or_driven_equipment_maintenance_applies):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    findings = []
    if serves_buildings_or_residential_areas is not False:
        findings.append(_check('master_shutoff_outside_buildings_and_residential_areas', 'I-1.4.2(a)', master_shutoff_outside_buildings_and_residential_areas if serves_buildings_or_residential_areas else None, 173))
    findings.append(_check('pressure_limiting_devices_provided', 'I-1.4.2(b)', pressure_limiting_devices_provided, 173))
    peak = None if peak_limited_pressure is None else _dimension(peak_limited_pressure, 'peak limited pressure')
    for name, pressure, numerator, denominator in (('peak_at_most_125_percent_normal_pressure', normal_operating_pressure, _piping_reference_rc3('rc3:b3112.app_i_compressor_piping:73:80'), _piping_reference_rc3('rc3:b3112.app_i_compressor_piping:73:83')), ('peak_at_most_110_percent_maop', maop, _piping_reference_rc3('rc3:b3112.app_i_compressor_piping:74:48'), _piping_reference_rc3('rc3:b3112.app_i_compressor_piping:74:52'))):
        limit = None if pressure is None else _dimension(pressure, name) * numerator / denominator
        findings.append(_check(name, 'I-1.4.2(b)', None if peak is None or limit is None else peak <= limit, 173))
    if engine_or_driven_equipment_maintenance_applies is not False:
        findings.append(_check('fuel_cannot_enter_power_cylinders_and_actuate_parts', 'I-1.4.2(c)', fuel_cannot_enter_power_cylinders_and_actuate_parts if engine_or_driven_equipment_maintenance_applies else None, 173))
    return tuple(findings)
