"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from fractions import Fraction
from .gr52_operations import _both_conditions, _work_control_finding
from .pl1_scope import _measurement
AUTOGENOUS_WELD_LIMITS = _piping_reference('b3112.app_a_design_guidance:7:25')

def review_pre_weld_atmosphere(*, welding_in_or_around_gas_facilities=None, combustible_mixture_check_completed=None, safe_conditions_indicated_before_welding=None):
    """Review evidence for the two pre-weld checks in A-3."""
    checks = (('combustible_mixture_check_completed', combustible_mixture_check_completed), ('safe_conditions_indicated_before_welding', safe_conditions_indicated_before_welding))
    return tuple((_work_control_finding(field, 'A-3', welding_in_or_around_gas_facilities, value, page=235) for field, value in checks))

def review_unusual_design_conditions(*, unusual_requirements_apply=None, effects_on_design_conditions_considered=None):
    """Review the general A-5 design guidance for applicable unusual conditions."""
    return (_work_control_finding(_piping_reference('b3112.app_a_design_guidance:38:8'), 'A-5', unusual_requirements_apply, effects_on_design_conditions_considered, advisory=True, page=_piping_reference_rc3('rc3:b3112.app_a_design_guidance:32:28')),)

def _weld_limit(key):
    return Fraction(AUTOGENOUS_WELD_LIMITS[key][_piping_reference_rc3('rc3:b3112.app_a_design_guidance:37:48')])

def review_hydrogen_damage_safeguards(*, personnel_and_property_protection_reviewed=None, storage_vessel_in_scope=None, material_failure_reviewed=None, heat_ingress_overpressure_reviewed=None, relief_system_failure_reviewed=None, offsite_release_consequences_reviewed=None, fire_exposure_relevant=None, thermal_radiation_reviewed=None):
    """See the public API and extraction documentation."""
    checks = (('personnel_and_property_protection_reviewed', 'A-2.11', True, personnel_and_property_protection_reviewed), ('material_failure_reviewed', 'A-2.11.1', storage_vessel_in_scope, material_failure_reviewed), ('heat_ingress_overpressure_reviewed', 'A-2.11.1', storage_vessel_in_scope, heat_ingress_overpressure_reviewed), ('relief_system_failure_reviewed', 'A-2.11.1', storage_vessel_in_scope, relief_system_failure_reviewed), ('offsite_release_consequences_reviewed', 'A-2.11.1', storage_vessel_in_scope, offsite_release_consequences_reviewed), ('thermal_radiation_reviewed', 'A-2.11.2', fire_exposure_relevant, thermal_radiation_reviewed))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=235) for field, clause, applies, value in checks))

def review_alloy_service_guidance(*, alloy_family, hydrogen_gas_service=None, comprehensive_test_data_available=None, water_vapor_present=None, wet_service_suitability_reviewed=None, oxygen_free_copper=None):
    """Review A-2.5 through A-2.7 guidance for the selected alloy family."""
    checks = {'highly_alloyed_steel': ('comprehensive_test_data_available', 'A-2.5', hydrogen_gas_service, comprehensive_test_data_available), 'aluminum_alloy': ('wet_service_suitability_reviewed', 'A-2.6', _both_conditions(hydrogen_gas_service, water_vapor_present), wet_service_suitability_reviewed), 'copper': ('oxygen_free_copper', 'A-2.7', hydrogen_gas_service, oxygen_free_copper)}
    if alloy_family not in checks:
        raise ValueError('alloy_family must be highly_alloyed_steel, aluminum_alloy, or copper')
    field, clause, applies, value = checks[alloy_family]
    return _work_control_finding(field, clause, applies, value, advisory=True, page=234)

def review_austenitic_stainless_steel(*, grade=None, nickel_weight_percent=None, alloy_composition_evaluated=None, ferrite_and_strain_induced_martensite_evaluated=None, a286_property_degradation_evaluated=None):
    """Review A-2.4 material evidence and identify the Type 316 example."""
    nickel = _measurement(nickel_weight_percent, 'nickel weight percent', 0, 100)
    preferred_example = None
    if grade == '316' and nickel is not None:
        preferred_example = nickel > 12
    elif grade is not None and grade != '316':
        preferred_example = False
    checks = (('alloy_composition_evaluated', True, alloy_composition_evaluated), ('ferrite_and_strain_induced_martensite_evaluated', True, ferrite_and_strain_induced_martensite_evaluated), ('a286_property_degradation_evaluated', None if grade is None else grade == 'A-286', a286_property_degradation_evaluated))
    return {'matches_preferred_316_example': preferred_example, 'findings': tuple((_work_control_finding(field, 'A-2.4', applies, value, advisory=True, page=_piping_reference_rc3('rc3:b3112.app_a_design_guidance:100:100')) for field, applies, value in checks))}

def review_embrittlement_basis(*, structural_metal_in_hydrogen_service=None, material_strength_considered=None, microstructure_considered=None, composition_considered=None, gas_pressure_considered=None, temperature_considered=None, service_and_residual_stresses_considered=None, low_temperature_toughness_relevant=None, low_temperature_toughness_evaluated=None):
    """See the public API and extraction documentation."""
    applies = structural_metal_in_hydrogen_service
    checks = (('material_strength_considered', 'A-2.10', applies, material_strength_considered), ('microstructure_considered', 'A-2.10', applies, microstructure_considered), ('composition_considered', 'A-2.10', applies, composition_considered), ('gas_pressure_considered', 'A-2.8.1', applies, gas_pressure_considered), ('temperature_considered', 'A-2.8.1', applies, temperature_considered), ('service_and_residual_stresses_considered', 'A-2.10', applies, service_and_residual_stresses_considered), ('low_temperature_toughness_evaluated', 'A-2.8.1', _both_conditions(applies, low_temperature_toughness_relevant), low_temperature_toughness_evaluated))
    return tuple((_work_control_finding(field, clause, applicable, value, advisory=True, page=235 if field in ('material_strength_considered', 'service_and_residual_stresses_considered') else 234) for field, clause, applicable, value in checks))

