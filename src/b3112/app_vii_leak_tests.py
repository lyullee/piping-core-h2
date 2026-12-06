"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .gr52_operations import _both_conditions, _work_control_finding
from .pl1_scope import _measurement
LISTED_METHODS = ('surface', 'subsurface', 'vegetation', 'pressure_drop', 'bubble', 'ultrasonic')

def review_survey_method_selection(*, listed_methods=None, other_methods_used=None, written_procedures_followed=None, listed_methods_applicable=None, other_methods_deemed_appropriate=None, other_procedures_tested=None, other_procedures_proven_at_least_equal=None):
    """Review VII-3.1 for one survey plan, including mixed method plans."""
    if listed_methods is not None:
        if isinstance(listed_methods, str):
            raise ValueError('listed_methods must be a collection of method identifiers')
        listed_methods = tuple(listed_methods)
        if any((method not in LISTED_METHODS for method in listed_methods)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.app_vii_leak_tests:24:29'))
    listed_used = None if listed_methods is None else bool(listed_methods)
    any_method_used = _absence(_both_conditions(_absence(listed_used), _absence(other_methods_used)))
    checks = (('survey_method_selected', True, any_method_used), ('written_procedures_followed', any_method_used, written_procedures_followed), ('listed_methods_applicable', listed_used, listed_methods_applicable), ('other_methods_deemed_appropriate', other_methods_used, other_methods_deemed_appropriate), ('other_procedures_tested', other_methods_used, other_procedures_tested), ('other_procedures_proven_at_least_equal', other_methods_used, other_procedures_proven_at_least_equal))
    return tuple((_work_control_finding(field, 'VII-3.1', applies, value, page=188) for field, applies, value in checks))

def review_surface_survey(*, detector_threshold_ppm=None, detector_capability_at_all_points=None, continuous_sampling=None, buried=None, at_or_near_ground=None, height_limit_practical=None, maximum_sampling_height_in=None, under_pavement=None, pavement_vent_locations_sampled=None, adjacent_to_exposed_piping=None, speed_allows_adequate_sampling=None, intakes_at_likely_vent_locations=None, facility_location_considered=None, adverse_conditions_considered=None):
    """See the public API and extraction documentation."""
    detector = _measurement(detector_threshold_ppm, 'detector threshold ppm in air', 0)
    height = _measurement(maximum_sampling_height_in, 'maximum sampling height in inches', 0)
    checks = (('detector_threshold_at_most_50_ppm', 'VIII-3.2.1', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:52:60'), True, None if detector is None else detector <= _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:53:51')), ('detector_capability_at_all_points', 'VIII-3.2.1', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:54:60'), True, detector_capability_at_all_points), ('continuous_sampling', 'VIII-3.2.1', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:55:46'), True, continuous_sampling), ('at_or_near_ground', 'VIII-3.2.1', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:56:44'), buried, at_or_near_ground), ('height_at_most_2_in', 'VII-3.2.2', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:57:45'), _both_conditions(buried, height_limit_practical), None if height is None else height <= _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:58:47')), ('pavement_vent_locations_sampled', 'VII-3.2.2', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:59:57'), _both_conditions(buried, under_pavement), pavement_vent_locations_sampled), ('adjacent_to_exposed_piping', 'VII-3.2.2', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:61:52'), _absence(buried), adjacent_to_exposed_piping), ('speed_allows_adequate_sampling', 'VII-3.2.3', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:62:56'), True, speed_allows_adequate_sampling), ('intakes_at_likely_vent_locations', 'VII-3.2.3', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:63:58'), True, intakes_at_likely_vent_locations), ('facility_location_considered', 'VII-3.2.3', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:64:54'), True, facility_location_considered), ('adverse_conditions_considered', 'VII-3.2.3', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:65:55'), True, adverse_conditions_considered))
    return tuple((_work_control_finding(field, clause, applies, value, page=page) for field, clause, page, applies, value in checks))

def review_subsurface_survey(*, length_unit, detector_threshold_percent=None, lateral_offset=None, building_wall_distance=None, sample_spacing=None, sample_points_as_close_as_possible=None, required_locations_sampled=None, sampling_depth_adequate=None, additional_sample_points_needed=None, additional_sample_points_provided=None):
    """Review the maximum spacing using the printed values in one length unit."""
    limits = _piping_reference('b3112.app_vii_leak_tests:75:13')
    if length_unit not in limits:
        raise ValueError('length_unit must be ft or m')
    from fractions import Fraction
    lateral_limit, spacing_floor, spacing_cap = map(Fraction, limits[length_unit])
    detector = _measurement(detector_threshold_percent, 'detector threshold percent in air', 0)
    offset = _measurement(lateral_offset, 'lateral offset', 0)
    wall = _measurement(building_wall_distance, 'building wall distance', 0)
    spacing = _measurement(sample_spacing, 'sample spacing', 0)
    spacing_limit = None if wall is None else max(spacing_floor, min(2 * wall, spacing_cap))
    checks = (('detects_half_percent_hydrogen_in_air', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:89:49'), True, None if detector is None else detector <= Fraction(_piping_reference_rc3('rc3:b3112.app_vii_leak_tests:89:111'), _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:89:114'))), ('lateral_offset_within_limit', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:90:40'), True, None if offset is None else offset <= lateral_limit), ('longitudinal_spacing_within_limit', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:91:46'), True, None if None in (spacing, spacing_limit) else spacing <= spacing_limit), ('sample_points_as_close_as_possible', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:92:47'), True, sample_points_as_close_as_possible), ('required_locations_sampled', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:93:39'), True, required_locations_sampled), ('sampling_depth_adequate', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:94:36'), True, sampling_depth_adequate), ('additional_sample_points_provided', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:95:46'), additional_sample_points_needed, additional_sample_points_provided))
    return tuple((_work_control_finding(field, 'VII-3.3.' + suffix, applies, value, page=189) for field, suffix, applies, value in checks))

