"""Surface inspection and defect disposition under PL-3.7.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _finding(field, clause, value, page=157):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'PL-3.7.6' + clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def _stress_ratio(hoop, smys):
    return _dimension(hoop, _piping_reference_rc3('rc3:b3112.pl376_surface:16:28'), allow_zero=True) / _dimension(smys, 'SMYS')

def review_surface_inspection(*, hoop_stress, smys, prevention_during_manufacture_hauling_installation=None, coating_machine_examined=None, coating_laceration_present=None, laceration_examined_before_coating_repair=None, uncoated_pipe_present=None, uncoated_pipe_field_examined=None, harmful_defects_prevented_eliminated_or_repaired: bool | None=None, metallurgical_notches_prevented_or_eliminated: bool | None=None) -> tuple[Finding, ...]:
    if _stress_ratio(hoop_stress, smys) < Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:27:51'), _piping_reference_rc3('rc3:b3112.pl376_surface:27:54')):
        return (Finding('surface_inspection', 'PL-3.7.6', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl376_surface:28:76')),)
    checks = [_finding('prevention_during_manufacture_hauling_installation', '', prevention_during_manufacture_hauling_installation, _piping_reference_rc3('rc3:b3112.pl376_surface:31:69')), _finding('coating_machine_examined_for_harmful_damage', '(a)(1)', coating_machine_examined, _piping_reference_rc3('rc3:b3112.pl376_surface:32:100')), _finding('harmful_defects_prevented_eliminated_or_repaired', '', harmful_defects_prevented_eliminated_or_repaired, _piping_reference_rc3('rc3:b3112.pl376_surface:34:67')), _finding('metallurgical_notches_prevented_or_eliminated', '(d)(2)', metallurgical_notches_prevented_or_eliminated)]
    for applies, field, paragraph, evidence in ((coating_laceration_present, 'laceration_examined_before_coating_repair', '(a)(2)', laceration_examined_before_coating_repair), (uncoated_pipe_present, 'uncoated_pipe_field_examined', '(a)(3)', uncoated_pipe_field_examined)):
        if applies is not None and type(applies) is not bool:
            raise ValueError(f'Applicability for {field} must be bool or None')
        if applies is not False:
            checks.append(_finding(field, paragraph, evidence if applies else None, 156))
    return tuple(checks)

def dent_depth_limit_in(*, hoop_stress, smys, nps, nominal_pipe_diameter_in=None):
    """Return the PL-3.7.6(c)(3) depth limit when its stress criterion applies."""
    if _stress_ratio(hoop_stress, smys) < Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:52:51'), _piping_reference_rc3('rc3:b3112.pl376_surface:52:54')):
        return None
    if _dimension(nps, 'NPS') <= 12:
        return Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:55:24'), _piping_reference_rc3('rc3:b3112.pl376_surface:55:27'))
    if nominal_pipe_diameter_in is None:
        return None
    return _dimension(nominal_pipe_diameter_in, _piping_reference_rc3('rc3:b3112.pl376_surface:58:48')) / 50

def review_dent(*, hoop_stress, smys, nps, dent_depth_in=None, nominal_pipe_diameter_in=None, stress_concentrator_present=None, affects_weld_curvature=None, removed_by_cylindrical_cutout=None, insert_patched_or_pounded=None, depth_measured_from_original_contour: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    ratio = _stress_ratio(hoop_stress, smys)
    if ratio < Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:69:24'), _piping_reference_rc3('rc3:b3112.pl376_surface:69:27')):
        return (Finding('dent_disposition', 'PL-3.7.6(c)', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl376_surface:70:77')),)
    size = _dimension(nps, 'NPS')
    for value in (stress_concentrator_present, affects_weld_curvature, insert_patched_or_pounded):
        if value is not None and type(value) is not bool:
            raise ValueError('Dent evidence must be bool or None')
    too_deep = False
    if ratio >= Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:76:25'), _piping_reference_rc3('rc3:b3112.pl376_surface:76:28')):
        limit = dent_depth_limit_in(hoop_stress=hoop_stress, smys=smys, nps=size, nominal_pipe_diameter_in=nominal_pipe_diameter_in)
        too_deep = None if dent_depth_in is None or limit is None else _dimension(dent_depth_in, _piping_reference_rc3('rc3:b3112.pl376_surface:80:38'), allow_zero=True) > limit
    checks = [_finding('depth_measured_from_original_contour', '(c)(1)', depth_measured_from_original_contour), _finding('no_insert_patching_or_pounding', '(c)(3)', None if insert_patched_or_pounded is None else not insert_patched_or_pounded)]
    conditions = (stress_concentrator_present, affects_weld_curvature, too_deep)
    if True in conditions:
        clause = '(c)(2)' if stress_concentrator_present else '(c)(3)'
        checks.append(_finding('removed_by_cylindrical_cutout', clause, removed_by_cylindrical_cutout))
    elif None in conditions:
        checks.append(_finding('dent_removal_requirement_established', '(c)', None))
    return tuple(checks)

def grinding_wall_margin_in(*, remaining_wall_in=None, minimum_wall_in=None):
    """See the public API and extraction documentation."""
    if remaining_wall_in is None or minimum_wall_in is None:
        return None
    return _dimension(remaining_wall_in, _piping_reference_rc3('rc3:b3112.pl376_surface:98:42'), allow_zero=True) - _dimension(minimum_wall_in, _piping_reference_rc3('rc3:b3112.pl376_surface:99:42'))

def review_defect_repair(*, hoop_stress, smys, kind: str, method: str, minimum_wall_in=None, remaining_wall_in=None, defect_removed=None, smooth_contour=None, no_new_metallurgical_notch=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if kind not in ('gouge_or_groove', 'mechanical_notch', 'arc_burn') or method not in ('grinding', 'cylindrical_replacement', 'other'):
        raise ValueError('Select a supported defect and repair method')
    if _stress_ratio(hoop_stress, smys) < Fraction(_piping_reference_rc3('rc3:b3112.pl376_surface:111:51'), _piping_reference_rc3('rc3:b3112.pl376_surface:111:54')):
        return (Finding('defect_repair', 'PL-3.7.6', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl376_surface:112:71')),)
    arc = kind == 'arc_burn'
    page = 157 if arc else 156
    replacement = '(d)(3)(-b)' if arc else '(b)(3)'
    removal = _finding('harmful_defect_removed', '(d)(3)' if arc else '(b)(1)', defect_removed, page)
    if method != 'grinding':
        return (_finding('damaged_cylinder_cut_out_and_replaced', replacement, defect_removed if method == 'cylindrical_replacement' else False, page), removal)
    grinding = '(d)(3)(-a)' if arc else '(b)(2)'
    margin = grinding_wall_margin_in(remaining_wall_in=remaining_wall_in, minimum_wall_in=minimum_wall_in)
    wall_ok = None if margin is None else margin >= 0
    checks = [_finding('defect_removed', grinding, defect_removed, page), _finding('remaining_wall_at_least_code_minimum', grinding, wall_ok, page), removal]
    if arc:
        checks.append(_finding('grinding_created_no_metallurgical_notch', replacement, no_new_metallurgical_notch, page))
    else:
        checks.append(_finding('ground_to_smooth_contour', grinding, smooth_contour, page))
    return tuple(checks)