def review_nonmetal_electrostatic_grounding(*, nonconductive_fluid_conveyed=None, metallic_components_present=None, metallic_component_grounding_considered=None):
    """Review the A-2.12 grounding advisory for metallic components."""
    return _work_control_finding('metallic_component_grounding_considered', 'A-2.12', _both_conditions(nonconductive_fluid_conveyed, metallic_components_present), metallic_component_grounding_considered, advisory=True, page=235)

def review_welded_branch_guidance(*, welded_branch_connection=None, pipeline_strength_preserved=None, remaining_wall_stresses_evaluated=None, pressure_induced_opening_shear_evaluated=None, thermal_movement_loads_evaluated=None, weight_loads_evaluated=None, vibration_loads_evaluated=None):
    """See the public API and extraction documentation."""
    checks = (('pipeline_strength_preserved', pipeline_strength_preserved), ('remaining_wall_stresses_evaluated', remaining_wall_stresses_evaluated), ('pressure_induced_opening_shear_evaluated', pressure_induced_opening_shear_evaluated), ('thermal_movement_loads_evaluated', thermal_movement_loads_evaluated), ('weight_loads_evaluated', weight_loads_evaluated), ('vibration_loads_evaluated', vibration_loads_evaluated))
    return tuple((_work_control_finding(field, 'A-3.4', welded_branch_connection, value, advisory=True, page=236) for field, value in checks))

def review_autogenous_weld_examination(*, hold_up_volume_avoided=None, complete_joint_penetration=None, unequal_wall_thicknesses=None, penetration_to_thicker_wall_inside_surface=None, tack_welds_used=None, tack_welds_fully_consumed=None, inside_surface_free_of_sugaring=None, inside_surface_smooth_with_gradual_transition=None, chromium_nickel_material=None, extreme_discoloration_absent=None, tungsten_inclusions_found=None, tungsten_inclusions_meet_referenced_tables=None, residual_arc_strikes_absent=None, arc_strikes_removed_by_polishing=None, minimum_design_wall_preserved_after_polishing=None, outside_bead_straight_and_uniform=None):
    """Review the A-3.5 weld examination evidence apart from measured dimensions."""
    checks = (('hold_up_volume_avoided', '(b)', True, hold_up_volume_avoided), ('complete_joint_penetration', '(e)', True, complete_joint_penetration), ('penetration_to_thicker_wall_inside_surface', '(e)', unequal_wall_thicknesses, penetration_to_thicker_wall_inside_surface), ('tack_welds_fully_consumed', '(e)', tack_welds_used, tack_welds_fully_consumed), ('inside_surface_free_of_sugaring', '(f)', True, inside_surface_free_of_sugaring), ('inside_surface_smooth_with_gradual_transition', '(f)', True, inside_surface_smooth_with_gradual_transition), ('extreme_discoloration_absent', '(f)', chromium_nickel_material, extreme_discoloration_absent), ('tungsten_inclusions_meet_referenced_tables', '(g)', tungsten_inclusions_found, tungsten_inclusions_meet_referenced_tables), ('residual_arc_strikes_absent', '(h)', True, residual_arc_strikes_absent), ('minimum_design_wall_preserved_after_polishing', '(h)', arc_strikes_removed_by_polishing, minimum_design_wall_preserved_after_polishing), ('outside_bead_straight_and_uniform', '(i)', True, outside_bead_straight_and_uniform))
    return tuple((_work_control_finding(field, f'A-3.5{item}', applies, value, advisory=True, page=238) for field, item, applies, value in checks))