def review_vegetation_survey(*, adequate_growth=None, soil_moisture_abnormally_high=None, vegetation_dormant=None, accelerated_growth=None, indications_evaluated_with_detector=None, visibility_adequate=None, travel_speed_factors_considered=None, inadequate_growth_locations_present=None, other_acceptable_methods_used=None):
    checks = (('adequate_growth', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:108:28'), True, adequate_growth), ('soil_moisture_suitable', '3(a)', True, _absence(soil_moisture_abnormally_high)), ('vegetation_not_dormant', '3(b)', True, _absence(vegetation_dormant)), ('vegetation_not_in_accelerated_growth', '3(c)', True, _absence(accelerated_growth)), ('indications_evaluated_with_detector', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:112:48'), True, indications_evaluated_with_detector), ('visibility_adequate', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:113:32'), True, visibility_adequate), ('travel_speed_factors_considered', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:114:44'), True, travel_speed_factors_considered), ('other_acceptable_methods_used', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:115:42'), inadequate_growth_locations_present, other_acceptable_methods_used))
    return tuple((_work_control_finding(field, 'VII-3.4.' + suffix, applies, value, page=189) for field, suffix, applies, value in checks))

def _absence(value):
    if value is not None and type(value) is not bool:
        raise ValueError('Condition must be bool or None')
    return None if value is None else not value

def review_ultrasonic_test(*, exposed_piping=None, instrument_suitable_for_pressure=None, line_pressure_considered=None, surrounding_objects_considered=None, leak_frequency_considered=None, background_equipment_assessed=None, entire_area_scanned=None, indications_found=None, indications_verified_or_pinpointed_by_other_method=None, full_scale_background_at_midrange_gain=None, alternative_method_used=None):
    checks = (('exposed_piping', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:134:27'), True, exposed_piping), ('instrument_suitable_for_pressure', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:135:45'), True, instrument_suitable_for_pressure), ('line_pressure_considered', '2(a)', True, line_pressure_considered), ('surrounding_objects_considered', '2(b)', True, surrounding_objects_considered), ('leak_frequency_considered', '2(c)', True, leak_frequency_considered), ('background_equipment_assessed', '2(d)', True, background_equipment_assessed), ('entire_area_scanned', '2(d)', True, entire_area_scanned), ('indications_verified_or_pinpointed_by_other_method', '2(d)', indications_found, indications_verified_or_pinpointed_by_other_method), ('alternative_method_used', _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:143:36'), full_scale_background_at_midrange_gain, alternative_method_used))
    return tuple((_work_control_finding(field, 'VII-3.7.' + suffix, applies, value, page=190) for field, suffix, applies, value in checks))

def review_pressure_drop_test(*, segment_isolated_before_test=None, existing_facility_tested_solely_for_leaks=None, test_pressure=None, operating_pressure=None, medium=None, duration_sufficient=None, test_volume_considered=None, medium_temperature_stabilization_considered=None, instrument_sensitivity_considered=None, used_only_to_establish_leak_presence=None):
    """See the public API and extraction documentation."""
    if medium not in (None, 'hydrogen', 'inert_gas', 'water', 'other'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_vii_leak_tests:157:25'))
    test = _measurement(test_pressure, _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:158:39'), 0)
    operating = _measurement(operating_pressure, _piping_reference_rc3('rc3:b3112.app_vii_leak_tests:159:49'), 0)
    checks = (('segment_isolated_before_test', '', True, segment_isolated_before_test), ('test_pressure_at_least_operating_pressure', '(a)', existing_facility_tested_solely_for_leaks, None if None in (test, operating) else test >= operating), ('test_medium_permitted', '(b)', True, None if medium is None else medium != 'other'), ('duration_sufficient', '(c)', True, duration_sufficient), ('test_volume_considered', '(c)(1)', True, test_volume_considered), ('medium_temperature_stabilization_considered', '(c)(2)', True, medium_temperature_stabilization_considered), ('instrument_sensitivity_considered', '(c)(3)', True, instrument_sensitivity_considered), ('used_only_to_establish_leak_presence', '(d)', True, used_only_to_establish_leak_presence))
    return tuple((_work_control_finding(field, 'VII-3.5.2' + suffix, applies, value, page=189) for field, suffix, applies, value in checks))

def review_bubble_leak_test(*, exposed_piping=None, adequately_cleaned=None, completely_coated_with_solution=None, compatibility_established_by_investigation_or_test=None, tie_in_or_leak_repair_outside_pressure_test=None):
    """Check conditions for the selected exposed-piping test."""
    tie_in = tie_in_or_leak_repair_outside_pressure_test
    permitted = _absence(_both_conditions(_absence(exposed_piping), _absence(tie_in)))
    prep_applies = True if tie_in is True else exposed_piping
    checks = (('exposed_piping', 'VII-3.6.1', tie_in is not True, exposed_piping), ('adequately_cleaned', 'VII-3.6.2', prep_applies, adequately_cleaned), ('completely_coated_with_solution', 'VII-3.6.2', prep_applies, completely_coated_with_solution), ('compatibility_established_by_investigation_or_test', 'VII-3.6.2', True, compatibility_established_by_investigation_or_test))
    if tie_in_or_leak_repair_outside_pressure_test is not None:
        checks += (('listed_bubble_test_use', 'VII-3.6.3', True, permitted),)
    return tuple((_work_control_finding(field, clause, applies, value, page=190 if clause == 'VII-3.6.3' else 189) for field, clause, applies, value in checks))
