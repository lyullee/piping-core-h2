"""Table IX-4 Note (8) service-history advisory."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .pl1_scope import _measurement
from .gr52_operations import _work_control_finding

def review_note12_alloy_suitability(*, temperature_f=None, service_suitability_verified=None):
    """See the public API and extraction documentation."""
    temperature = _measurement(temperature_f, _piping_reference_rc3('rc3:b3112.ix4_service_history:9:46'))
    finding = _work_control_finding('copper_silicon_service_suitability_verified', 'Table IX-4 Note (12)', True, service_suitability_verified, advisory=True, page=230)
    return {'findings': (finding,), 'above_high_temperature_reference': None if temperature is None else temperature > _piping_reference_rc3('rc3:b3112.ix4_service_history:12:119'), 'high_temperature_reference_f': _piping_reference_rc3('rc3:b3112.ix4_service_history:13:44')}

def review_note14_temper(*, material_temper=None, listed_temper_stress_used=None, stress_relieved_tempers):
    """See the public API and extraction documentation."""
    if material_temper is not None and (not isinstance(material_temper, str) or not material_temper.strip()):
        raise ValueError('material_temper must be a nonempty temper designation or None')
    applies = None if material_temper is None else material_temper.strip().upper() in stress_relieved_tempers
    return (_work_control_finding('listed_temper_stress_used', 'Table IX-4 Note (14)', applies, listed_temper_stress_used, page=_piping_reference_rc3('rc3:b3112.ix4_service_history:22:75')),)

def review_note6_leakage(*, prolonged_leak_tightness_without_retightening=None, flange_and_bolt_flexibility_reviewed=None, relaxation_reviewed=None):
    """Review the separate long-term leakage assessment advised by Note (6)."""
    return tuple((_work_control_finding(field, 'Table IX-4 Note (6)', prolonged_leak_tightness_without_retightening, value, advisory=True, page=230) for field, value in (('flange_and_bolt_flexibility_reviewed', flange_and_bolt_flexibility_reviewed), ('relaxation_reviewed', relaxation_reviewed))))

def review_note8_service(*, candidate_thresholds_f, prior_service_maximum_f=None, room_temperature_service=None, verified_note8_threshold_f=None):
    """Evaluate the advisory using the selected row's printed marker temperatures."""
    if room_temperature_service is not None and type(room_temperature_service) is not bool:
        raise ValueError('room_temperature_service must be bool or None')
    candidates = sorted({_measurement(value, 'Note (8) marker temperature') for value in candidate_thresholds_f if value is not None})
    prior_maximum = _measurement(prior_service_maximum_f, 'prior maximum service temperature')
    verified = _measurement(verified_note8_threshold_f, 'verified Note (8) threshold')
    if verified is not None and verified not in candidates:
        raise ValueError('The verified Note (8) threshold must match a source marker')
    threshold = verified
    if threshold is None and len(candidates) == 1:
        threshold = candidates[0]
    exceeded = None
    if prior_maximum is not None and candidates:
        if threshold is not None:
            exceeded = prior_maximum > threshold
        elif prior_maximum <= candidates[0]:
            exceeded = False
        elif prior_maximum > candidates[-1]:
            exceeded = True
    status = 'needs_evidence'
    if room_temperature_service is False or exceeded is False:
        status = 'not_applicable'
    elif room_temperature_service is True and exceeded is True:
        status = 'advisory'
    return {'status': status, 'threshold_f': threshold, 'candidate_thresholds_f': candidates, 'threshold_verified': verified is not None, 'prior_service_above_threshold': exceeded}