def review_autogenous_weld_dimensions(*, nominal_wall_in, thinner_nominal_wall_in=None, mismatch_in=None, od_concavity_in=None, od_concavity_over_10_percent_circumference_percent=None, id_concavity_in=None, minimum_remaining_wall_in=None, design_minimum_wall_in=None, id_convexity_in=None, od_convexity_in=None, minimum_bead_width_in=None, maximum_bead_width_in=None, meander_percent_of_local_bead_width=None, include_effective_limits=False):
    """See the public API and extraction documentation."""
    wall = _measurement(nominal_wall_in, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:199:41'), 0)
    thinner = _measurement(thinner_nominal_wall_in, 'thinner nominal wall', 0)
    if wall is None or wall == 0 or thinner == 0 or (thinner is not None and thinner > wall):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:202:25'))
    concavity_wall = wall if thinner is None else thinner
    limits = {'mismatch_max_in': _weld_limit('mismatch') * wall / _piping_reference_rc3('rc3:b3112.app_a_design_guidance:205:60'), 'od_concavity_general_max_in': _weld_limit('od_concavity_general') * concavity_wall / _piping_reference_rc3('rc3:b3112.app_a_design_guidance:206:94'), 'od_concavity_local_max_in': _weld_limit('od_concavity_local') * concavity_wall / _piping_reference_rc3('rc3:b3112.app_a_design_guidance:207:90'), 'od_concavity_local_extent_max_percent': _weld_limit('od_concavity_local_extent'), 'id_concavity_max_in': _weld_limit('id_concavity') * concavity_wall / _piping_reference_rc3('rc3:b3112.app_a_design_guidance:209:78'), 'id_convexity_max_in': _weld_limit('id_convexity') * wall / _piping_reference_rc3('rc3:b3112.app_a_design_guidance:210:68'), 'od_convexity_max_in': _weld_limit('od_convexity'), 'bead_meander_max_percent': _weld_limit('bead_meander')}
    outside = _measurement(od_concavity_in, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:214:44'), 0)
    extent = _measurement(od_concavity_over_10_percent_circumference_percent, 'circumference percent', 0, 100)
    outside_met = None
    if outside is not None:
        outside_met = outside <= limits['od_concavity_local_max_in']
        if outside_met and outside > limits['od_concavity_general_max_in']:
            outside_met = None if extent is None else extent <= limits['od_concavity_local_extent_max_percent']
    remaining = _measurement(minimum_remaining_wall_in, 'minimum remaining wall', 0)
    design_minimum = _measurement(design_minimum_wall_in, 'design minimum wall', 0)
    narrow = _measurement(minimum_bead_width_in, 'minimum bead width', 0)
    wide = _measurement(maximum_bead_width_in, 'maximum bead width', 0)
    if wide == 0 or (None not in (narrow, wide) and narrow > wide):
        raise ValueError('Bead widths must be ordered with a positive maximum')
    bead_width_minimum = None if wide is None else _weld_limit('minimum_bead_width') * wide / 100
    limits.update(remaining_wall_min_in=design_minimum, bead_width_min_in=bead_width_minimum)
    checks = [('od_concavity_within_limit', '(c)', outside_met), ('remaining_wall_at_least_design_minimum', '(c)', None if None in (remaining, design_minimum) else remaining >= design_minimum), ('minimum_bead_width_at_least_half_maximum', '(i)', None if None in (narrow, bead_width_minimum) else narrow >= bead_width_minimum)]
    for field, item, value, limit in (('mismatch_within_limit', '(b)', mismatch_in, limits['mismatch_max_in']), ('id_concavity_within_limit', '(c)', id_concavity_in, limits['id_concavity_max_in']), ('id_convexity_within_limit', '(d)', id_convexity_in, limits['id_convexity_max_in']), ('od_convexity_within_limit', '(d)', od_convexity_in, limits['od_convexity_max_in']), ('bead_meander_within_limit', '(i)', meander_percent_of_local_bead_width, limits['bead_meander_max_percent'])):
        measured = _measurement(value, field, 0)
        checks.append((field, item, None if measured is None else measured <= limit))
    findings = tuple((_work_control_finding(field, f'A-3.5{item}', True, value, advisory=True, page=238) for field, item, value in checks))
    return (findings, limits) if include_effective_limits else findings

def review_weld_filler_guidance(*, engineering_design_specifies_alternative=None, base_tensile_strengths=None, weld_nominal_tensile_strength=None, chemistry_case=None, weld_chemistry_suitable=None, austenitic_weld_structure=None, nonferrous_filler_recommended=None, unlisted_material_combination=None, engineering_design_specifies_weld_metal=None, hydrogen_cracking_tests_designated=None, diffusible_hydrogen_ml_per_100g=None, hydrogen_designator_specified=None, aws_a43_method_used=None, electrodes_used=None, hermetically_sealed_packaging=None):
    """Review A-3.2 guidance, using consistent stress units for strength comparisons."""
    if engineering_design_specifies_alternative is not None and type(engineering_design_specifies_alternative) is not bool:
        raise ValueError('engineering_design_specifies_alternative must be bool or None')
    applies = None if engineering_design_specifies_alternative is None else not engineering_design_specifies_alternative
    if chemistry_case not in (None, 'similar', 'dissimilar', 'austenitic_to_ferritic', 'nonferrous'):
        raise ValueError('Unknown weld chemistry case')
    tensile = _measurement(weld_nominal_tensile_strength, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:265:58'), 0)
    required = None
    differential = None
    if base_tensile_strengths is not None:
        first, second = (_measurement(value, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:269:45'), 0) for value in base_tensile_strengths)
        if first is not None and second is not None:
            required = min(first, second)
            differential = first != second
    hydrogen = _measurement(diffusible_hydrogen_ml_per_100g, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:273:61'), 0)
    checks = (('weld_tensile_strength_adequate', '(b)' if differential else '(a)', applies, None if None in (tensile, required) else tensile >= required), ('weld_chemistry_suitable', '(d)' if chemistry_case == 'dissimilar' else '(c)', _both_conditions(applies, None if chemistry_case is None else chemistry_case in ('similar', 'dissimilar')), weld_chemistry_suitable), ('austenitic_weld_structure', '(e)', _both_conditions(applies, None if chemistry_case is None else chemistry_case == 'austenitic_to_ferritic'), austenitic_weld_structure), ('nonferrous_filler_recommended', '(f)', _both_conditions(applies, None if chemistry_case is None else chemistry_case == 'nonferrous'), nonferrous_filler_recommended), ('engineering_design_specifies_weld_metal', '(g)', _both_conditions(applies, unlisted_material_combination), engineering_design_specifies_weld_metal), ('hydrogen_cracking_tests_designated', '(h)', applies, hydrogen_cracking_tests_designated), ('diffusible_hydrogen_within_h4_limit', '(i)', applies, None if hydrogen is None else hydrogen <= _piping_reference_rc3('rc3:b3112.app_a_design_guidance:289:106')), ('hydrogen_designator_specified', '(i)', applies, hydrogen_designator_specified), ('aws_a43_method_used', '(i)', applies, aws_a43_method_used), ('hermetically_sealed_packaging', '(j)', _both_conditions(applies, electrodes_used), hermetically_sealed_packaging))
    return tuple((_work_control_finding(field, f'A-3.2{item}', applicable, value, advisory=True, page=236) for field, item, applicable, value in checks))

def review_brazement_guidance(*, silver_braze_used=None, cadmium_absent=None, copper_base_or_dissimilar_joint=None, melting_temperature=None, temperature_unit=None, critical_component=None, aws_c33_practices_followed=None, omissions_justified=None):
    """Review A-3.3 filler selection and critical brazement practice."""
    thresholds = _piping_reference('b3112.app_a_design_guidance:313:17')
    if temperature_unit is not None and temperature_unit not in thresholds:
        raise ValueError('temperature_unit must be K or F')
    temperature = _measurement(melting_temperature, 'braze melting temperature')
    temperature_met = None if temperature is None or temperature_unit is None else temperature > thresholds[temperature_unit]
    if aws_c33_practices_followed is not None and type(aws_c33_practices_followed) is not bool:
        raise ValueError('aws_c33_practices_followed must be bool or None')
    checks = (('cadmium_absent', silver_braze_used, cadmium_absent), ('silver_braze_selected', copper_base_or_dissimilar_joint, silver_braze_used), ('melting_temperature_above_threshold', silver_braze_used, temperature_met), ('aws_c33_practices_followed', critical_component, aws_c33_practices_followed), ('omissions_justified', _both_conditions(critical_component, None if aws_c33_practices_followed is None else not aws_c33_practices_followed), omissions_justified))
    return tuple((_work_control_finding(field, 'A-3.3', applies, value, advisory=True, page=236) for field, applies, value in checks))

def compare_weld_heat_sulfur(first_percent, second_percent):
    """See the public API and extraction documentation."""
    low = (Fraction(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:327:20')), Fraction(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:327:39')))
    medium_to_high = (Fraction(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:328:31')), Fraction(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:328:50')))
    categories = []
    for value in (first_percent, second_percent):
        sulfur = _measurement(value, 'sulfur percent', 0, 100)
        if sulfur is None:
            category = None
        elif low[0] <= sulfur <= low[1]:
            category = 'low'
        elif medium_to_high[0] <= sulfur <= medium_to_high[1]:
            category = 'medium_to_high'
        else:
            category = 'outside_printed_ranges'
        categories.append(category)
    matches = None if None in categories else set(categories) == {'low', 'medium_to_high'}
    return {'heat_categories': tuple(categories), 'matches_printed_arc_deflection_example': matches}

def review_mechanized_welding(*, filler_metal_used=None, machined_square_ends_verified=None, inside_and_outside_half_inch_cleaned=None, process_surface_joint=None, complete_penetration_verified=None, process_side_purge_coverage_verified=None, unmatched_heats=None, sulfur_contents_considered=None, liquid_or_cold_gaseous_hydrogen_line=None, gaseous_helium_purge_used=None, liquid_hydrogen_line_at_storage_tank_cold_port=None, nitrogen_introduction_prevented=None, common_purge_lines_used=None, backflow_check_valves_provided=None):
    """See the public API and extraction documentation."""
    checks = (('machined_square_ends_verified', 'A-3.1.1', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:356:53'), filler_metal_used, machined_square_ends_verified), ('inside_and_outside_half_inch_cleaned', 'A-3.1.1', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:357:60'), filler_metal_used, inside_and_outside_half_inch_cleaned), ('complete_penetration_verified', 'A-3.1.1', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:359:53'), _both_conditions(filler_metal_used, process_surface_joint), complete_penetration_verified), ('process_side_purge_coverage_verified', 'A-3.1.1', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:361:60'), filler_metal_used, process_side_purge_coverage_verified), ('sulfur_contents_considered', 'A-3.1.2', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:363:50'), unmatched_heats, sulfur_contents_considered), ('gaseous_helium_purge_used', 'A-3.1.3', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:364:49'), liquid_or_cold_gaseous_hydrogen_line, gaseous_helium_purge_used), ('nitrogen_introduction_prevented', 'A-3.1.3', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:366:55'), liquid_hydrogen_line_at_storage_tank_cold_port, nitrogen_introduction_prevented), ('backflow_check_valves_provided', 'A-3.1.3', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:368:54'), common_purge_lines_used, backflow_check_valves_provided))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=page) for field, clause, page, applies, value in checks))

