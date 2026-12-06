"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value, page=174, *, recommendation=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value], page)

@owned_record
@dataclass(frozen=True)
class MeteringEvidence:
    design_per_pl33_and_resolved_design_factor_reference: bool | None = None
    pressure_flow_run_has_high_frequency_vibration: bool | None = None
    threaded_reducing_bushings_avoided: bool | None = None
    pressure_test_per_pl310_and_applicable_location_class: bool | None = None
    non_test_instrumentation_isolated: bool | None = None
    test_fluid_removed_and_piping_purged: bool | None = None
    cold_gaseous_hydrogen_line: bool | None = None
    helium_used_for_purge: bool | None = None
    safety_setback_required: bool | None = None
    required_safety_setback_met: bool | None = None
    turbine_or_positive_displacement_meter: bool | None = None
    meter_blowdown_or_restricting_plate_sizing_considered: bool | None = None

def review_metering(evidence: MeteringEvidence, *, inlet_maximum_design_pressure, minimum_rating_through_outlet_stop_valves=None) -> tuple[Finding, ...]:
    """Review a meter or control run. Use a common pressure unit and datum."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    inlet = _dimension(inlet_maximum_design_pressure, 'inlet design pressure')
    rating_ok = None if minimum_rating_through_outlet_stop_valves is None else _dimension(minimum_rating_through_outlet_stop_valves, 'minimum run rating') >= inlet
    findings = [_check('run_rating_meets_inlet_design_pressure', 'I-3.1.1', rating_ok, _piping_reference_rc3('rc3:b3112.app_i_metering:49:87'))]
    for name, clause, applies, recommended, page in (('design_per_pl33_and_resolved_design_factor_reference', 'I-3.1.1', True, False, _piping_reference_rc3('rc3:b3112.app_i_metering:51:89')), ('threaded_reducing_bushings_avoided', 'I-3.1.1', evidence.pressure_flow_run_has_high_frequency_vibration, True, _piping_reference_rc3('rc3:b3112.app_i_metering:52:121')), ('pressure_test_per_pl310_and_applicable_location_class', 'I-3.1.2', True, False, _piping_reference_rc3('rc3:b3112.app_i_metering:53:90')), ('non_test_instrumentation_isolated', 'I-3.1.2', True, True, _piping_reference_rc3('rc3:b3112.app_i_metering:54:69')), ('test_fluid_removed_and_piping_purged', 'I-3.1.2', True, False, _piping_reference_rc3('rc3:b3112.app_i_metering:55:73')), ('helium_used_for_purge', 'I-3.1.2', evidence.cold_gaseous_hydrogen_line, False, _piping_reference_rc3('rc3:b3112.app_i_metering:56:89')), ('required_safety_setback_met', 'I-3.1.3', evidence.safety_setback_required, False, _piping_reference_rc3('rc3:b3112.app_i_metering:57:92')), ('meter_blowdown_or_restricting_plate_sizing_considered', 'I-3.2', evidence.turbine_or_positive_displacement_meter, False, _piping_reference_rc3('rc3:b3112.app_i_metering:59:65'))):
        if applies is not False:
            findings.append(_check(name, clause, getattr(evidence, name) if applies else None, page, recommendation=recommended))
    return tuple(findings)

def _erosional_velocity_squared(minimum_pipeline_pressure_psia, flowing_temperature_rankine, compressibility):
    p = _dimension(minimum_pipeline_pressure_psia, 'minimum absolute pressure')
    t = _dimension(flowing_temperature_rankine, 'flowing absolute temperature')
    z = _dimension(compressibility, _piping_reference_rc3('rc3:b3112.app_i_metering:70:36'))
    return 100 ** 2 * z * Fraction(_piping_reference_rc3('rc3:b3112.app_i_metering:71:35')) * t / (29 * Fraction(_piping_reference_rc3('rc3:b3112.app_i_metering:71:65')) * p)

@owned_record
@dataclass(frozen=True)
class FlowReview:
    erosional_velocity_ft_s: Decimal
    findings: tuple[Finding, ...]

def review_pressure_flow(*, minimum_pipeline_pressure_psia, flowing_temperature_rankine, compressibility, peak_velocity_ft_s=None, sound_pressure_dba=None, monitor_regulator_in_series: bool | None=None, sized_downstream_relief: bool | None=None, overpressure_shutoff_valve: bool | None=None, regulator_failure_alarm_considered: bool | None=None, each_regulator_line_has_separate_isolation: bool | None=None, internal_and_external_freezing_prevented: bool | None=None, acoustic_vibration_avoided: bool | None=None) -> FlowReview:
    """Check the supplied protective arrangement and peak operating conditions."""
    methods = (monitor_regulator_in_series, sized_downstream_relief, overpressure_shutoff_valve)
    if any((value is not None and type(value) is not bool for value in methods)):
        raise ValueError('Protection method evidence must be bool or None')
    protected = True if True in methods else None if None in methods else False
    square = _erosional_velocity_squared(minimum_pipeline_pressure_psia, flowing_temperature_rankine, compressibility)
    peak = None if peak_velocity_ft_s is None else _dimension(peak_velocity_ft_s, 'peak velocity', allow_zero=True)
    sound_ok = None if sound_pressure_dba is None else _dimension(sound_pressure_dba, 'sound pressure level', allow_zero=True) < 110
    findings = [_check('listed_overpressure_protection_provided', 'I-3.4.1', protected), _check('each_regulator_line_has_separate_isolation', 'I-3.4.2', each_regulator_line_has_separate_isolation), _check('internal_and_external_freezing_prevented', 'I-3.4.3', internal_and_external_freezing_prevented), _check('sound_pressure_below_110_dba', 'I-3.4.4', sound_ok), _check('peak_velocity_at_most_erosional_velocity', 'I-3.4.5', None if peak is None else peak ** _piping_reference_rc3('rc3:b3112.app_i_metering:105:49') <= square, recommendation=True), _check('acoustic_vibration_avoided', 'I-3.4.5', acoustic_vibration_avoided)]
    if monitor_regulator_in_series is not False:
        findings.append(_check('regulator_failure_alarm_considered', 'I-3.4.1', regulator_failure_alarm_considered if monitor_regulator_in_series else None, recommendation=True))
    with localcontext(Context(prec=34)):
        velocity = (Decimal(square.numerator) / Decimal(square.denominator)).sqrt()
    return FlowReview(velocity, tuple(findings))

def review_electrical(*, electrical_equipment_and_wiring_meet_applicable_code=None, electronic_equipment_properly_grounded_and_isolated=None, corrosion_control_isolation_equipment_inside=None, equipment_designed_for_combustible_atmosphere=None, ups_or_redundant_backup_considered=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if corrosion_control_isolation_equipment_inside is not None and type(corrosion_control_isolation_equipment_inside) is not bool:
        raise ValueError('Indoor installation evidence must be bool or None')
    findings = [_check('electrical_equipment_and_wiring_meet_applicable_code', 'I-3.6.1', electrical_equipment_and_wiring_meet_applicable_code), _check('electronic_equipment_properly_grounded_and_isolated', 'I-3.6.2', electronic_equipment_properly_grounded_and_isolated), _check('ups_or_redundant_backup_considered', 'I-3.6.3', ups_or_redundant_backup_considered)]
    if corrosion_control_isolation_equipment_inside is not False:
        findings.append(_check('indoor_isolation_equipment_designed_for_combustible_atmosphere', 'I-3.6.2', equipment_designed_for_combustible_atmosphere if corrosion_control_isolation_equipment_inside else None, recommendation=True))
    return tuple(findings)

def review_optional_design_considerations(*, meter_design_size_and_flow_allow_proving_taps: bool | None=None, proving_taps_considered: bool | None=None, rotary_or_turbine_meter: bool | None=None, upstream_dry_hydrogen_filters_considered: bool | None=None, expansion_to_larger_piping_after_regulator_or_control_valve: bool | None=None, immediate_downstream_conical_reducer_used: bool | None=None) -> tuple[Finding, ...]:
    """Track nonmandatory guidance under I-3.3 and I-3.5."""
    rules = (('proving_taps_considered', 'I-3.3.1', meter_design_size_and_flow_allow_proving_taps, proving_taps_considered), ('upstream_dry_hydrogen_filters_considered', 'I-3.3.2', rotary_or_turbine_meter, upstream_dry_hydrogen_filters_considered), ('immediate_downstream_conical_reducer_used', 'I-3.5', expansion_to_larger_piping_after_regulator_or_control_valve, immediate_downstream_conical_reducer_used))
    findings = []
    for field, clause, applies, evidence in rules:
        if any((value is not None and type(value) is not bool for value in (applies, evidence))):
            raise ValueError(f'{field} applicability and evidence must be bool or None')
        if applies is False:
            findings.append(Finding(field, clause, 'not_applicable', 174))
        else:
            findings.append(_check(field, clause, evidence if applies else None, recommendation=True))
    return tuple(findings)
