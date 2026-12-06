"""Appendix F-1 extruded outlet contour checks in inches."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .gr52_operations import _work_control_finding
from .pl1_scope import _measurement

def review_extruded_contour(*, branch_outside_diameter_in=None, outlet_nps=None, radius_in=None, lip_height_in=None, lip_height_exception_applies=None, multiple_radii=None, arc_sectors_within_limits=None, machining_used_to_meet_limits=None, corroded_outlet_wall_in=None, corroded_outlet_inside_diameter_in=None, arc_sector_radii_in=None, arc_sector_inventory_complete=None, figure_f11_applies=None, figure_angle_deg=None, bore_taper_ratio=None, bore_taper_required=None):
    """Review the contour, including measured radii for approximately 45-degree sectors.

    For Fig. F-1-1, supply the angle in degrees and the bore taper as rise/run,
    for example Fraction(1, 3) at the printed limit.
    """
    diameter = _measurement(branch_outside_diameter_in, 'branch outside diameter', 0)
    nps = _measurement(outlet_nps, 'outlet NPS', 0)
    radius = _measurement(radius_in, _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:24:37'), 0)
    height = _measurement(lip_height_in, 'extruded lip height', 0)
    outlet_wall = _measurement(corroded_outlet_wall_in, 'corroded outlet wall', 0)
    outlet_id = _measurement(corroded_outlet_inside_diameter_in, 'corroded outlet inside diameter', 0)
    if outlet_wall == 0 or outlet_id == 0:
        raise ValueError('Corroded outlet wall and inside diameter must be positive')
    zone_height = None
    if diameter is not None and outlet_wall is not None:
        height_squared = Fraction(_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:32:34'), _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:32:38')) * diameter * outlet_wall
        with localcontext(Context(prec=34)):
            zone_height = (Decimal(height_squared.numerator) / Decimal(height_squared.denominator)).sqrt()
    for name, flag in (('lip_height_exception_applies', lip_height_exception_applies), ('machining_used_to_meet_limits', machining_used_to_meet_limits), ('arc_sector_inventory_complete', arc_sector_inventory_complete)):
        if flag is not None and type(flag) is not bool:
            raise ValueError(f'{name} must be bool or None')
    minimum = None if diameter is None else min(diameter / 20, Fraction(_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:40:72'), _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:40:75')))
    maximum = None
    if nps is not None:
        if nps < 8:
            maximum = Fraction(_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:44:31'), _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:44:34'))
        elif diameter is not None:
            maximum = diameter / 10 + Fraction(_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:46:47'), _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:46:50'))
    sector_reviews = []
    if arc_sector_radii_in is not None:
        if arc_sectors_within_limits is not None or multiple_radii is False:
            raise ValueError('Measured sectors require the multiple-radius path without a prior aggregate result')
        multiple_radii = True
        for value in arc_sector_radii_in:
            sector = _measurement(value, 'arc sector radius', 0)
            if sector is None or sector == 0:
                raise ValueError('Each arc sector radius must be positive')
            if minimum is not None and sector < minimum or (maximum is not None and sector > maximum):
                status = 'not_met'
            else:
                status = 'needs_evidence' if None in (minimum, maximum) else 'met'
            sector_reviews.append({'radius_in': sector, 'status': status})
        if any((row['status'] == 'not_met' for row in sector_reviews)):
            arc_sectors_within_limits = False
        elif sector_reviews and arc_sector_inventory_complete is True and all((row['status'] == 'met' for row in sector_reviews)):
            arc_sectors_within_limits = True
    lip_met = None if None in (radius, height) else height >= radius
    lip_applies = True if lip_met is True else None if lip_height_exception_applies is None else not lip_height_exception_applies
    checks = (('minimum_radius_met', 'F-1(a)', True, None if None in (minimum, radius) else radius >= minimum), ('maximum_radius_met', 'F-1(b)', True, None if None in (maximum, radius) else radius <= maximum), ('arc_sectors_within_limits', 'F-1(c)', multiple_radii, arc_sectors_within_limits), ('machining_avoided', 'F-1(d)', True, None if machining_used_to_meet_limits is None else not machining_used_to_meet_limits), ('lip_height_at_least_radius', 'F-1', lip_applies, lip_met))
    figure_findings = ()
    if any((value is not None for value in (figure_f11_applies, figure_angle_deg, bore_taper_ratio, bore_taper_required))):
        if bore_taper_required is not None and type(bore_taper_required) is not bool:
            raise ValueError('bore_taper_required must be bool or None')
        taper_applies = False if bore_taper_required is False else figure_f11_applies
        angle = _measurement(figure_angle_deg, 'F-1-1 angle', 0)
        taper = _measurement(bore_taper_ratio, 'F-1-1 bore taper ratio', 0)
        figure_findings = (_work_control_finding('figure_angle_limit', 'F-1-1', figure_f11_applies, None if angle is None else angle <= _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:90:70'), page=_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:90:79')), _work_control_finding('bore_taper_limit', 'F-1-1', taper_applies, None if taper is None else taper <= Fraction(_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:92:79'), _piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:92:82')), page=_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:92:91')))
    return {'minimum_radius_in': minimum, 'maximum_radius_in': maximum, 'reinforcement_zone_height_in': zone_height, 'reinforcement_zone_half_width_in': outlet_id, 'arc_sector_reviews': tuple(sector_reviews), 'findings': tuple((_work_control_finding(field, clause, applies, value, page=_piping_reference_rc3('rc3:b3112.app_f_extruded_geometry:99:84')) for field, clause, applies, value in checks)) + figure_findings}