def review_weld_heat_treatment_and_alignment(*, p4_or_p5_material=None, higher_strength_normalized_and_tempered=None, heat_treatment_temperature_above_minimum_tempering=None, tensile_property_effects_evaluated=None, cyclic_service=None, circumferential_groove_weld=None, roundness_and_alignment_controlled=None, engineering_roundness_and_alignment_requirements_specified=None):
    """See the public API and extraction documentation."""
    heat_applies = _both_conditions(_both_conditions(p4_or_p5_material, higher_strength_normalized_and_tempered), heat_treatment_temperature_above_minimum_tempering)
    alignment_applies = _both_conditions(cyclic_service, circumferential_groove_weld)
    checks = (('tensile_property_effects_evaluated', 'A-3.6', heat_applies, tensile_property_effects_evaluated), ('roundness_and_alignment_controlled', 'A-3.7', alignment_applies, roundness_and_alignment_controlled), ('engineering_roundness_and_alignment_requirements_specified', 'A-3.7', alignment_applies, engineering_roundness_and_alignment_requirements_specified))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=238) for field, clause, applies, value in checks))

def review_inspection_guidance(*, liquid_hydrogen_leak_detection_applicable=None, detection_beyond_visual_observation_used=None, special_cleanliness_or_dryness_specified=None, seals_examined_before_installation=None, seals_examined_during_installation=None, protective_coverings_provided=None, coverings_examined_for_damage_and_omission=None, positive_gas_pressure_specified=None, positive_gas_pressure_conformance_examined=None):
    """See the public API and extraction documentation."""
    checks = (('detection_beyond_visual_observation_used', 'A-4', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:406:60'), liquid_hydrogen_leak_detection_applicable, detection_beyond_visual_observation_used), ('seals_examined_before_installation', 'A-10.1(a)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:408:60'), special_cleanliness_or_dryness_specified, seals_examined_before_installation), ('seals_examined_during_installation', 'A-10.1(a)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:410:60'), special_cleanliness_or_dryness_specified, seals_examined_during_installation), ('coverings_examined_for_damage_and_omission', 'A-10.1(b)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:412:68'), protective_coverings_provided, coverings_examined_for_damage_and_omission), ('positive_gas_pressure_conformance_examined', 'A-10.1(c)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:414:68'), positive_gas_pressure_specified, positive_gas_pressure_conformance_examined))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=page) for field, clause, page, applies, value in checks))

def review_relief_stop_valve_attendance(*, stop_valve_in_relief_piping=None, closed_during_operation=None, authorized_person_in_attendance=None, operating_pressure_observable=None, means_of_relieving_pressure_accessible=None, station_departed=None, valves_locked_or_sealed_open_before_departure=None):
    """See the public API and extraction documentation."""
    applies = _both_conditions(stop_valve_in_relief_piping, closed_during_operation)
    checks = (('authorized_person_in_attendance', applies, authorized_person_in_attendance), ('operating_pressure_observable', applies, operating_pressure_observable), ('means_of_relieving_pressure_accessible', applies, means_of_relieving_pressure_accessible), ('valves_locked_or_sealed_open_before_departure', _both_conditions(applies, station_departed), valves_locked_or_sealed_open_before_departure))
    return tuple((_work_control_finding(field, 'A-8', applicable, value, advisory=True, page=240) for field, applicable, value in checks))

def review_valve_service(*, extended_bonnet_needed=None, extended_bonnet_and_position_suitable=None, low_temperature_fluid_service=None, packing_shrinkage_considered=None, external_load_effects_considered=None, liquid_hydrogen_can_be_trapped_and_heated=None, trapped_liquid_pressure_relief_considered=None, open_valve_helium_leak_test=None, test_pressure_differential=None, pressure_unit=None, helium_leak_rate_ml_per_s=None):
    """See the public API and extraction documentation."""
    thresholds = {'kPa': _piping_reference_rc3('rc3:b3112.app_a_design_guidance:448:25'), 'psi': Fraction(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:448:46'), _piping_reference_rc3('rc3:b3112.app_a_design_guidance:448:50'))}
    if pressure_unit is not None and pressure_unit not in thresholds:
        raise ValueError('pressure_unit must be kPa or psi')
    differential = _measurement(test_pressure_differential, 'test pressure differential', 0)
    leakage = _measurement(helium_leak_rate_ml_per_s, 'helium leak rate', 0)
    above_threshold = None if differential is None or pressure_unit is None else differential > thresholds[pressure_unit]
    checks = (('extended_bonnet_and_position_suitable', '(a)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:455:57'), extended_bonnet_needed, extended_bonnet_and_position_suitable), ('packing_shrinkage_considered', '(c)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:456:48'), low_temperature_fluid_service, packing_shrinkage_considered), ('external_load_effects_considered', '(b)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:457:52'), True, external_load_effects_considered), ('trapped_liquid_pressure_relief_considered', '(d)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:458:61'), liquid_hydrogen_can_be_trapped_and_heated, trapped_liquid_pressure_relief_considered), ('helium_leak_rate_within_limit', '(e)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:460:49'), _both_conditions(open_valve_helium_leak_test, above_threshold), None if leakage is None else leakage * _piping_reference_rc3('rc3:b3112.app_a_design_guidance:461:48') <= _piping_reference_rc3('rc3:b3112.app_a_design_guidance:461:63')))
    return tuple((_work_control_finding(field, f'A-7{item}', applies, value, advisory=True, page=page) for field, item, page, applies, value in checks))

