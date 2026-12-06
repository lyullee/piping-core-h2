"""Surface cleaning and weld preparation evidence under GR-3.4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from .gr32_qualification import QualificationCheck, _boolean_evidence
from enum import Enum
from .pl25_thermal import _exact
from fractions import Fraction
from .gr52_operations import _work_control_finding

def review_weld_construction_basis(*, temperature_unit, minimum_local_surface_temperature=None, measured_in_required_zone=None, qualified_procedure_used=None, qualified_personnel_used=None, unique_personnel_identification_assigned=None, pressure_containing=None, design_specifies_other_traceability=None, traceability_per_design=None, weld_marked=None, identification_records_filed=None, wind_and_moisture_protection=None, preheat_requirements_met=None, pwht_requirements_met=None, peening_used=None, valve_end_welding_or_related_heat_treatment=None, valve_seat_tightness_preserved=None, oxyacetylene_cutting=None, carbon_steel=None):
    """Review one weld against GR-3.4(b)–(i), using the printed temperature units."""
    limits = _piping_reference('b3112.gr34_weld_construction:23:13')
    if temperature_unit not in limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:27:25'))
    for flag in (design_specifies_other_traceability, weld_marked, identification_records_filed, peening_used, measured_in_required_zone):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Weld evidence must be bool or None')
    trace = (weld_marked, identification_records_filed)
    trace_ok = True if True in trace else None if None in trace else False
    if design_specifies_other_traceability is True:
        trace_ok = traceability_per_design
    elif design_specifies_other_traceability is None:
        trace_ok = None
    actual = None if minimum_local_surface_temperature is None else _exact(minimum_local_surface_temperature)
    checks = (('qualified_procedure_used', '(b)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:40:44'), True, qualified_procedure_used), ('qualified_personnel_used', '(b)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:41:44'), True, qualified_personnel_used), ('unique_personnel_identification_assigned', '(c)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:42:60'), True, unique_personnel_identification_assigned), ('pressure_weld_traceable', '(c)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:43:43'), pressure_containing, trace_ok), ('temperature_measured_in_required_zone', '(d)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:44:57'), True, measured_in_required_zone), ('minimum_surface_temperature_met', '(d)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:45:51'), True, None if actual is None or measured_in_required_zone is not True else actual >= limits[temperature_unit]), ('wind_and_moisture_protection', '(d)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:47:48'), True, wind_and_moisture_protection), ('preheat_requirements_met', '(e)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:48:44'), True, preheat_requirements_met), ('pwht_requirements_met', '(f)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:49:41'), True, pwht_requirements_met), ('peening_excluded', '(g)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:50:36'), True, None if peening_used is None else not peening_used), ('valve_seat_tightness_preserved', '(h)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:51:50'), valve_end_welding_or_related_heat_treatment, valve_seat_tightness_preserved), ('oxyacetylene_cutting_limited_to_carbon_steel', '(i)', _piping_reference_rc3('rc3:b3112.gr34_weld_construction:53:64'), oxyacetylene_cutting, carbon_steel))
    return tuple((_work_control_finding(field, 'GR-3.4' + item, applies, value, page=page) for field, item, page, applies, value in checks))

@owned_record
@dataclass(frozen=True)
class CircumferentialWeldReview:
    checks: tuple[QualificationCheck, ...]
    wall_in: Fraction | None
    maximum_autogenous_wall_in: Fraction
    thin_wall_rule_applies: bool | None

def review_circumferential_weld(**evidence):
    """See the public API and extraction documentation."""
    return evaluate_circumferential_weld(**evidence).checks

def evaluate_circumferential_weld(*, wall_in=None, filler_used=None, root_autogenous=None, root_process=None, complete_penetration=None, suitable_groove=None, deposits_cleaned=None, cleaning_suitable_for_materials=None, cleaning_nondetrimental=None, completed_with_filler=None):
    """See the public API and extraction documentation."""
    _boolean_evidence(filler_used=filler_used, root_autogenous=root_autogenous, complete_penetration=complete_penetration, suitable_groove=suitable_groove, deposits_cleaned=deposits_cleaned, cleaning_suitable_for_materials=cleaning_suitable_for_materials, cleaning_nondetrimental=cleaning_nondetrimental, completed_with_filler=completed_with_filler)
    if root_process is not None and type(root_process) is not str:
        raise ValueError('Root process requires native text or None')
    if isinstance(wall_in, Enum):
        raise ValueError('Wall thickness requires a native exact number')
    wall = None if wall_in is None else _exact(wall_in)
    if wall is not None and wall <= 0:
        raise ValueError('Wall thickness must be positive')
    for flag in (filler_used, root_autogenous):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Filler and autogenous evidence must be bool or None')
    clause = 'GR-3.4.4'
    checks = _geometry_checks(clause + '(b)', {'deposits_cleaned': deposits_cleaned})
    checks += _geometry_checks(clause + '(c)', {'cleaning_suitable_for_materials': cleaning_suitable_for_materials, 'cleaning_nondetrimental': cleaning_nondetrimental})
    process_met = None if root_process is None else root_process in {'GTAW', 'PAW'}
    maximum = Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:99:23'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:99:27'))
    thin = None if wall is None else wall <= maximum
    if wall is None:
        checks += _geometry_checks(clause + '(e)', {'wall_thickness_established': None})
    if thin:
        checks += _geometry_checks(clause + '(e)', {'autogenous_process_permitted': process_met, 'no_filler_used': None if filler_used is None else not filler_used})
    if filler_used is True:
        checks += _geometry_checks(clause + '(a)', {'complete_penetration': complete_penetration, 'suitable_groove': suitable_groove})
    if not thin and root_autogenous is True:
        checks += _geometry_checks(clause + '(d)', {'autogenous_root_process_permitted': process_met, 'completed_with_filler': completed_with_filler})
    return CircumferentialWeldReview(checks, wall, maximum, thin)

def review_weld_reinforcement(source, *, unit_system, thinner_wall, height=None, design_maximum_height=None, merges_smoothly=None, flush_with_outer_surfaces=None, surface_suitable_for_examination=None, undercut=None, undercut_preserves_minimum_wall=None, adjacent_surface_heights=None, plane_surface_heights=None, expected_plane_ids=None, butt_groove_weld=None, butt_groove_reinforcement_flush=None, fillet_or_nonbutt_groove_weld=None, height_measured_from_theoretical_throat=None, single_groove_butt_weld=None):
    """See the public API and extraction documentation."""
    from .gr362_thickness import weld_reinforcement_limit
    table_limit, row = weld_reinforcement_limit(source, thinner_wall=thinner_wall, unit_system=unit_system)
    measured, override, cut = (None if value is None else _exact(value) for value in (height, design_maximum_height, undercut))

    def plane_height(readings):
        first, second = (None if value is None else _exact(value) for value in readings)
        if any((value is not None and value < 0 for value in (first, second))):
            raise ValueError('Adjacent surface readings must be nonnegative')
        return None if first is None or second is None else min(first, second)
    if adjacent_surface_heights is not None:
        if height is not None:
            raise ValueError('Supply either a resolved height or two adjacent surface readings')
        measured = plane_height(adjacent_surface_heights)
    if any((value is not None and value < 0 for value in (measured, override, cut))):
        raise ValueError('Weld heights and undercut must be nonnegative')
    limit = table_limit if override is None else override
    plane_results = None
    height_met = None if measured is None else measured <= limit
    if expected_plane_ids is not None and plane_surface_heights is None:
        raise ValueError('Expected plane IDs require multiple-plane input')
    if plane_surface_heights is not None:
        if height is not None or adjacent_surface_heights is not None:
            raise ValueError('Supply either multiple planes or a single-plane measurement')
        plane_results = {}
        plane_ids = tuple(plane_surface_heights) if expected_plane_ids is None else tuple(expected_plane_ids)
        if expected_plane_ids is not None:
            if isinstance(expected_plane_ids, (str, bytes)) or not plane_ids or len(set(plane_ids)) != len(plane_ids):
                raise ValueError('Expected plane IDs must be a nonempty sequence of distinct IDs')
            if set(plane_surface_heights) - set(plane_ids):
                raise ValueError('Readings include planes outside the expected inventory')
        for name in plane_ids:
            readings = plane_surface_heights.get(name)
            value = None if readings is None else plane_height(readings)
            plane_results[name] = {'measured_height': value, 'height_within_limit': None if value is None else value <= limit}
        outcomes = [row['height_within_limit'] for row in plane_results.values()]
        height_met = False if False in outcomes else None if not outcomes or None in outcomes else True
        measured = max((row['measured_height'] for row in plane_results.values() if row['measured_height'] is not None), default=None)
    cut_limit = 1 if unit_system == 'SI' else Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:177:55'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:177:58'))
    checks = _geometry_checks('GR-3.4.6', {'height_within_limit': height_met, 'merges_smoothly': merges_smoothly})
    checks += _geometry_checks('GR-3.4.6(a)', {'flush_with_outer_surfaces': flush_with_outer_surfaces})
    if butt_groove_weld is not None and type(butt_groove_weld) is not bool:
        raise ValueError('Butt groove weld applicability must be bool or None')
    if single_groove_butt_weld is not None and type(single_groove_butt_weld) is not bool:
        raise ValueError('Single-groove butt weld applicability must be bool or None')
    if single_groove_butt_weld is not None and butt_groove_weld is False:
        raise ValueError('Single-groove evidence requires a butt groove weld')
    if single_groove_butt_weld is True:
        butt_groove_weld = True
    if butt_groove_weld is not False:
        checks += _geometry_checks(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:192:35'), {'butt_groove_reinforcement_flush': butt_groove_reinforcement_flush if butt_groove_weld is True else None})
    if fillet_or_nonbutt_groove_weld is not None and type(fillet_or_nonbutt_groove_weld) is not bool:
        raise ValueError('Fillet or nonbutt groove weld applicability must be bool or None')
    if fillet_or_nonbutt_groove_weld is True and (butt_groove_weld is True or single_groove_butt_weld is not None):
        raise ValueError('Select one weld geometry')
    if fillet_or_nonbutt_groove_weld is True:
        checks += _geometry_checks(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:204:35'), {'height_measured_from_theoretical_throat': height_measured_from_theoretical_throat})
    checks += _geometry_checks('GR-3.4.6(b)(1)', {'surface_suitable_for_examination': surface_suitable_for_examination})
    checks += _geometry_checks('GR-3.4.6(b)(2)', {'undercut_within_depth_limit': None if cut is None else cut <= cut_limit, 'undercut_preserves_minimum_wall': undercut_preserves_minimum_wall})
    return {'checks': checks, 'maximum_height': limit, 'table_row': row, 'measured_height': measured, 'internal_protrusion_applicable': False if fillet_or_nonbutt_groove_weld is True else single_groove_butt_weld, 'undercut_depth': {'measured': cut, 'maximum': cut_limit, 'unit': 'mm' if unit_system == 'SI' else 'in'}, **({'plane_results': plane_results} if plane_results is not None else {})}

def review_branch_attachment_weld(*, unit, branch_wall, connection='direct', cover_throat=None, complete_penetration=None, attachment_location_met=None, ip342_calculation_met=None, pad_present=None, pad_wall=None, pad_cover_throat=None, pad_outer_throat=None, pad_complete_penetration=None, pad_fit_met=None, side_vent_met=None, branch_weld_examined_and_repaired_before_pad=None, multipiece_pad=None, piece_joints_equivalent_strength=None, each_piece_vented=None, vents_plugged=None, plugs_cannot_sustain_crevice_pressure=None, formula=None):
    """Review GR-3.4.9 attachment and reinforcement weld evidence."""
    cap = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:231:26')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:231:45'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:231:48'))}
    branch_factor, pad_factor = (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:232:41'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:232:44')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:232:58'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:232:61')))
    if formula is not None:
        cap = {label: Fraction(value) for label, value in formula['cover_throat_caps'].items()}
        branch_factor = Fraction(formula['branch_wall_multiplier'])
        pad_factor = Fraction(formula['pad_wall_multiplier'])
    if unit not in cap or connection not in {'direct', 'extruded'}:
        raise ValueError('Unknown unit or branch connection')
    for flag in (pad_present, multipiece_pad, vents_plugged):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Pad applicability flags must be bool or None')
    wall = _exact(branch_wall)
    if wall <= 0:
        raise ValueError('Branch wall must be positive')
    tc = min(branch_factor * wall, cap[unit])

    def throat_met(value, minimum):
        measured = None if value is None else _exact(value)
        if measured is not None and measured < 0:
            raise ValueError('Throat must be nonnegative')
        return None if measured is None or minimum is None else measured >= minimum
    clause = 'GR-3.4.9'
    checks = _geometry_checks(clause + '(b)', {'attachment_location_met': attachment_location_met, 'ip342_calculation_met': ip342_calculation_met})
    advisory = ()
    minimum_pad_outer_throat = None
    if connection == 'direct':
        checks += _geometry_checks(clause + '(d)', {'complete_penetration': complete_penetration, 'cover_throat_met': throat_met(cover_throat, tc)})
    else:
        advisory = _geometry_checks(clause + '(d)', {'extruded_outlet_complete_penetration': complete_penetration})
    if pad_present is None:
        checks += _geometry_checks(clause + '(e)', {'pad_present': None})
    elif pad_present:
        pad = None if pad_wall is None else _exact(pad_wall)
        if pad is not None and pad <= 0:
            raise ValueError('Pad wall must be positive')
        checks += _geometry_checks(clause + '(e)', {'pad_complete_penetration': pad_complete_penetration, 'pad_cover_throat_met': throat_met(pad_cover_throat, tc)})
        minimum_pad_outer_throat = None if pad is None else pad * pad_factor
        checks += _geometry_checks(clause + '(f)', {'pad_outer_throat_met': throat_met(pad_outer_throat, minimum_pad_outer_throat)})
        checks += _geometry_checks(clause + '(g)', {'pad_fit_met': pad_fit_met, 'side_vent_met': side_vent_met})
        checks += _geometry_checks(clause + '(h)', {'branch_weld_examined_and_repaired_before_pad': branch_weld_examined_and_repaired_before_pad})
        if multipiece_pad is None:
            checks += _geometry_checks(clause + '(g)', {'multipiece_pad': None})
        elif multipiece_pad:
            checks += _geometry_checks(clause + '(g)', {'piece_joints_equivalent_strength': piece_joints_equivalent_strength, 'each_piece_vented': each_piece_vented})
        if vents_plugged is None:
            checks += _geometry_checks(clause + '(g)', {'vents_plugged': None})
        elif vents_plugged:
            checks += _geometry_checks(clause + '(g)', {'plugs_cannot_sustain_crevice_pressure': plugs_cannot_sustain_crevice_pressure})
    return {'checks': checks, 'advisory_checks': advisory, 'tc': tc, 'unit': unit, 'minimum_pad_outer_throat': minimum_pad_outer_throat}

def review_mitered_joint(*, liquid_hydrogen_service, lifetime_cycles=None, stress_analysis_performed=None, safety_committee_approved=None, full_penetration=None):
    """Review the GR-3.4.10 liquid-hydrogen route."""
    if type(liquid_hydrogen_service) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:302:25'))
    if lifetime_cycles is not None and (type(lifetime_cycles) is not int or lifetime_cycles < 0):
        raise ValueError('Lifetime cycles must be a nonnegative integer')
    if not liquid_hydrogen_service:
        return {'route_applies': False, 'checks': (), 'advisory_checks': ()}
    maximum_lifetime_cycles = 7000
    checks = _geometry_checks('GR-3.4.10(b)', {'stress_analysis_performed': stress_analysis_performed, 'safety_committee_approved': safety_committee_approved})
    checks += _geometry_checks('GR-3.4.10(c)', {'lifetime_cycles_within_limit': None if lifetime_cycles is None else lifetime_cycles <= maximum_lifetime_cycles})
    return {'route_applies': True, 'checks': checks, 'cycle_limit': {'lifetime_cycles': lifetime_cycles, 'maximum_lifetime_cycles': maximum_lifetime_cycles}, 'advisory_checks': _geometry_checks('GR-3.4.10(a)', {'full_penetration': full_penetration})}

def review_attachment_weld(**evidence):
    """Return the GR-3.4.12 attachment checks."""
    return evaluate_attachment_weld(**evidence)['checks']

def evaluate_attachment_weld(*, route, weld_type=None, removed_before_operating_conditions=None, examination_method=None, examination_met=None, procedure_qualified=None, personnel_qualified=None, wps_describes_equipment_materials_and_techniques=None, unit=None, material_thickness=None, manufacturer_power_limits_met=None):
    """Review structural or capacitor-discharge attachments under GR-3.4.12."""
    clause = 'GR-3.4.12'
    if route == 'structural':
        return {'checks': _geometry_checks(clause, {'weld_type_permitted': None if weld_type is None else weld_type in {'complete_penetration', 'partial_penetration', 'fillet'}})}
    if route == 'temporary_capacitor_discharge':
        return {'checks': _geometry_checks(clause, {'removed_before_operating_conditions': removed_before_operating_conditions, 'examination_method_permitted': None if examination_method is None else examination_method in {'visual', 'MT', 'PT'}, 'examination_met': examination_met, 'procedure_qualified': procedure_qualified, 'personnel_qualified': personnel_qualified})}
    if route != 'permanent_nonstructural_capacitor_discharge':
        raise ValueError('Unknown attachment weld route')
    limits = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:346:29'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:346:33')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:346:53'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:346:56'))}
    if unit not in limits:
        raise ValueError('unit must be mm or in')
    thickness = None if material_thickness is None else _exact(material_thickness)
    if thickness is not None and thickness <= 0:
        raise ValueError('Material thickness must be positive')
    minimum = limits[unit]
    checks = (*_geometry_checks(clause + '(a)', {'wps_describes_equipment_materials_and_techniques': wps_describes_equipment_materials_and_techniques, 'procedure_qualified': procedure_qualified}), *_geometry_checks(clause + '(b)', {'minimum_thickness_met': None if thickness is None else thickness >= minimum}), *_geometry_checks(clause + '(c)', {'manufacturer_power_limits_met': manufacturer_power_limits_met}))
    return {'checks': checks, 'attachment_thickness': {'measured': thickness, 'minimum': minimum, 'unit': unit}}

def review_pipe_support_fabrication(*, standard_support=None, mss_sp58_met=None, fabrication_part_requirements_met=None, attachment_part_requirements_met=None, specified_wps_pqr_qualified=None, personnel_qualified=None, examination_gr4_met=None, examination_part_requirements_met=None):
    """Review the fabrication, attachment, and examination evidence under GR-3.4.13."""
    if standard_support is not None and type(standard_support) is not bool:
        raise ValueError('standard_support must be bool or None')
    clause = 'GR-3.4.13'
    checks = _geometry_checks(clause + '(a)', {'fabrication_part_requirements_met': fabrication_part_requirements_met})
    if standard_support is None:
        checks += _geometry_checks(clause + '(a)', {'standard_support_established': None})
    elif standard_support:
        checks += _geometry_checks(clause + '(a)', {'mss_sp58_met': mss_sp58_met})
    checks += _geometry_checks(clause + '(b)', {'attachment_part_requirements_met': attachment_part_requirements_met})
    checks += _geometry_checks(clause + '(c)', {'specified_wps_pqr_qualified': specified_wps_pqr_qualified, 'personnel_qualified': personnel_qualified})
    checks += _geometry_checks(clause + '(d)', {'examination_gr4_met': examination_gr4_met, 'examination_part_requirements_met': examination_part_requirements_met})
    return checks

def review_lap_construction(*, construction=None):
    """See the public API and extraction documentation."""
    return _geometry_checks('GR-3.4.11', {'lap_forged': None if construction is None else construction == 'forged'})

def slip_on_flange_weld_detail(*, unit, arrangement, figure_wall_t, toe_to_flange_face=None, face_free_of_buildup_and_undercut=None, back_weld_x_min=None, horizontal_leg=None, vertical_leg=None, formula=None):
    """See the public API and extraction documentation."""
    limits = {'mm': (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:30')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:43'))), 'in': (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:64'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:67')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:80'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:400:83')))}
    if unit not in limits or arrangement not in {'front_and_back', 'face_and_back'}:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:402:25'))
    wall = _exact(figure_wall_t)
    toe = None if toe_to_flange_face is None else _exact(toe_to_flange_face)
    if wall <= 0 or (toe is not None and toe < 0):
        raise ValueError('Wall must be positive and toe distance nonnegative')
    cap, recommended_toe = limits[unit]
    if formula is not None:
        cap = Fraction(formula['front_or_face_dimension_cap'][unit])
        recommended_toe = Fraction(formula['recommended_toe_distance'][unit])
    clause = 'GR-3.4.7'
    checks = advisory = ()
    if arrangement == 'front_and_back':
        advisory = _geometry_checks(clause, {'toe_distance_meets_recommendation': None if toe is None else toe >= recommended_toe})
    else:
        checks = _geometry_checks(clause, {'face_free_of_buildup_and_undercut': face_free_of_buildup_and_undercut})
    minimum, horizontal, vertical = (None if value is None else _exact(value) for value in (back_weld_x_min, horizontal_leg, vertical_leg))
    if minimum is not None and minimum <= 0 or any((value is not None and value < 0 for value in (horizontal, vertical))):
        raise ValueError('Back-weld minimum must be positive and measured legs nonnegative')
    back_weld_checks = _geometry_checks(clause, {'horizontal_leg_meets_x_min': None if minimum is None or horizontal is None else horizontal >= minimum, 'vertical_leg_meets_x_min': None if minimum is None or vertical is None else vertical >= minimum})
    return {'front_or_face_detail_dimension': min(wall, cap), 'unit': unit, 'recommended_toe_distance': recommended_toe if advisory else None, 'checks': checks, 'advisory_checks': advisory, 'back_weld_x_min': minimum, 'back_weld_checks': back_weld_checks}

def socket_weld_fit_up(*, unit, nominal_pipe_wall, weld_dimension=None, preweld_gap=None, weld_legs=None, formula=None):
    """Review a resolved dimension or a (horizontal, vertical) pair against Figure GR-3.4.7-3."""
    limits = {'mm': (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:30')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:43'))), 'in': (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:64'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:67')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:80'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:440:83')))}
    if unit not in limits:
        raise ValueError('unit must be mm or in')
    wall = _exact(nominal_pipe_wall)
    dimension, gap = (None if value is None else _exact(value) for value in (weld_dimension, preweld_gap))
    if wall <= 0 or any((value is not None and value < 0 for value in (dimension, gap))):
        raise ValueError('Wall must be positive and measurements nonnegative')
    floor, target_gap = limits[unit]
    multiplier = Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:448:26'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:448:29'))
    if formula is not None:
        floor = Fraction(formula['weld_dimension_floor'][unit])
        target_gap = Fraction(formula['approximate_preweld_gap'][unit])
        multiplier = Fraction(formula['wall_multiplier'])
    minimum = max(multiplier * wall, floor)
    result = {'minimum_weld_dimension': minimum, 'weld_dimension_meets_minimum': None if dimension is None else dimension >= minimum, 'approximate_preweld_gap': target_gap, 'preweld_gap_deviation': None if gap is None else gap - target_gap, 'unit': unit}
    if weld_legs is not None:
        if weld_dimension is not None:
            raise ValueError('Supply either a resolved dimension or the two weld legs')
        horizontal, vertical = (None if value is None else _exact(value) for value in weld_legs)
        if any((value is not None and value < 0 for value in (horizontal, vertical))):
            raise ValueError('Measured weld legs must be nonnegative')
        leg_results = {'horizontal': None if horizontal is None else horizontal >= minimum, 'vertical': None if vertical is None else vertical >= minimum}
        outcomes = leg_results.values()
        result['weld_dimension_meets_minimum'] = False if False in outcomes else None if None in outcomes else True
        result['weld_leg_results'] = leg_results
    return result

def fillet_theoretical_throat(*, first_leg, second_leg):
    """See the public API and extraction documentation."""
    from decimal import Context, Decimal, localcontext
    first, second = map(_exact, (first_leg, second_leg))
    if min(first, second) <= 0:
        raise ValueError('Fillet legs must be positive')
    squared = (first * second) ** 2 / (first ** 2 + second ** 2)
    from .interval import Interval
    context = Context(prec=34)
    for precision in _piping_reference('b3112.gr34_weld_construction:480:21'):
        bounds = Interval.rational(squared, precision=precision).sqrt()
        lower, upper = (context.create_decimal(bounds.lower), context.create_decimal(bounds.upper))
        if lower == upper:
            return lower
    raise ArithmeticError('Fillet throat rounding is unresolved; retain exact leg geometry for review')

def review_fillet_socket_weld(*, kind, size_measured_per_figure=None, socket_minimum_dimensions_met=None):
    """See the public API and extraction documentation."""
    if kind not in {'fillet', 'double_welded_slip_on_flange', 'other_socket'}:
        raise ValueError('Unknown fillet or socket weld kind')
    checks = _geometry_checks('GR-3.4.7', {'size_measured_per_figure': size_measured_per_figure})
    if kind == 'other_socket':
        checks += _geometry_checks('GR-3.4.7', {'socket_minimum_dimensions_met': socket_minimum_dimensions_met})
    return checks

def review_threaded_seal_weld(*, all_exposed_threads_covered=None, liquid_hydrogen_service=None):
    """See the public API and extraction documentation."""
    if liquid_hydrogen_service is not None and type(liquid_hydrogen_service) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:505:25'))
    return _geometry_checks('GR-3.4.8', {'all_exposed_threads_covered': all_exposed_threads_covered, 'service_permits_threaded_seal_weld': None if liquid_hydrogen_service is None else not liquid_hydrogen_service})

def review_weld_surface_finish(*, grinding_performed=None, weld_thickness_after_grinding=None, minimum_weld_thickness=None, base_thickness_after_grinding=None, minimum_base_thickness=None, root_concavity_present=None, single_welded_circumferential_butt=None, weld_thickness_at_concavity=None, thinner_member_thickness=None, smooth_contour_without_sharp_edges=None, root_radiographed=None, gradual_density_change=None, surface_suitable_for_examination=None, interpretation_in_question=None, actual_surface_compared=None):
    """See the public API and extraction documentation."""
    flags = (grinding_performed, root_concavity_present, single_welded_circumferential_butt, root_radiographed, interpretation_in_question)
    if any((flag is not None and type(flag) is not bool for flag in flags)):
        raise ValueError('Applicability flags must be bool or None')

    def thickness_met(measured, reference):
        actual, limit = (None if value is None else _exact(value) for value in (measured, reference))
        if actual is not None and actual < 0 or (limit is not None and limit <= 0):
            raise ValueError('Measured thickness must be nonnegative and reference thickness positive')
        return None if actual is None or limit is None else actual >= limit
    grinding_clause = 'GR-3.4.6(b)(3)'
    root_clause = 'GR-3.4.6(c)'
    surface_evidence = {'surface_suitable_for_examination': surface_suitable_for_examination}
    if interpretation_in_question is not False:
        surface_evidence['actual_surface_compared'] = actual_surface_compared if interpretation_in_question is True else None
    checks = _geometry_checks('GR-3.4.6(b)(1)', surface_evidence)
    if grinding_performed is None:
        checks += _geometry_checks(grinding_clause, {'grinding_performed': None})
    elif grinding_performed:
        checks += _geometry_checks(grinding_clause, {'remaining_weld_thickness_met': thickness_met(weld_thickness_after_grinding, minimum_weld_thickness), 'remaining_base_thickness_met': thickness_met(base_thickness_after_grinding, minimum_base_thickness)})
    if root_concavity_present is None:
        checks += _geometry_checks(root_clause, {'root_concavity_present': None})
    elif root_concavity_present:
        checks += _geometry_checks(root_clause, {'concavity_within_single_welded_butt_scope': single_welded_circumferential_butt})
        if single_welded_circumferential_butt:
            checks += _geometry_checks(root_clause, {'remaining_weld_thickness_at_concavity_met': thickness_met(weld_thickness_at_concavity, thinner_member_thickness), 'smooth_contour_without_sharp_edges': smooth_contour_without_sharp_edges})
    if single_welded_circumferential_butt and root_radiographed is not False:
        checks += _geometry_checks(root_clause, {'root_radiographed': None} if root_radiographed is None else {'gradual_density_change': gradual_density_change})
    return checks

def review_weld_end_transition(*, transition_angle_degrees=None, fits_figure_envelope=None, maximum_slope_intersects_surface=None, specified_slope_or_alternate_radius_used=None, reinforcement_outside_envelope=None, outside_reinforcement_permitted_by_table=None):
    """See the public API and extraction documentation."""
    angle = None if transition_angle_degrees is None else _exact(transition_angle_degrees)
    if angle is not None and angle < 0:
        raise ValueError('Transition angle must be nonnegative')
    if maximum_slope_intersects_surface is not None and type(maximum_slope_intersects_surface) is not bool:
        raise ValueError('Surface intersection evidence must be bool or None')
    checks = _geometry_checks('GR-3.4.5(a)', {'fits_figure_envelope': fits_figure_envelope, 'angle_within_limit': None if angle is None else angle <= _piping_reference_rc3('rc3:b3112.gr34_weld_construction:580:66')})
    if maximum_slope_intersects_surface is not True:
        checks += _geometry_checks('Fig. GR-3.4.5-1 Note (1)', {'specified_slope_or_alternate_radius_used': specified_slope_or_alternate_radius_used if maximum_slope_intersects_surface is False else None})
    if reinforcement_outside_envelope is not None and type(reinforcement_outside_envelope) is not bool:
        raise ValueError('Outside reinforcement applicability must be bool or None')
    if reinforcement_outside_envelope is not False:
        checks += _geometry_checks('Fig. GR-3.4.5-1 Note (3)', {'outside_reinforcement_permitted_by_table': outside_reinforcement_permitted_by_table if reinforcement_outside_envelope is True else None})
    return checks

def weld_end_envelope_limits(*, unit, order_basis, nominal_wall=None, minimum_ordered_wall=None, schedule_12_5_percent_undertolerance=False, component_end_minimum_walls=None, actual_end_wall=None, formula=None):
    """Calculate the wall limits from Figure GR-3.4.5-1 Notes (4) and (5)."""
    additions = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:603:32')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:603:51'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:603:54'))}
    factors = {'minimum': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:604:35'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:604:39')), 'nominal': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:604:64'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:604:68'))}
    schedule_factor = Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:605:31'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:605:34'))
    if formula is not None:
        additions = {unit: Fraction(value) for unit, value in formula['wall_additions'].items()}
        factors = {basis: Fraction(value) for basis, value in formula['order_multipliers'].items()}
        schedule_factor = Fraction(formula['schedule_minimum_multiplier'])
    if unit not in additions or order_basis not in {'minimum', 'nominal'}:
        raise ValueError('Specify mm or in and minimum or nominal order basis')
    if type(schedule_12_5_percent_undertolerance) is not bool:
        raise ValueError('Schedule applicability must be bool')
    components = () if component_end_minimum_walls is None else tuple(component_end_minimum_walls)
    if component_end_minimum_walls is not None and len(components) != 2:
        raise ValueError('Provide both minimum component end walls')
    if sum((minimum_ordered_wall is not None, schedule_12_5_percent_undertolerance, bool(components))) != 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:618:25'))
    nominal, ordered, actual = (None if value is None else _exact(value) for value in (nominal_wall, minimum_ordered_wall, actual_end_wall))
    component_walls = tuple(map(_exact, components))
    if any((value is not None and value <= 0 for value in (nominal, ordered, actual, *component_walls))):
        raise ValueError('Wall thicknesses must be positive')
    if nominal is None and (order_basis == 'nominal' or schedule_12_5_percent_undertolerance):
        raise ValueError('Nominal wall is required')
    if component_walls:
        minimum = min(component_walls)
    elif schedule_12_5_percent_undertolerance:
        minimum = schedule_factor * nominal
    else:
        minimum = ordered
    scaled = factors[order_basis] * (minimum if order_basis == 'minimum' else nominal)
    maximum = max(minimum + additions[unit], scaled)
    return {'minimum_wall': minimum, 'maximum_end_wall': maximum, 'unit': unit, 'actual_within_wall_limits': None if actual is None else minimum <= actual <= maximum}

def review_weld_strength_transition(*, pipe_smys=None, mating_smys=None, deposited_yield_strength=None, design_transition_wall=None, reference_wall=None, mating_wall=None, higher_strength_pipe_to_welding_neck_flange=False, component_thickness_condition_met=None, welding_per_wps=None, sharp_notches_avoided=None):
    """See the public API and extraction documentation."""
    if type(higher_strength_pipe_to_welding_neck_flange) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:650:25'))
    pipe, mating, deposited, design, reference, flange_wall = (None if value is None else _exact(value) for value in (pipe_smys, mating_smys, deposited_yield_strength, design_transition_wall, reference_wall, mating_wall))
    if any((value is not None and value <= 0 for value in (pipe, mating, deposited, design, reference, flange_wall))):
        raise ValueError('Strengths and thicknesses must be positive')
    unequal = None if pipe is None or mating is None else pipe != mating
    checks = _geometry_checks('GR-3.4.5(c)(2)', {'sharp_notches_avoided': sharp_notches_avoided})
    checks += _geometry_checks('GR-3.4.5(c)(4)', {'design_transition_wall_within_limit': None if design is None or reference is None else _piping_reference_rc3('rc3:b3112.gr34_weld_construction:662:13') * design <= _piping_reference_rc3('rc3:b3112.gr34_weld_construction:662:27') * reference})
    if unequal is None:
        checks += _geometry_checks('GR-3.4.5(c)(1)', {'relative_strength_established': None})
    elif unequal:
        checks += _geometry_checks('GR-3.4.5(c)(1)', {'deposited_yield_strength_sufficient': None if deposited is None else deposited >= max(pipe, mating)})
    if higher_strength_pipe_to_welding_neck_flange:
        checks += _geometry_checks('GR-3.4.5(b)(2)', {'component_thickness_condition_met': component_thickness_condition_met})
        checks += _geometry_checks('GR-3.4.5(b)(4)', {'welding_per_wps': welding_per_wps})
        if unequal:
            checks += _geometry_checks('GR-3.4.5(b)(3)', {'design_transition_wall_meets_strength_ratio': None if design is None or flange_wall is None else design * mating >= flange_wall * pipe})
    return {'checks': checks, 'minimum_slope_exemption_applies': None if unequal is None else not unequal}

@owned_record
@dataclass(frozen=True)
class WeldDiameterTransitionReview:
    checks: tuple[QualificationCheck, ...]
    interior_rule: str | None
    nominal_wall_difference_limit: Fraction | None
    unit: str

def review_weld_diameter_transition(**evidence):
    """Return the unequal-diameter geometry checks."""
    return evaluate_weld_diameter_transition(**evidence).checks

def evaluate_weld_diameter_transition(*, part, unit, unequal_inside, unequal_outside, hoop_stress_fraction=None, nominal_wall_difference=None, internal_offset=None, inside_access=None, joint_design_meets_wps=None, inside_taper_cut=None, inside_taper_angle=None, external_offset=None, thinner_wall=None, weld_rise_angle=None, both_bevel_edges_fused=None, excess_offset_tapered_per_figure=None, outside_transition_within_envelope=None, inside_transition_machined_per_figure=None, internal_weld_buildup_used=None):
    """See the public API and extraction documentation."""
    if type(part) is not str or type(unit) is not str or part not in {'IP', 'PL'} or (unit not in {'mm', 'in'}):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:707:25'))
    if type(unequal_inside) is not bool or type(unequal_outside) is not bool:
        raise ValueError('Unequal-diameter flags must be bool')
    _boolean_evidence(inside_access=inside_access, joint_design_meets_wps=joint_design_meets_wps, inside_taper_cut=inside_taper_cut, both_bevel_edges_fused=both_bevel_edges_fused, excess_offset_tapered_per_figure=excess_offset_tapered_per_figure, outside_transition_within_envelope=outside_transition_within_envelope, inside_transition_machined_per_figure=inside_transition_machined_per_figure, internal_weld_buildup_used=internal_weld_buildup_used)
    if any((isinstance(value, Enum) for value in (hoop_stress_fraction, nominal_wall_difference, internal_offset, inside_taper_angle, external_offset, thinner_wall, weld_rise_angle))):
        raise ValueError('Transition quantities require native exact numbers')
    ratio, difference, inside, taper, outside, thinner, rise = (None if value is None else _exact(value) for value in (hoop_stress_fraction, nominal_wall_difference, internal_offset, inside_taper_angle, external_offset, thinner_wall, weld_rise_angle))
    if any((value is not None and value < 0 for value in (ratio, difference, inside, taper, outside, rise))):
        raise ValueError('Stresses, offsets, differences and angles must be nonnegative')
    if thinner is not None and thinner <= 0:
        raise ValueError('Thinner wall must be positive')
    if inside_access is not None and type(inside_access) is not bool:
        raise ValueError('inside_access must be bool or None')
    if internal_weld_buildup_used is not None and type(internal_weld_buildup_used) is not bool:
        raise ValueError('internal_weld_buildup_used must be bool or None')
    checks = ()
    interior_rule = None
    limit = None
    if unequal_inside:
        low_limit, high_limit = (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:737:43'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:737:47')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:737:60'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:737:64'))) if unit == 'mm' else (Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:738:48'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:738:51')), Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:738:64'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:738:67')))
        if part == 'PL' and ratio is None:
            checks += _geometry_checks('GR-3.4.5(d)', {'hoop_stress_fraction_established': None})
        else:
            low = part == 'PL' and ratio < Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:742:52'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:742:55'))
            clause = 'GR-3.4.5(d)(1)' if low else 'GR-3.4.5(d)(2)'
            interior_rule = clause
            limit = low_limit if low else high_limit
            if difference is None:
                checks += _geometry_checks(clause, {'nominal_wall_difference_established': None})
            elif difference <= limit:
                checks += _geometry_checks(clause, {'joint_design_meets_wps': joint_design_meets_wps})
            else:
                checks += _geometry_checks(clause, {'joint_special_treatment_established': None})
            if not low and inside is None:
                checks += _geometry_checks(clause, {'internal_offset_established': None})
            elif not low and inside > limit:
                if inside_access is None:
                    checks += _geometry_checks(clause, {'inside_access_established': None})
                elif not inside_access:
                    checks += _geometry_checks(clause, {'inside_taper_cut': inside_taper_cut, 'inside_taper_angle_within_limit': None if taper is None else taper <= _piping_reference_rc3('rc3:b3112.gr34_weld_construction:761:133')})
    if unequal_outside:
        if outside is None or thinner is None:
            checks += _geometry_checks('GR-3.4.5(e)', {'external_offset_and_thinner_wall_established': None})
        elif 2 * outside <= thinner:
            checks += _geometry_checks('GR-3.4.5(e)(1)', {'weld_rise_angle_within_limit': None if rise is None else rise <= _piping_reference_rc3('rc3:b3112.gr34_weld_construction:768:82'), 'both_bevel_edges_fused': both_bevel_edges_fused})
        else:
            checks += _geometry_checks('GR-3.4.5(e)(2)', {'excess_offset_tapered_per_figure': excess_offset_tapered_per_figure})
    if unequal_inside and unequal_outside:
        checks += _geometry_checks('GR-3.4.5(f)', {'outside_transition_within_envelope': outside_transition_within_envelope, 'inside_transition_machined_per_figure': inside_transition_machined_per_figure, 'no_internal_weld_buildup': None if internal_weld_buildup_used is None else not internal_weld_buildup_used})
    return WeldDiameterTransitionReview(checks, interior_rule, limit, unit)

def review_construction_weld_repair(*, route, procedure_qualified=None, wps_permitted_by_design=None, personnel_qualified=None, preheat_and_heat_treatment_met=None, original_base_material_per_wps_or_pqr=None, accepted_per_applicable_part=None, design_permits_repair=None, defect_repaired=None, cavity_visually_examined=None, cavity_examined_by_mt_or_pt=None, cavity_geometry_per_wps=None, restores_specified_nominal_thickness=None, does_not_increase_thickness_or_alter_alignment=None, completed_buildup_examined_volumetrically=None, surface_blended_uniformly=None, restores_weld_end_detail=None, machined_to_component_contour=None):
    """See the public API and extraction documentation."""
    if route not in {'base_material', 'weld_defect', 'buildup'}:
        raise ValueError('Unknown construction weld repair route')
    clause = 'GR-3.4.1'
    checks = _geometry_checks(clause, {'procedure_qualified': procedure_qualified, 'wps_permitted_by_design': wps_permitted_by_design, 'personnel_qualified': personnel_qualified, 'preheat_and_heat_treatment_met': preheat_and_heat_treatment_met, 'original_base_material_per_wps_or_pqr': original_base_material_per_wps_or_pqr})
    checks += _geometry_checks(clause + '(c)', {'accepted_per_applicable_part': accepted_per_applicable_part})
    if route == 'base_material':
        checks += _geometry_checks(clause + '(a)(1)', {'design_permits_repair': design_permits_repair})
    elif route == 'weld_defect':
        checks += _geometry_checks(clause + '(a)(2)', {'defect_repaired': defect_repaired, 'cavity_visually_examined': cavity_visually_examined, 'cavity_examined_by_mt_or_pt': cavity_examined_by_mt_or_pt, 'cavity_geometry_per_wps': cavity_geometry_per_wps})
    else:
        checks += _geometry_checks(clause + '(a)(3)', {'restores_specified_nominal_thickness': restores_specified_nominal_thickness, 'does_not_increase_thickness_or_alter_alignment': does_not_increase_thickness_or_alter_alignment, 'completed_buildup_examined_volumetrically': completed_buildup_examined_volumetrically, 'design_permits_repair': design_permits_repair})
    if route != 'buildup':
        checks += _geometry_checks(clause + '(b)', {'surface_blended_uniformly': surface_blended_uniformly})
    elif restores_weld_end_detail is None:
        checks += _geometry_checks(clause + '(b)', {'restores_weld_end_detail': None})
    elif restores_weld_end_detail is True:
        checks += _geometry_checks(clause + '(b)', {'machined_to_component_contour': machined_to_component_contour})
    elif restores_weld_end_detail is not False:
        raise ValueError('Weld end restoration evidence must be bool or None')
    return checks

def review_autogenous_butt_geometry(*, preparation_and_alignment_qualified=None, machined_or_faced=None, figure_geometry_met=None):
    """See the public API and extraction documentation."""
    return _geometry_checks('GR-3.4.3(c)', locals())

def _geometry_checks(clause, evidence):
    if any((value is not None and type(value) is not bool for value in evidence.values())):
        raise ValueError('Geometry evidence must be bool or None')
    return tuple((QualificationCheck(field, clause, value) for field, value in evidence.items()))

def review_groove_weld_geometry(*, end_preparation_per_wps=None, internal_alignment_met=None, trimming=False, backing_ring_bore=False, same_size_end_sizing=False, finished_wall=None, minimum_wall=None, trimming_geometry_met=None, end_wall_thicknesses=None, unequal_wall_design_met=None, external_surfaces_aligned=None, weld_tapered=None, b16_9_offset_trim=False, total_offset_degrees=None, ip_3_8_2_qualified=None):
    """Review groove geometry for GR-3.4.3(d), also referenced by (e)."""
    clause = 'GR-3.4.3(d)'
    if any((type(flag) is not bool for flag in (trimming, backing_ring_bore, same_size_end_sizing, b16_9_offset_trim))):
        raise ValueError('Operation flags must be bool')
    checks = _geometry_checks(clause + '(1)', {'end_preparation_per_wps': end_preparation_per_wps})
    checks += _geometry_checks(clause + '(7)', {'internal_alignment_met': internal_alignment_met})
    if trimming or backing_ring_bore or same_size_end_sizing:
        wall = None if finished_wall is None else _exact(finished_wall)
        minimum = None if minimum_wall is None else _exact(minimum_wall)
        if any((value is not None and value <= 0 for value in (wall, minimum))):
            raise ValueError('Wall thicknesses must be positive')
        meets_wall = None if wall is None or minimum is None else wall >= minimum
        for number, applies in ((_piping_reference_rc3('rc3:b3112.gr34_weld_construction:862:33'), trimming), (_piping_reference_rc3('rc3:b3112.gr34_weld_construction:862:48'), backing_ring_bore), (_piping_reference_rc3('rc3:b3112.gr34_weld_construction:862:72'), same_size_end_sizing)):
            if applies:
                checks += _geometry_checks(f'{clause}({number})', {'finished_wall_meets_minimum': meets_wall})
        if trimming:
            checks += _geometry_checks(clause + '(2)', {'trimming_geometry_met': trimming_geometry_met})
    if end_wall_thicknesses is None:
        checks += _geometry_checks(clause + '(5)', {'wall_thickness_ratio_established': None})
    else:
        first, second = map(_exact, end_wall_thicknesses)
        if min(first, second) <= 0:
            raise ValueError('End wall thicknesses must be positive')
        if 2 * max(first, second) > 3 * min(first, second):
            checks += _geometry_checks(clause + '(5)', {'unequal_wall_design_met': unequal_wall_design_met})
    if b16_9_offset_trim:
        angle = None if total_offset_degrees is None else _exact(total_offset_degrees)
        if angle is not None and angle < 0:
            raise ValueError('Total offset must be nonnegative')
        if angle is None:
            checks += _geometry_checks(clause + '(6)', {'total_offset_established': None})
        elif angle > 3:
            checks += _geometry_checks(clause + '(6)', {'ip_3_8_2_qualified': ip_3_8_2_qualified})
        else:
            checks += _geometry_checks(clause + '(6)', {'offset_within_qualification_exception': True})
    if external_surfaces_aligned is None:
        checks += _geometry_checks(clause + '(8)', {'external_alignment_established': None})
    elif external_surfaces_aligned is False:
        checks += _geometry_checks(clause + '(8)', {'weld_tapered': weld_tapered})
    elif external_surfaces_aligned is not True:
        raise ValueError('External alignment evidence must be bool or None')
    return checks

def review_branch_weld_opening(*, unit, branch_wall=None, contour_deviation=None, abuts_run_outer_surface=None, branch_contoured_per_wps=None, root_spacing_within_wps=None, weld_metal_added=None, qualified_repair_procedure=None, repair_approved_by_design=None, penetrates_header=None, penetration_approved_by_design=None, formula=None):
    """Review a branch opening using Figure GR-3.4.3-9 and documented WPS evidence."""
    limits = {'mm': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:901:29'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:901:33')), 'in': Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:901:52'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:901:55'))}
    multiplier = Fraction(_piping_reference_rc3('rc3:b3112.gr34_weld_construction:902:26'), _piping_reference_rc3('rc3:b3112.gr34_weld_construction:902:29'))
    if formula is not None:
        limits = {key: Fraction(value) for key, value in formula['caps'].items()}
        multiplier = Fraction(formula['wall_multiplier'])
    if unit not in limits:
        raise ValueError('unit must be mm or in')
    wall = None if branch_wall is None else _exact(branch_wall)
    deviation = None if contour_deviation is None else _exact(contour_deviation)
    if wall is not None and wall <= 0 or (deviation is not None and deviation < 0):
        raise ValueError('Branch wall must be positive and deviation nonnegative')
    limit = None if wall is None else min(limits[unit], wall * multiplier)
    clause = 'GR-3.4.3(f)'
    checks = _geometry_checks(clause + '(2)', {'contour_deviation_within_limit': None if limit is None or deviation is None else deviation <= limit, 'root_spacing_within_wps': root_spacing_within_wps})
    for suffix, field, applies, evidence in (('(1)', 'abuts_run_outer_surface', abuts_run_outer_surface, {'branch_contoured_per_wps': branch_contoured_per_wps}), ('(2)', 'weld_metal_added', weld_metal_added, {'qualified_repair_procedure': qualified_repair_procedure, 'repair_approved_by_design': repair_approved_by_design}), ('(3)', 'penetrates_header', penetrates_header, {'penetration_approved_by_design': penetration_approved_by_design})):
        if applies is None:
            checks += _geometry_checks(clause + suffix, {field: None})
        elif applies is True:
            checks += _geometry_checks(clause + suffix, evidence)
        elif applies is not False:
            raise ValueError(f'{field} must be bool or None')
    return {'checks': checks, 'maximum_contour_deviation': limit, 'unit': unit}

def review_tack_weld(*, disposition=None, filler_per_wps=None, qualified_personnel=None, permanent_tack_visually_examined=None, visual_defect_found=None, defective_tack_removed=None, bridge_tack=None, bridge_removed_before_welding=None):
    """Review one tack weld, including its disposition and applicable inspections."""
    if disposition not in {None, 'removed', 'fused_in_root', 'other'}:
        raise ValueError('Unknown tack disposition')
    flags = (filler_per_wps, qualified_personnel, permanent_tack_visually_examined, visual_defect_found, defective_tack_removed, bridge_tack, bridge_removed_before_welding)
    if any((value is not None and type(value) is not bool for value in flags)):
        raise ValueError('Tack weld evidence must be bool or None')
    evidence = [('filler_per_wps', filler_per_wps), ('qualified_personnel', qualified_personnel), ('removed_or_fused_in_root', None if disposition is None else disposition in {'removed', 'fused_in_root'})]
    if disposition == 'fused_in_root':
        evidence.append(('permanent_tack_visually_examined', permanent_tack_visually_examined))
        if visual_defect_found is None:
            evidence.append(('visual_defect_status_established', None))
        elif visual_defect_found:
            evidence.append(('defective_tack_removed', False))
    elif visual_defect_found is True:
        evidence.append(('defective_tack_removed', True if disposition == 'removed' else defective_tack_removed))
    if bridge_tack is None:
        evidence.append(('bridge_tack_status_established', None))
    elif bridge_tack:
        evidence.append(('bridge_removed_before_welding', False if disposition == 'fused_in_root' else bridge_removed_before_welding))
    return tuple((QualificationCheck(field, 'GR-3.4.3(b)(2)', value) for field, value in evidence))

def review_component_surface_cleaning(*, internal_surfaces_clean=None, external_surfaces_clean=None):
    """See the public API and extraction documentation."""
    evidence = (('internal_surfaces_clean', internal_surfaces_clean), ('external_surfaces_clean', external_surfaces_clean))
    if any((value is not None and type(value) is not bool for _, value in evidence)):
        raise ValueError('Surface evidence must be bool or None')
    return tuple((QualificationCheck(field, 'GR-3.4.2', value) for field, value in evidence))

def review_pipe_end_preparation(*, method, smooth_true_and_free_of_slag=None, mechanically_prepared_to_final_detail=None, remaining_oxidation_removed=None, alignment_per_wps=None):
    """Review the end preparation method and the WPS alignment requirement."""
    if method not in {'mechanical', 'thermal', 'fuel', None}:
        raise ValueError('Unknown end preparation method')
    for value in (smooth_true_and_free_of_slag, mechanically_prepared_to_final_detail, remaining_oxidation_removed, alignment_per_wps):
        if value is not None and type(value) is not bool:
            raise ValueError('End preparation evidence must be bool or None')
    checks = [QualificationCheck('alignment_per_wps', 'GR-3.4.3(b)(1)', alignment_per_wps)]
    if method is None or method == 'mechanical':
        clause = 'GR-3.4.3(a)' if method is None else 'GR-3.4.3(a)(1)'
        checks.append(QualificationCheck('preparation_method_established', clause, None if method is None else True))
    else:
        checks.extend((QualificationCheck(field, 'GR-3.4.3(a)(2)', value) for field, value in ((_piping_reference('b3112.gr34_weld_construction:994:13'), smooth_true_and_free_of_slag), ('mechanically_prepared_to_final_detail', mechanically_prepared_to_final_detail), ('remaining_oxidation_removed', remaining_oxidation_removed))))
    return tuple(checks)
