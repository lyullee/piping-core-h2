"""Compressor equipment protection and detection under Appendix I-1.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value, *, recommended=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value], 172)

def review_unit_protection(*, induction_or_synchronous_motor: bool, automatic_stop_before_either_safe_speed_exceeded=None, cooling_failure_shutdown_or_alarm=None, lubrication_failure_shutdown_or_alarm=None) -> tuple[Finding, ...]:
    """Review the driver and driven unit's protection evidence."""
    if type(induction_or_synchronous_motor) is not bool:
        raise ValueError('Specify the motor exception')
    overspeed = Finding('automatic_overspeed_stop', 'I-1.3.2.2', 'not_applicable', 172) if induction_or_synchronous_motor else _check('automatic_overspeed_stop', 'I-1.3.2.2', automatic_stop_before_either_safe_speed_exceeded)
    return (overspeed, _check('cooling_failure_shutdown_or_alarm', 'I-1.3.4', cooling_failure_shutdown_or_alarm), _check('lubrication_failure_shutdown_or_alarm', 'I-1.3.4', lubrication_failure_shutdown_or_alarm))

def review_station_pressure_protection(*, maop, peak_protected_pressure=None, installed_and_maintained=None, positive_displacement_transmission_compressor: bool, discharge_device_before_first_block_valve=None, primary_device_is_relief_valve: bool, compressor_capacity=None, relief_capacity=None, compressor_protection_prevents_pipeline_overpressure: bool | None=None, separate_pipeline_protection_per_pl313=None, vent_discharge_safe_unconfined_and_remote=None, vent_capacity_does_not_impair_relief=None) -> tuple[Finding, ...]:
    """Review measured or calculated peak pressure and documented installation."""
    for flag in (positive_displacement_transmission_compressor, primary_device_is_relief_valve):
        if type(flag) is not bool:
            raise ValueError('Compressor and primary device flags must be bool')
    if compressor_protection_prevents_pipeline_overpressure is not None and type(compressor_protection_prevents_pipeline_overpressure) is not bool:
        raise ValueError('Pipeline overpressure evidence must be bool or None')
    maximum = Fraction(_piping_reference_rc3('rc3:b3112.app_i_compressor_safety:54:23'), _piping_reference_rc3('rc3:b3112.app_i_compressor_safety:54:27')) * _dimension(maop, 'station MAOP')
    pressure_ok = None if peak_protected_pressure is None else _dimension(peak_protected_pressure, 'peak protected pressure', allow_zero=True) <= maximum
    findings = [_check('pressure_protection_installed_and_maintained', 'I-1.3.3.1', installed_and_maintained), _check('peak_pressure_at_most_110_percent_maop', 'I-1.3.3.1', pressure_ok)]
    if positive_displacement_transmission_compressor:
        findings.append(_check('discharge_device_before_first_block_valve', 'I-1.3.3.2', discharge_device_before_first_block_valve))
        if primary_device_is_relief_valve:
            capacity_ok = None if compressor_capacity is None or relief_capacity is None else _dimension(relief_capacity, _piping_reference_rc3('rc3:b3112.app_i_compressor_safety:66:44'), allow_zero=True) >= _dimension(compressor_capacity, 'compressor capacity')
            findings.append(_check('relief_capacity_at_least_compressor_capacity', 'I-1.3.3.2', capacity_ok))
    if compressor_protection_prevents_pipeline_overpressure is not True:
        findings.append(_check('separate_pipeline_protection_per_pl313', 'I-1.3.3.2', separate_pipeline_protection_per_pl313 if compressor_protection_prevents_pipeline_overpressure is False else None))
    findings.extend((_check('vent_discharge_safe_unconfined_and_remote', 'I-1.3.3.2', vent_discharge_safe_unconfined_and_remote), _check('vent_discharge_safe_unconfined_and_remote', 'I-1.3.3.3', vent_discharge_safe_unconfined_and_remote), _check('vent_capacity_does_not_impair_relief', 'I-1.3.3.3', vent_capacity_does_not_impair_relief)))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class DetectionReview:
    fixed_system_required: bool | None
    findings: tuple[Finding, ...]

def review_building_detection(*, hazardous_accumulation_possible: bool | None=None, permanently_open_upright_side_percent=None, adequate_forced_or_natural_ventilation=None, fixed_detection_and_alarm_installed=None, monitoring_continuous_except_maintenance=None, alarm_threshold_percent_lel=None, warns_persons_entering_and_inside=None, detector_alarm_layout_considers_configuration=None, signals_unique_and_recognizable=None, ventilation_protects_personnel_during_normal_and_abnormal_operation=None) -> DetectionReview:
    """Check the ventilation exception and fixed detection/alarm evidence."""
    for flag in (hazardous_accumulation_possible, adequate_forced_or_natural_ventilation):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Detection applicability evidence must be bool or None')
    openness = None if permanently_open_upright_side_percent is None else _dimension(permanently_open_upright_side_percent, 'open side percent', allow_zero=True)
    if openness is not None and openness > 100:
        raise ValueError('Open side percent cannot exceed 100')
    open_exception = None if openness is None else openness >= 50
    exceptions = (open_exception, adequate_forced_or_natural_ventilation)
    required = False if hazardous_accumulation_possible is False or True in exceptions else None if hazardous_accumulation_possible is None or None in exceptions else True
    findings = [_check('ventilation_protects_personnel_during_normal_and_abnormal_operation', 'I-1.3.5.2', ventilation_protects_personnel_during_normal_and_abnormal_operation)]
    if required is None:
        findings.append(_check('fixed_detection_requirement_established', 'I-1.3.6.1', None))
    elif required:
        threshold = None if alarm_threshold_percent_lel is None else _dimension(alarm_threshold_percent_lel, 'alarm threshold percent LEL')
        for field, clause, value in (('fixed_detection_and_alarm_installed', 'I-1.3.6.1', fixed_detection_and_alarm_installed), ('monitoring_continuous_except_maintenance', 'I-1.3.6.2(a)', monitoring_continuous_except_maintenance), ('alarm_threshold_at_most_25_percent_lel', 'I-1.3.6.2(a)', None if threshold is None else threshold <= _piping_reference_rc3('rc3:b3112.app_i_compressor_safety:118:115')), ('warns_persons_entering_and_inside', 'I-1.3.6.2(b)', warns_persons_entering_and_inside), ('detector_alarm_layout_considers_configuration', 'I-1.3.6.3', detector_alarm_layout_considers_configuration), ('signals_unique_and_recognizable', 'I-1.3.6.4', signals_unique_and_recognizable)):
            findings.append(_check(field, clause, value))
    return DetectionReview(required, tuple(findings))

def review_hydrogen_engine_muffler(*, external_shell_ductile_and_properly_designed=None, baffles_vent_all_compartments=None) -> tuple[Finding, ...]:
    """Review a muffler serving an engine that uses hydrogen fuel."""
    return (_check('external_shell_ductile_and_properly_designed', 'I-1.3.5.1', external_shell_ductile_and_properly_designed), _check('baffles_vent_all_compartments', 'I-1.3.5.1', baffles_vent_all_compartments, recommended=True))