def review_ambient_effects(*, liquid_hydrogen_can_be_trapped=None, warming_pressure_rise_evaluated=None, hydrogen_compressibility_considered=None):
    """Review A-5.1 evidence for ambient warming of confined liquid hydrogen."""
    checks = (('warming_pressure_rise_evaluated', warming_pressure_rise_evaluated), ('hydrogen_compressibility_considered', hydrogen_compressibility_considered))
    return tuple((_work_control_finding(field, 'A-5.1', liquid_hydrogen_can_be_trapped, value, advisory=True, page=238) for field, value in checks))
EXPANSION_JOINT_MANUFACTURER_ITEMS = _piping_reference('b3112.app_a_design_guidance:489:37')

def review_expansion_joint_guidance(*, stress_corrosion_susceptibility_evaluated=None, external_environment_evaluated=None, bellows_thickness_considered=None, cryogenic_service=None, multiply_bellows_avoided=None, inspection_and_maintenance_accessible=None, installation_and_preset_controls_specified=None, manufacturer_data_request_considered=None, manufacturer_data_request_items=None):
    """See the public API and extraction documentation."""
    checks = (('stress_corrosion_susceptibility_evaluated', '(a)', True, stress_corrosion_susceptibility_evaluated), ('external_environment_evaluated', '(b)', True, external_environment_evaluated), ('bellows_thickness_considered', '(c)', True, bellows_thickness_considered), ('multiply_bellows_avoided', '(c)', cryogenic_service, multiply_bellows_avoided), ('inspection_and_maintenance_accessible', '(d)', True, inspection_and_maintenance_accessible), ('installation_and_preset_controls_specified', '(e)', True, installation_and_preset_controls_specified), ('manufacturer_data_request_considered', '(f)', True, manufacturer_data_request_considered))
    findings = tuple((_work_control_finding(field, f'A-6{item}', applies, value, advisory=True, page=239) for field, item, applies, value in checks))
    if manufacturer_data_request_items is None:
        return findings
    if set(manufacturer_data_request_items) - set(EXPANSION_JOINT_MANUFACTURER_ITEMS):
        raise ValueError('Unknown A-6(f) manufacturer data request item')
    return findings + tuple((_work_control_finding(field, f'A-6(f)({number})', True, manufacturer_data_request_items.get(field), advisory=True, page=239) for number, field in enumerate(EXPANSION_JOINT_MANUFACTURER_ITEMS, start=1)))

