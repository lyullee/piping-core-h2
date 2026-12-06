"""Evidence review for pipeline hot taps under PL-3.8."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def review_hot_tap(*, unit: str, wall_thickness=None, hardness_bhn=None, girth_weld_clearance=None, no_practical_alternative: bool | None=None, thermal_analysis_provides_flow_and_weld_parameters: bool | None=None, internal_lining_or_coating_present: bool | None=None, upstream_of_rotating_or_reciprocating_equipment: bool | None=None, equipment_protected_by_strainer_or_filter: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if unit not in ('mm', 'in'):
        raise ValueError('unit must be mm or in')
    for value in (no_practical_alternative, thermal_analysis_provides_flow_and_weld_parameters, internal_lining_or_coating_present, upstream_of_rotating_or_reciprocating_equipment, equipment_protected_by_strainer_or_filter):
        if value is not None and type(value) is not bool:
            raise ValueError('Hot tap evidence must be bool or None')
    min_wall, clearance_limit = (Fraction(_piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:42'), _piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:46')), _piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:50')) if unit == 'mm' else (Fraction(_piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:85'), _piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:88')), _piping_reference_rc3('rc3:b3112.pl38_hot_tap:28:92'))
    wall_ok = None if wall_thickness is None else _dimension(wall_thickness, _piping_reference_rc3('rc3:b3112.pl38_hot_tap:30:35'), allow_zero=True) >= min_wall
    hardness_ok = None if hardness_bhn is None else _dimension(hardness_bhn, 'hardness BHN') <= 225
    clearance_ok = None if girth_weld_clearance is None else _dimension(girth_weld_clearance, 'girth weld clearance', allow_zero=True) > clearance_limit
    lining = internal_lining_or_coating_present
    upstream = upstream_of_rotating_or_reciprocating_equipment
    protected = equipment_protected_by_strainer_or_filter
    equipment_ok = True if upstream is False or protected is True else protected if upstream is True else None
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(field, 'PL-3.8' + paragraph, statuses[value], 157) for field, paragraph, value in (('no_practical_alternative', '', no_practical_alternative), ('thermal_analysis_provides_flow_and_weld_parameters', '', thermal_analysis_provides_flow_and_weld_parameters), ('minimum_wall_thickness', '(a)', wall_ok), ('hardness_at_most_225_bhn', '(b)', hardness_ok), ('girth_weld_clearance_above_limit', '(c)', clearance_ok), ('no_internal_lining_or_coating', '(d)', None if lining is None else not lining), ('upstream_equipment_protected_if_applicable', '(e)', equipment_ok))))
