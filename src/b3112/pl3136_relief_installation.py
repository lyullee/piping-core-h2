"""Pressure protection installation and station capacity under PL-3.13.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, paragraph, value, page=162, *, applies=True, recommended=False):
    status = {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}
    return Finding(field, 'PL-3.13.6' + paragraph, 'not_applicable' if applies is False else status[value if applies else None], page)

@owned_record
@dataclass(frozen=True)
class InstallationEvidence:
    rupture_disk: bool | None = None
    corrosion_does_not_impair_operation: bool | None = None
    valves_and_seats_resist_sticking: bool | None = None
    operation_set_pressure_and_leakage_testable: bool | None = None
    rupture_disk_meets_bpvc_viii_1: bool | None = None
    relief_discharge_present: bool | None = None
    safe_discharge_location: bool | None = None
    nearby_exposures_considered: bool | None = None
    api521_setback_used: bool | None = None
    rain_cap_required: bool | None = None
    rain_cap_installed: bool | None = None
    vent_flame_unacceptable: bool | None = None
    permanent_flare_installed: bool | None = None
    static_vent_ignition_concern: bool | None = None
    discharge_rod_and_flammability_criterion_met: bool | None = None
    passages_sized_for_capacity_and_to_avoid_hammer: bool | None = None
    stop_valve_can_disable_relief_without_isolating_source: bool | None = None
    unauthorized_relief_isolation_prevented: bool | None = None
    valve_can_disable_pressure_limiting: bool | None = None
    unauthorized_limiting_device_isolation_prevented: bool | None = None
    district_station_protection_applicable: bool | None = None
    single_incident_cannot_disable_both_devices: bool | None = None
    control_lines_protected_from_foreseeable_damage: bool | None = None
    single_control_line_damage_cannot_disable_both_devices: bool | None = None
    stop_valve_locked_open: bool | None = None
    personnel_instructed_on_attendance_and_relocking: bool | None = None
    duplicate_relief_valves_each_adequate: bool | None = None
    isolation_can_disable_only_one_relief_device: bool | None = None
    limiting_device_valve_locked_open: bool | None = None
    limiting_device_personnel_instructed_on_attendance_and_relocking: bool | None = None

def review_installation(evidence: InstallationEvidence) -> tuple[Finding, ...]:
    """Review documented equipment and installation conditions."""
    if not isinstance(evidence, InstallationEvidence):
        raise ValueError('Expected InstallationEvidence')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    disk = evidence.rupture_disk
    valve = None if disk is None else not disk
    discharge = evidence.relief_discharge_present
    district = evidence.district_station_protection_applicable
    locked_open_conditions = (evidence.stop_valve_locked_open, evidence.personnel_instructed_on_attendance_and_relocking)
    duplicate_relief_conditions = (evidence.duplicate_relief_valves_each_adequate, evidence.isolation_can_disable_only_one_relief_device)
    relief_isolation = evidence.stop_valve_can_disable_relief_without_isolating_source
    limiting_isolation = evidence.valve_can_disable_pressure_limiting
    limiting_conditions = (evidence.limiting_device_valve_locked_open, evidence.limiting_device_personnel_instructed_on_attendance_and_relocking)
    if relief_isolation is False and limiting_conditions == (None, None):
        limiting_conditions = locked_open_conditions
    rules = (('corrosion_does_not_impair_operation', '(a)(1)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:76:58'), valve, False), ('valves_and_seats_resist_sticking', '(a)(2)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:77:55'), valve, False), ('operation_set_pressure_and_leakage_testable', '(a)(3)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:78:66'), valve, False), ('rupture_disk_meets_bpvc_viii_1', '(b)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:79:50'), disk, False), ('safe_discharge_location', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:80:43'), discharge, False), ('nearby_exposures_considered', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:81:47'), discharge, True), ('api521_setback_used', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:82:39'), discharge, True), ('rain_cap_installed', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:83:38'), evidence.rain_cap_required, False), ('permanent_flare_installed', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:84:45'), evidence.vent_flame_unacceptable, False), ('discharge_rod_and_flammability_criterion_met', '(c)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:85:64'), evidence.static_vent_ignition_concern, False), ('passages_sized_for_capacity_and_to_avoid_hammer', '(d)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:86:67'), discharge, False), ('unauthorized_relief_isolation_prevented', '(e)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:87:59'), relief_isolation, False), ('unauthorized_limiting_device_isolation_prevented', '(f)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:88:68'), limiting_isolation, False), ('single_incident_cannot_disable_both_devices', '(g)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:89:63'), district, False), ('control_lines_protected_from_foreseeable_damage', '(g)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:90:67'), district, False), ('single_control_line_damage_cannot_disable_both_devices', '(g)', _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:91:74'), district, False))
    accepted_methods = {'unauthorized_relief_isolation_prevented': all(locked_open_conditions) or all(duplicate_relief_conditions), 'unauthorized_limiting_device_isolation_prevented': all(limiting_conditions)}
    findings = []
    for name, clause, page, applies, recommended in rules:
        value = getattr(evidence, name)
        if value is None and accepted_methods.get(name):
            value = True
        findings.append(_check(name, clause, value, page, applies=applies, recommended=recommended))
    for name, clause, applies, conditions in (('locked_open_method', '(e)(1)', relief_isolation, locked_open_conditions), ('duplicate_relief_method', '(e)(2)', relief_isolation, duplicate_relief_conditions), ('limiting_device_locked_open_method', '(f)', limiting_isolation, limiting_conditions)):
        if any((value is not None for value in conditions)):
            met = False if False in conditions else None if None in conditions else True
            findings.append(_check(name, clause, met, applies=applies))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class StationCapacityReview:
    pressure_limit: Fraction | None
    maximum_remote_capacity_credit: Fraction | None
    findings: tuple[Finding, ...]
    pressure_margin: Fraction | None = None
    remote_capacity_governing_bases: tuple[str, ...] = ()
    remote_capacity_margin: Fraction | None = None
    single_failure_pressure_margin: Fraction | None = None

def review_station_capacity(*, low_pressure_distribution: bool, maop=None, unsafe_equipment_pressure=None, peak_pressure_at_required_capacity=None, remote_device_capacity=None, pipe_capacity_to_remote_station=None, remote_capacity_credited=None, series_regulator_safety_device: bool=False, single_regulator_failure_checks_met: bool | None=None, maximum_pressure_across_single_regulator_failures=None) -> StationCapacityReview:
    """Use common gauge-pressure units and common flow units for remote capacity."""
    if type(low_pressure_distribution) is not bool or type(series_regulator_safety_device) is not bool:
        raise ValueError('Applicability flags must be bool')
    if single_regulator_failure_checks_met is not None and type(single_regulator_failure_checks_met) is not bool:
        raise ValueError('Series regulator evidence must be bool or None')
    if maximum_pressure_across_single_regulator_failures is not None and (not series_regulator_safety_device or single_regulator_failure_checks_met is not None):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl3136_relief_installation:142:25'))
    maop_value = None if maop is None else _dimension(maop, 'MAOP')
    unsafe_pressure = None if unsafe_equipment_pressure is None else _dimension(unsafe_equipment_pressure, 'unsafe equipment pressure')
    if low_pressure_distribution:
        limit = unsafe_pressure
    else:
        limit = None if maop_value is None else Fraction(_piping_reference_rc3('rc3:b3112.pl3136_relief_installation:149:57'), _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:149:61')) * maop_value
    peak = None if peak_pressure_at_required_capacity is None else _dimension(peak_pressure_at_required_capacity, _piping_reference_rc3('rc3:b3112.pl3136_relief_installation:151:44'), allow_zero=True)
    pressure_margin = None if limit is None or peak is None else limit - peak
    pressure_ok = None if pressure_margin is None else pressure_margin > 0 if low_pressure_distribution else pressure_margin >= 0
    findings = [_check('pressure_at_required_capacity_within_limit', '(h)(2)' if low_pressure_distribution else '(h)(1)', pressure_ok)]
    remote = None if remote_device_capacity is None else _dimension(remote_device_capacity, 'remote device capacity', allow_zero=True)
    pipe = None if pipe_capacity_to_remote_station is None else _dimension(pipe_capacity_to_remote_station, 'pipe transfer capacity', allow_zero=True)
    credit_limit = None if remote is None or pipe is None else min(remote, pipe)
    governing_bases = () if credit_limit is None else tuple((name for name, capacity in (('remote_device_capacity', remote), ('pipe_capacity_to_remote_station', pipe)) if capacity == credit_limit))
    credit_margin = None
    if remote_capacity_credited is not None:
        credited = _dimension(remote_capacity_credited, 'remote capacity credited', allow_zero=True)
        if credit_limit is not None:
            credit_margin = credit_limit - credited
        findings.append(_check('remote_credit_within_device_and_transfer_capacity', '(h)(3)', True if credited == 0 else None if credit_margin is None else credit_margin >= 0))
    single_failure_margin = None
    if maximum_pressure_across_single_regulator_failures is not None:
        failure_pressure = _dimension(maximum_pressure_across_single_regulator_failures, 'maximum single regulator failure pressure', allow_zero=True)
        if maop_value is not None:
            single_failure_margin = maop_value - failure_pressure
            single_regulator_failure_checks_met = single_failure_margin >= 0
    if series_regulator_safety_device:
        findings.append(_check('single_regulator_failure_checks_met', '(h)(4)', single_regulator_failure_checks_met))
    return StationCapacityReview(limit, credit_limit, tuple(findings), pressure_margin=pressure_margin, remote_capacity_governing_bases=governing_bases, remote_capacity_margin=credit_margin, single_failure_pressure_margin=single_failure_margin)