def review_dynamic_effects(*, geysering_possible=None, geysering_pressure_surge_evaluated=None, cryogenic_bowing_applicable=None, bowing_loads_evaluated=None, stratified_flow_avoided=None, relative_support_movement_wear_possible=None, steady_cooldown_feasible=None, alternative_precooling_considered=None, pads_or_other_support_attachment_considered=None, different_temperature_fluids_mixed=None, thermal_fatigue_considered=None, internal_condensation_possible=None, low_point_drainage_considered=None, external_condensation_possible=None, sensitive_material_and_equipment_protected=None, combustible_contact_prevented=None, uninsulated_liquid_hydrogen_cold_parts=None, external_air_condensation_considered=None):
    """Review the conditional dynamic-effects guidance in A-5.2."""
    if steady_cooldown_feasible is not None and type(steady_cooldown_feasible) is not bool:
        raise ValueError('steady_cooldown_feasible must be bool or None')
    checks = (('geysering_pressure_surge_evaluated', 'A-5.2.1', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:528:58'), geysering_possible, geysering_pressure_surge_evaluated), ('bowing_loads_evaluated', 'A-5.2.2', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:530:46'), cryogenic_bowing_applicable, bowing_loads_evaluated), ('stratified_flow_avoided', 'A-5.2.2', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:531:47'), cryogenic_bowing_applicable, stratified_flow_avoided), ('alternative_precooling_considered', 'A-5.2.2(b)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:532:60'), _both_conditions(cryogenic_bowing_applicable, steady_cooldown_feasible is False if steady_cooldown_feasible is not None else None), alternative_precooling_considered), ('pads_or_other_support_attachment_considered', 'A-5.2.3', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:536:67'), relative_support_movement_wear_possible, pads_or_other_support_attachment_considered), ('thermal_fatigue_considered', 'A-5.2.4', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:538:50'), different_temperature_fluids_mixed, thermal_fatigue_considered), ('low_point_drainage_considered', 'A-5.2.5(a)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:540:56'), internal_condensation_possible, low_point_drainage_considered), ('sensitive_material_and_equipment_protected', 'A-5.2.5(b)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:542:69'), external_condensation_possible, sensitive_material_and_equipment_protected), ('combustible_contact_prevented', 'A-5.2.5(b)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:544:56'), external_condensation_possible, combustible_contact_prevented), ('external_air_condensation_considered', 'A-5.2.5(c)', _piping_reference_rc3('rc3:b3112.app_a_design_guidance:546:63'), uninsulated_liquid_hydrogen_cold_parts, external_air_condensation_considered))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=page) for field, clause, page, applies, value in checks))

def review_joint_and_cleaning_guidance(*, threaded_joint_used=None, hydrogen_form=None, inside_building=None, suitable_thread_seal_used=None, back_welding_considered=None, liquid_threaded_joint_necessary=None, soldered_joint_detail_verified=None, bimetallic_transition_used=None, dissimilar_metals_confirmed=None, transition_selection_basis_confirmed=None, cleaning_need_evaluated=None, service_and_contaminants_considered=None, low_temperature_service=None, contaminant_removal_considered=None):
    """Review A-9.2 through A-9.4 guidance for one work package."""
    if hydrogen_form not in (None, 'gas', 'liquid'):
        raise ValueError('hydrogen_form must be gas or liquid')
    gas_joint = _both_conditions(threaded_joint_used, None if hydrogen_form is None else hydrogen_form == 'gas')
    liquid_joint = _both_conditions(threaded_joint_used, None if hydrogen_form is None else hydrogen_form == 'liquid')
    checks = (('suitable_thread_seal_used', 'A-9.2', gas_joint, suitable_thread_seal_used), ('back_welding_considered', 'A-9.2', _both_conditions(gas_joint, inside_building), back_welding_considered), ('liquid_threaded_joint_necessary', 'A-9.2', liquid_joint, liquid_threaded_joint_necessary), ('soldered_joint_detail_verified', 'A-9.2', _both_conditions(liquid_joint, liquid_threaded_joint_necessary), soldered_joint_detail_verified), ('dissimilar_metals_confirmed', 'A-9.3', bimetallic_transition_used, dissimilar_metals_confirmed), ('transition_selection_basis_confirmed', 'A-9.3', bimetallic_transition_used, transition_selection_basis_confirmed))
    joints = tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=240) for field, clause, applies, value in checks))
    return joints + review_cleaning_guidance(cleaning_need_evaluated=cleaning_need_evaluated, service_and_contaminants_considered=service_and_contaminants_considered, low_temperature_service=low_temperature_service, contaminant_removal_considered=contaminant_removal_considered)

