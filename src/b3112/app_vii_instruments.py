"""Instrument operation and calibration evidence under Appendix VII-4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .gr52_operations import _work_control_finding
from .pl1_scope import _measurement

def review_detection_instrument(*, operated_per_manufacturer=None, tested_daily=None, tested_before_use=None, manufacturer_calibration_instructions_followed=None, regular_schedule_reflects_type_and_usage=None, gas_detector_in_use=None, maximum_calibration_check_interval_months=None, repaired_or_parts_replaced=None, calibrated_after_repair_or_replacement=None, calibration_change_suspected=None, calibrated_after_suspected_change=None):
    """Review one instrument using the maximum observed or scheduled in-use interval."""
    operation_tests = (tested_daily, tested_before_use)
    if any((value is not None and type(value) is not bool for value in operation_tests)):
        raise ValueError('Operation test evidence must be bool or None')
    tested = True if True in operation_tests else None if None in operation_tests else False
    months = _measurement(maximum_calibration_check_interval_months, 'calibration check interval', 0)
    checks = (('operated_per_manufacturer', 'VII-4.1', True, operated_per_manufacturer), ('tested_daily_or_before_use', 'VII-4.1', True, tested), ('manufacturer_calibration_instructions_followed', 'VII-4.2', True, manufacturer_calibration_instructions_followed), ('calibrated_after_repair_or_replacement', 'VII-4.2(a)', repaired_or_parts_replaced, calibrated_after_repair_or_replacement), ('regular_schedule_reflects_type_and_usage', 'VII-4.2(b)', True, regular_schedule_reflects_type_and_usage), ('gas_detector_calibration_checked_at_least_monthly', 'VII-4.2(b)', gas_detector_in_use, None if months is None else months <= _piping_reference_rc3('rc3:b3112.app_vii_instruments:28:47')), ('calibrated_after_suspected_change', 'VII-4.2(c)', calibration_change_suspected, calibrated_after_suspected_change))
    return tuple((_work_control_finding(field, clause, applies, value, page=190) for field, clause, applies, value in checks))
