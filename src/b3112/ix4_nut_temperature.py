"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
from .pl1_scope import _measurement
GRADE_LIMITS = {_piping_reference_rc3('rc3:b3112.ix4_nut_temperature:11:4'): _piping_reference('b3112.ix4_nut_temperature:9:9'), **dict.fromkeys((_piping_reference_rc3('rc3:b3112.ix4_nut_temperature:12:21'), '2H', '2HM'), _piping_reference('b3112.ix4_nut_temperature:10:40')), _piping_reference_rc3('rc3:b3112.ix4_nut_temperature:13:4'): _piping_reference('b3112.ix4_nut_temperature:11:9'), **dict.fromkeys(_piping_reference('b3112.ix4_nut_temperature:12:20'), _piping_reference('b3112.ix4_nut_temperature:12:38')), **dict.fromkeys((_piping_reference_rc3('rc3:b3112.ix4_nut_temperature:15:21'), '8FA'), _piping_reference('b3112.ix4_nut_temperature:13:34')), **dict.fromkeys(('8MA', '8TA'), _piping_reference('b3112.ix4_nut_temperature:14:36')), **dict.fromkeys((_piping_reference_rc3('rc3:b3112.ix4_nut_temperature:17:21'), '8A', '8CA'), _piping_reference('b3112.ix4_nut_temperature:15:40'))}
L7_THRESHOLDS = dict.fromkeys(_piping_reference('b3112.ix4_nut_temperature:17:30'), _piping_reference('b3112.ix4_nut_temperature:17:48'))
NOTE9_CONDITIONS = _piping_reference('b3112.ix4_nut_temperature:18:19')

def review_a194_nut_temperature(*, grade, unit, metal_temperature=None, l7_impact_test_met=None, carbon_percent=None, note9_impact_test_met=None, grade_limits=GRADE_LIMITS, l7_thresholds=L7_THRESHOLDS, note9_conditions=NOTE9_CONDITIONS):
    """See the public API and extraction documentation."""
    grade = grade.strip().upper()
    if grade not in grade_limits or unit not in ('C', 'F'):
        raise ValueError('Select a grade listed in IX-4 Note (10) and unit C or F')
    if any((value is not None and type(value) is not bool for value in (l7_impact_test_met, note9_impact_test_met))):
        raise ValueError('Impact test evidence must be bool or None')
    lower, upper = grade_limits[grade][unit == 'F']
    temperature = _measurement(metal_temperature, _piping_reference_rc3('rc3:b3112.ix4_nut_temperature:33:50'))
    in_range = None if temperature is None else lower <= temperature <= upper
    test_required = grade in l7_thresholds and (None if temperature is None else temperature < l7_thresholds[grade][unit == 'F'])
    met = l7_impact_test_met if test_required else None
    carbon = _measurement(carbon_percent, 'carbon percent', 0, 100)
    note9_required = False
    if grade in note9_conditions:
        trigger_c, trigger_f, carbon_limit = note9_conditions[grade]
        trigger = trigger_f if unit == 'F' else trigger_c
        below_trigger = None if temperature is None else temperature < trigger
        above_carbon = None if carbon is None else carbon > Fraction(carbon_limit)
        if below_trigger is not False and above_carbon is not False:
            note9_required = None if None in (below_trigger, above_carbon) else True
    status = 'not_met' if in_range is False or met is False else 'needs_evidence' if in_range is None or (test_required and met is None) else 'met'
    return {'grade': grade, 'unit': unit, 'minimum': lower, 'maximum': upper, 'temperature_in_range': in_range, 'l7_impact_test_required': test_required, 'l7_impact_test_met': met, 'note9_impact_test_required': note9_required, 'note9_impact_test_met': note9_impact_test_met if note9_required else None, 'status': status}