def review_cleaning_guidance(*, cleaning_need_evaluated=None, service_and_contaminants_considered=None, low_temperature_service=None, contaminant_removal_considered=None):
    """See the public API and extraction documentation."""
    checks = (('cleaning_need_evaluated', 'A-9.4', True, cleaning_need_evaluated), ('service_and_contaminants_considered', 'A-9.4(a)', True, service_and_contaminants_considered), ('contaminant_removal_considered', 'A-9.4(b)', low_temperature_service, contaminant_removal_considered))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=240) for field, clause, applies, value in checks))

def review_large_diameter_tube_joints(*, steel_tube=None, tube_diameter_in=None, pressure_psig=None, joint_type=None, submitted_for_engineering_approval=None, high_quality_tools_and_workmanship=None, power_machine_used=None):
    """See the public API and extraction documentation."""
    diameter = _measurement(tube_diameter_in, 'tube diameter in inches', 0)
    pressure = _measurement(pressure_psig, 'pressure in psig', 0)
    applies = _both_conditions(steel_tube, _both_conditions(None if diameter is None else diameter > 1, None if pressure is None else pressure > 125))
    if joint_type not in (None, 'flanged', 'fusion_welded', 'flared', 'other'):
        raise ValueError('joint_type must be flanged, fusion_welded, flared, or other')
    flared = None if joint_type is None else joint_type == 'flared'
    standard_applies = _both_conditions(applies, joint_type != 'flared')
    special_applies = _both_conditions(applies, flared)
    checks = (('standard_joint_used', standard_applies, None if joint_type is None else joint_type in ('flanged', 'fusion_welded')), ('submitted_for_engineering_approval', special_applies, submitted_for_engineering_approval), ('high_quality_tools_and_workmanship', special_applies, high_quality_tools_and_workmanship), ('power_machine_used', special_applies, power_machine_used))
    return tuple((_work_control_finding(field, 'A-9.1.5', applies, value, advisory=True, page=240) for field, applies, value in checks))

def review_flanged_joints(*, bolting_adequate_for_gasket_seal=None, facing_finish_considered_for_gasket=None, periodic_leak_checks=None, soft_gasket_in_liquid_hydrogen=None, periodic_retorque=None, double_welded_slip_on=None, inner_weld_leak_test_or_fluid_diffusion=None, interweld_venting_considered=None, plastic_gasket_used=None, confining_flange_used=None, ptfe_gasket_used=None, flange_not_seal_welded=None, twenty_five_percent_glass_filled_ptfe_used=None):
    """Review flanged joint evidence under A-9.1.1 through A-9.1.4."""
    checks = (('bolting_adequate_for_gasket_seal', 'A-9.1.1', True, bolting_adequate_for_gasket_seal), ('periodic_leak_checks', 'A-9.1.2', True, periodic_leak_checks), ('periodic_retorque', 'A-9.1.2', soft_gasket_in_liquid_hydrogen, periodic_retorque), ('interweld_venting_considered', 'A-9.1.3', _both_conditions(double_welded_slip_on, inner_weld_leak_test_or_fluid_diffusion), interweld_venting_considered), ('facing_finish_considered_for_gasket', 'A-9.1.4', True, facing_finish_considered_for_gasket), ('confining_flange_used', 'A-9.1.4', plastic_gasket_used, confining_flange_used), ('twenty_five_percent_glass_filled_ptfe_used', 'A-9.1.4', _both_conditions(ptfe_gasket_used, flange_not_seal_welded), twenty_five_percent_glass_filled_ptfe_used))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=240) for field, clause, applies, value in checks))

def review_pneumatic_substitution(*, unsafe_to_fill_with_liquid=None, cannot_readily_dry=None, residual_liquid_unacceptable=None, prior_hydrostatic_test_feasible=None, feasible_parts_previously_hydrotested=None, mawp=None, pneumatic_test_pressure=None):
    """Review A-10.2.2 substitution evidence and its stated pressure target."""
    reasons = (unsafe_to_fill_with_liquid, cannot_readily_dry, residual_liquid_unacceptable)
    if any((value is not None and type(value) is not bool for value in reasons)):
        raise ValueError('Substitution reasons must be bool or None')
    eligible = True if True in reasons else None if None in reasons else False
    operating = _measurement(mawp, 'MAWP', 0)
    test = _measurement(pneumatic_test_pressure, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:661:49'), 0)
    if operating == 0:
        raise ValueError('MAWP must be positive')
    target = None if operating is None else operating * 5 / 4
    checks = (('substitution_reason_supported', True, eligible), ('feasible_parts_previously_hydrotested', prior_hydrostatic_test_feasible, feasible_parts_previously_hydrotested), ('pneumatic_pressure_matches_appendix_target', True, None if None in (test, target) else test == target))
    return {'appendix_pressure_target': target, 'findings': tuple((_work_control_finding(field, 'A-10.2.2', applies, value, advisory=True, page=_piping_reference_rc3('rc3:b3112.app_a_design_guidance:674:103')) for field, applies, value in checks))}

def review_hydrostatic_test_fluid(*, mic_susceptibility_considered=None, mitigation_needed=None, adequate_draining_and_drying=None, suitable_test_fluid_selected=None):
    """Review MIC susceptibility and mitigation evidence under A-10.2.1."""
    measures = (adequate_draining_and_drying, suitable_test_fluid_selected)
    if any((value is not None and type(value) is not bool for value in measures)):
        raise ValueError('Mitigation evidence must be bool or None')
    mitigated = True if True in measures else None if None in measures else False
    return (_work_control_finding('mic_susceptibility_considered', 'A-10.2.1', True, mic_susceptibility_considered, advisory=True, page=_piping_reference_rc3('rc3:b3112.app_a_design_guidance:690:81')), _work_control_finding('mic_mitigation_addressed', 'A-10.2.1', mitigation_needed, mitigated, advisory=True, page=_piping_reference_rc3('rc3:b3112.app_a_design_guidance:692:61')))

def review_pipeline_preheating(*, previous_sour_gas_service=None, heating_minutes=None, minimum_heating_temperature=None, temperature_unit=None, heated_just_before_welding=None, procedure_preheat_specified=None, heating_additional_to_and_before_procedure_preheat=None):
    """See the public API and extraction documentation."""
    thresholds = _piping_reference('b3112.app_a_design_guidance:721:17')
    if temperature_unit is not None and temperature_unit not in thresholds:
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:704:25'))
    duration = _measurement(heating_minutes, 'heating minutes', 0)
    temperature = _measurement(minimum_heating_temperature, 'minimum heating temperature')
    temperature_met = None
    if temperature is not None and temperature_unit is not None:
        temperature_met = temperature >= thresholds[temperature_unit]
    checks = (('heated_for_at_least_20_minutes', previous_sour_gas_service, None if duration is None else duration >= _piping_reference_rc3('rc3:b3112.app_a_design_guidance:712:51')), ('minimum_heating_temperature_met', previous_sour_gas_service, temperature_met), ('heated_just_before_welding', previous_sour_gas_service, heated_just_before_welding), ('heating_additional_to_and_before_procedure_preheat', _both_conditions(previous_sour_gas_service, procedure_preheat_specified), heating_additional_to_and_before_procedure_preheat))
    return tuple((_work_control_finding(field, 'A-11', applies, value, advisory=True, page=241) for field, applies, value in checks))

def review_steel_degradation(*, steel_family, temperature=None, temperature_unit=None, hydrogen_attack_evaluated=None, dry_hydrogen_gas_service=None, in_hydrogen_embrittlement_temperature_range=None, material_selection_and_weld_hardness_reviewed=None):
    """See the public API and extraction documentation."""
    if steel_family == 'carbon_steel':
        limits = _piping_reference('b3112.app_a_design_guidance:749:17')
        if temperature_unit is not None and temperature_unit not in limits:
            raise ValueError(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:732:29'))
        measured = _measurement(temperature, _piping_reference_rc3('rc3:b3112.app_a_design_guidance:733:45'))
        applies = None if measured is None or temperature_unit is None else measured > limits[temperature_unit]
        return _work_control_finding('hydrogen_attack_evaluated', 'A-2.2', applies, hydrogen_attack_evaluated, advisory=True, page=233)
    if steel_family == 'low_alloy_steel':
        applies = _both_conditions(dry_hydrogen_gas_service, in_hydrogen_embrittlement_temperature_range)
        return _work_control_finding('material_selection_and_weld_hardness_reviewed', 'A-2.3', applies, material_selection_and_weld_hardness_reviewed, advisory=True, page=233)
    raise ValueError(_piping_reference_rc3('rc3:b3112.app_a_design_guidance:741:21'))

def review_material_compatibility(row, *, hydrogen_form, nickel_percent=None):
    """Check whether a printed A-2-1 classification applies to the supplied material."""
    if hydrogen_form not in ('gas', 'liquid'):
        raise ValueError('hydrogen_form must be gas or liquid')
    nickel = _measurement(nickel_percent, 'nickel percent', 0, 100)
    applies = True
    if row['category'] == 'austenitic_stainless_over_7_percent_nickel':
        applies = None if nickel is None else nickel > 7
    classification = row[hydrogen_form]
    return _work_control_finding('table_material_classification', 'A-2-1', applies, classification == 'acceptable', advisory=True, page=row['pdf_page'])

def review_design_guidance(*, ventilated_location=None, peak_hydrogen_percent_lfl=None, structural_metal_design=None, minimum_yield_strength_specified=None, maximum_yield_strength_specified=None):
    """Review A-1.2 ventilation and A-2.1 yield-strength specification."""
    concentration = _measurement(peak_hydrogen_percent_lfl, 'hydrogen concentration as percent of LFL', 0)
    checks = (('ventilation_dilution_target_met', 'A-1.2', ventilated_location, None if concentration is None else concentration <= _piping_reference_rc3('rc3:b3112.app_a_design_guidance:768:61')), ('minimum_yield_strength_specified', 'A-2.1', structural_metal_design, minimum_yield_strength_specified), ('maximum_yield_strength_specified', 'A-2.1', structural_metal_design, maximum_yield_strength_specified))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=True, page=232) for field, clause, applies, value in checks))
