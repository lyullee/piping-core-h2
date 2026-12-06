"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .gr52_operations import _both_conditions, _work_control_finding
from .ip107_109_leak_tests import PressureUnit, _preliminary_pressure
from .pl1_scope import _measurement

def review_yield_pressure_plot(*, plot_started_low_enough=None, observations_frequent_enough=None, hand_plot=None, pump_strokes_counted=None, baseline_volume_per_pressure=None, observations=(), atmospheric_fill_volume=None, post_deviation_readings=(), peak_hoop_stress_percent_smys=None, pressure_control_method=None, peak_test_pressure=None, actual_yield_strength_used=None, actual_yield_strength_use_permitted=None):
    """See the public API and extraction documentation."""
    baseline = _measurement(baseline_volume_per_pressure, 'baseline_volume_per_pressure', 0)
    hoop_stress = _measurement(peak_hoop_stress_percent_smys, 'peak hoop stress percent SMYS', 0)
    peak_pressure = _measurement(peak_test_pressure, 'peak test pressure', 0)
    if pressure_control_method not in (None, 'double_rate', 'added_volume'):
        raise ValueError('pressure_control_method must be double_rate or added_volume')
    if baseline == 0:
        raise ValueError('baseline_volume_per_pressure must be positive')
    previous_pressure = None
    candidate_pressure = None
    double_rate_bounds = None
    for end_pressure, pressure_rise, added_volume in observations:
        end = _measurement(end_pressure, 'end_pressure', 0)
        rise = _measurement(pressure_rise, 'pressure_rise', 0)
        volume = _measurement(added_volume, 'added_volume', 0)
        if None in (end, rise, volume) or rise == 0 or rise > end:
            raise ValueError('Observation requires a valid pressure interval and volume')
        if previous_pressure is not None and end - rise < previous_pressure:
            raise ValueError('Pressure intervals must be ordered and nonoverlapping')
        previous_pressure = end
        if candidate_pressure is None and baseline is not None and (volume >= 2 * baseline * rise):
            candidate_pressure = end
            double_rate_bounds = (end - rise, end)
    fill = _measurement(atmospheric_fill_volume, 'atmospheric_fill_volume', 0)
    if fill == 0:
        raise ValueError('atmospheric_fill_volume must be positive')
    added_volume_limit = None if fill is None else fill / 500
    limit_pressure_bounds = None
    previous = None
    for pressure, cumulative_volume in post_deviation_readings:
        pressure = _measurement(pressure, 'post-deviation pressure', 0)
        cumulative_volume = _measurement(cumulative_volume, 'post-deviation cumulative volume', 0)
        if pressure is None or cumulative_volume is None:
            raise ValueError('A post-deviation reading requires pressure and cumulative volume')
        if previous is None:
            if cumulative_volume != 0:
                raise ValueError('The first post-deviation reading must anchor the deviation at zero volume')
        elif pressure < previous[0] or cumulative_volume < previous[1]:
            raise ValueError('Post-deviation pressure and cumulative volume must be nondecreasing')
        if limit_pressure_bounds is None and added_volume_limit is not None and (cumulative_volume >= added_volume_limit):
            lower = pressure if cumulative_volume == added_volume_limit else previous[0]
            limit_pressure_bounds = (lower, pressure)
        previous = (pressure, cumulative_volume)
    checks = (('plot_started_low_enough', True, plot_started_low_enough), ('observations_frequent_enough', True, observations_frequent_enough), ('pump_strokes_counted', hand_plot, pump_strokes_counted))
    findings = tuple((_work_control_finding(field, 'C-2.8.1', applies, value, advisory=True, page=245) for field, applies, value in checks))
    if actual_yield_strength_used is not None or actual_yield_strength_use_permitted is not None:
        findings += (_work_control_finding('actual_yield_strength_use_permitted', 'C-2.8', actual_yield_strength_used, actual_yield_strength_use_permitted, page=_piping_reference_rc3('rc3:b3112.app_c_proof_testing:75:54')),)
    if any((value is not None for value in (hoop_stress, pressure_control_method, peak_pressure))):
        applies = None if hoop_stress is None else hoop_stress > 100
        bounds = {'double_rate': double_rate_bounds, 'added_volume': limit_pressure_bounds}.get(pressure_control_method)
        clause = {'double_rate': 'C-2.8.3(a)', 'added_volume': 'C-2.8.3(b)'}.get(pressure_control_method, 'C-2.8.3')
        within_limit = None
        if peak_pressure is not None and bounds is not None:
            lower, upper = bounds
            if peak_pressure <= lower:
                within_limit = True
            elif peak_pressure > upper:
                within_limit = False
        findings += (_work_control_finding('peak_test_pressure_within_selected_limit', clause, applies, within_limit, page=_piping_reference_rc3('rc3:b3112.app_c_proof_testing:91:71')),)
    return {'findings': findings, 'first_recorded_double_rate_pressure': candidate_pressure, 'double_rate_pressure_bounds': double_rate_bounds, 'baseline_volume_per_pressure': baseline, 'post_deviation_added_volume_limit': added_volume_limit, 'post_deviation_limit_pressure_bounds': limit_pressure_bounds}

def review_pneumatic_pressure(*, unit: PressureUnit, maop=None, test_pressure=None, location_class=None, peak_hoop_stress_percent_smys=None, relief_device_provided=None, relief_set_pressure=None, nonparticipants_excluded=None, preliminary_check_pressure=None):
    """Review the recorded pressures and stress using one gauge-pressure unit."""
    if not isinstance(unit, PressureUnit):
        raise ValueError('unit must be a PressureUnit')
    if location_class is not None and (type(location_class) is not int or location_class not in _piping_reference('b3112.app_c_proof_testing:108:96')):
        raise ValueError('location_class must be 1 through 4')
    operating = _measurement(maop, 'maop', 0)
    test = _measurement(test_pressure, 'test_pressure', 0)
    stress = _measurement(peak_hoop_stress_percent_smys, 'peak hoop stress percent SMYS', 0)
    relief = _measurement(relief_set_pressure, 'relief_set_pressure', 0)
    preliminary = _measurement(preliminary_check_pressure, 'preliminary_check_pressure', 0)
    stress_limit = None if location_class is None else 40 if location_class == 4 else 50
    nominal = None if operating is None else 11 * operating / 10
    relief_limit = None if test is None else test + min(345 if unit is PressureUnit.KPA else 50, test / 10)
    preliminary_target = None if test is None else _preliminary_pressure(test, unit)
    checks = (('nonparticipants_excluded', 'C-3.1', None if stress is None else stress > _piping_reference_rc3('rc3:b3112.app_c_proof_testing:122:83'), nonparticipants_excluded), ('relief_device_provided', 'C-3.2', True, relief_device_provided), ('relief_set_pressure_within_limit', 'C-3.2', relief_device_provided, None if None in (relief, relief_limit) else relief <= relief_limit), ('peak_hoop_stress_within_limit', 'C-3.3', True, None if None in (stress, stress_limit) else stress <= stress_limit), ('preliminary_check_at_target_pressure', 'C-3.4', True, None if None in (preliminary, preliminary_target) else preliminary == preliminary_target))
    findings = tuple((_work_control_finding(field, clause, applies, value, page=245) for field, clause, applies, value in checks))
    return {'findings': findings, 'unit': unit, 'nominal_test_pressure': nominal, 'maximum_relief_set_pressure': relief_limit, 'preliminary_check_target': preliminary_target, 'maximum_hoop_stress_percent_smys': stress_limit}

def review_pneumatic_procedure(*, unit: PressureUnit, test_medium=None, brittle_failure_precautions_taken=None, test_temperature_considered_in_material_selection=None, gradual_initial_pressurization=None, preliminary_check_performed=None, joints_examined_at_preliminary_check=None, gradually_increased_in_steps=None, each_step_held_to_equalize_strains=None, test_pressure_reached=None, design_pressure=None, leak_examination_pressure=None, pressure_reduced_before_leak_examination=None):
    """See the public API and extraction documentation."""
    if not isinstance(unit, PressureUnit):
        raise ValueError('unit must be a PressureUnit')
    if test_medium is not None and test_medium not in ('air', 'inert_gas', 'other'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.app_c_proof_testing:150:25'))
    design = _measurement(design_pressure, 'design_pressure', 0)
    examination = _measurement(leak_examination_pressure, 'leak_examination_pressure', 0)
    at_design = None if None in (design, examination) else examination == design
    checks = (('test_medium_is_air_or_inert_gas', 'C-3.1', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:155:53'), None if test_medium is None else test_medium in ('air', 'inert_gas')), ('brittle_failure_precautions_taken', 'C-3.1', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:157:55'), brittle_failure_precautions_taken), ('test_temperature_considered_in_material_selection', 'C-3.1', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:158:71'), test_temperature_considered_in_material_selection), ('gradual_initial_pressurization', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:160:52'), gradual_initial_pressurization), ('preliminary_check_performed', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:161:49'), preliminary_check_performed), ('joints_examined_at_preliminary_check', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:162:58'), joints_examined_at_preliminary_check), ('gradually_increased_in_steps', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:163:50'), gradually_increased_in_steps), ('each_step_held_to_equalize_strains', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:164:56'), each_step_held_to_equalize_strains), ('test_pressure_reached', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:165:43'), test_pressure_reached), ('pressure_reduced_before_leak_examination', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:166:62'), pressure_reduced_before_leak_examination), ('leak_examination_at_design_pressure', 'C-3.4', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:167:57'), at_design))
    return tuple((_work_control_finding(field, clause, True, value, page=page) for field, clause, page, value in checks))

def review_pneumatic_records(*, retained_for_useful_life=None, medium_recorded=None, pressure_recorded=None, duration_recorded=None, date_recorded=None, pressure_chart_and_log_retained=None, test_personnel_and_operator_identified=None, contractor_used=None, contractor_identified=None, environmental_factors_recorded=None, manufacturers_recorded=None, pipe_specifications_recorded=None, test_section_contents_identified=None, leaks_or_failures_occurred=None, leaks_failures_and_disposition_recorded=None, records_reviewed_for_code_compliance=None, record=None, assessed_on=None, attachment_root=None):
    """Review C-3.5 record contents, retention and review evidence."""
    if record is not None:
        legacy = {key: value for key, value in locals().items() if key not in ('record', 'assessed_on', 'attachment_root')}
        if any((value is not None for value in legacy.values())):
            raise ValueError('Structured record and legacy record flags are mutually exclusive')
        from .proof_records import review_proof_record
        return review_proof_record(record, method='pneumatic', assessed_on=assessed_on, attachment_root=attachment_root).findings
    if assessed_on is not None or attachment_root is not None:
        raise ValueError('Calendar/attachment review requires a structured record')
    checks = (('retained_for_useful_life', 'a', True, retained_for_useful_life), ('medium_recorded', 'a(1)', True, medium_recorded), ('pressure_recorded', 'a(2)', True, pressure_recorded), ('duration_recorded', 'a(3)', True, duration_recorded), ('date_recorded', 'a(4)', True, date_recorded), ('pressure_chart_and_log_retained', 'a(5)', True, pressure_chart_and_log_retained), ('test_personnel_and_operator_identified', 'a(6)', True, test_personnel_and_operator_identified), ('contractor_identified', 'a(6)', contractor_used, contractor_identified), ('environmental_factors_recorded', 'a(7)', True, environmental_factors_recorded), ('manufacturers_recorded', 'a(8)', True, manufacturers_recorded), ('pipe_specifications_recorded', 'a(9)', True, pipe_specifications_recorded), ('test_section_contents_identified', 'a(10)', True, test_section_contents_identified), ('leaks_failures_and_disposition_recorded', 'a(11)', leaks_or_failures_occurred, leaks_failures_and_disposition_recorded), ('records_reviewed_for_code_compliance', 'b', True, records_reviewed_for_code_compliance))
    return tuple((_work_control_finding(field, f'C-3.5({item[0]}){item[1:]}', applies, value, advisory=item[0] == 'a', page=246) for field, item, applies, value in checks))

def review_hydrostatic_hold_and_records(*, leakage_indicated_during_hold=None, leak_repaired=None, new_hold_started=None, new_hold_at_full_test_pressure=None, pressure_volume_plot_applicable=None, pressure_volume_plot_retained=None, high_and_low_elevation_pressures_recorded=None, pressure_measurement_elevation_recorded=None, record=None, assessed_on=None, attachment_root=None, **common_records):
    """Review the C-2.9 retest and the C-2.10 records."""
    findings = list(_hydrostatic_retest_findings(leakage_indicated_during_hold=leakage_indicated_during_hold, leak_repaired=leak_repaired, new_hold_started=new_hold_started, new_hold_at_full_test_pressure=new_hold_at_full_test_pressure))
    if record is not None:
        if common_records or any((value is not None for value in (pressure_volume_plot_applicable, pressure_volume_plot_retained, high_and_low_elevation_pressures_recorded, pressure_measurement_elevation_recorded))):
            raise ValueError('Structured record and legacy record flags are mutually exclusive')
        from .proof_records import review_proof_record
        return (*findings, *review_proof_record(record, method='hydrostatic', assessed_on=assessed_on, attachment_root=attachment_root).findings)
    if assessed_on is not None or attachment_root is not None:
        raise ValueError('Calendar/attachment review requires a structured record')
    for finding in review_pneumatic_records(**common_records):
        item = finding.clause.removeprefix('C-3.5')
        if item.startswith('(a)('):
            number = int(item[4:-1])
            if number >= 6:
                item = f'(a)({number + 3})'
        findings.append(type(finding)(finding.field, 'C-2.10' + item, finding.status, 245))
    for field, item, applies, value in (('pressure_volume_plot_retained', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:235:42'), pressure_volume_plot_applicable, pressure_volume_plot_retained), ('high_and_low_elevation_pressures_recorded', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:236:54'), True, high_and_low_elevation_pressures_recorded), ('pressure_measurement_elevation_recorded', _piping_reference_rc3('rc3:b3112.app_c_proof_testing:237:52'), True, pressure_measurement_elevation_recorded)):
        findings.append(_work_control_finding(field, f'C-2.10(a)({item})', applies, value, advisory=True, page=245))
    return tuple(findings)

def _hydrostatic_retest_findings(*, leakage_indicated_during_hold=None, leak_repaired=None, new_hold_started=None, new_hold_at_full_test_pressure=None):
    retest_required = _both_conditions(leakage_indicated_during_hold, leak_repaired)
    return (_work_control_finding('new_hold_started', 'C-2.9', retest_required, new_hold_started, page=_piping_reference_rc3('rc3:b3112.app_c_proof_testing:246:99')), _work_control_finding('new_hold_at_full_test_pressure', 'C-2.9', _both_conditions(retest_required, new_hold_started), new_hold_at_full_test_pressure, page=_piping_reference_rc3('rc3:b3112.app_c_proof_testing:249:67')))

def review_pressurization(*, anticipated_test_pressure_psig=None, initial_hold_pressure_psig=None, people_and_property_safety_addressed=None, nonparticipants_excluded=None, initial_hold_adequate_for_major_leak_check=None, pressure_monitored_during_initial_hold=None, test_section_checked_for_leakage=None, major_leaks_found=None, major_leaks_repaired=None, uniform_pressurization_after_initial_hold=None, pressure_volume_deviation_monitored=None, final_hold_started=None, test_pressure_reached_and_stabilized=None):
    """Review C-1 safety and C-2.7 pressurization evidence for one section."""
    target = _measurement(anticipated_test_pressure_psig, _piping_reference_rc3('rc3:b3112.app_c_proof_testing:262:58'), 0)
    initial = _measurement(initial_hold_pressure_psig, 'initial hold pressure in psig', 0)
    exclusion_applies = None if target is None else target > 400
    initial_limit_met = None if target is None or initial is None else 5 * initial <= 4 * target
    checks = (('people_and_property_safety_addressed', 'C-1', True, people_and_property_safety_addressed), ('nonparticipants_excluded', 'C-1', exclusion_applies, nonparticipants_excluded), ('initial_hold_pressure_at_most_80_percent', 'C-2.7(a)', True, initial_limit_met), ('initial_hold_adequate_for_major_leak_check', 'C-2.7(a)', True, initial_hold_adequate_for_major_leak_check), ('pressure_monitored_during_initial_hold', 'C-2.7(b)', True, pressure_monitored_during_initial_hold), ('test_section_checked_for_leakage', 'C-2.7(b)', True, test_section_checked_for_leakage), ('major_leaks_repaired', 'C-2.7(b)', major_leaks_found, major_leaks_repaired), ('uniform_pressurization_after_initial_hold', 'C-2.7(c)', True, uniform_pressurization_after_initial_hold), ('pressure_volume_deviation_monitored', 'C-2.7(c)', True, pressure_volume_deviation_monitored), ('test_pressure_reached_and_stabilized', 'C-2.7(d)', final_hold_started, test_pressure_reached_and_stabilized))
    return tuple((_work_control_finding(field, clause, applies, value, page=244) for field, clause, applies, value in checks))

def review_test_preparation(*, test_site_elevation_known=None, high_point_elevation_known=None, low_point_elevation_known=None, water_source_selected_in_advance=None, disposal_sites_selected_in_advance=None, water_use_and_disposal_regulations_checked=None, disposal_impacts_addressed=None, freeze_point_depressants_used=None, depressants_handled_with_caution=None, depressant_disposal_planned=None, depressant_disposal_executed_as_planned=None, filling_continuous=None, squeegees_or_spheres_used=None, fill_progress_metered_and_calculated=None, temperature_stabilization_needed=None, temperature_stabilization_provided=None, test_medium_heating_needed=None, test_medium_heated=None, freeze_point_depressants_needed=None):
    """Review C-2.1 through C-2.4 planning and filling evidence."""
    checks = (('test_site_elevation_known', 'C-2.1', True, test_site_elevation_known, False), ('high_point_elevation_known', 'C-2.1', True, high_point_elevation_known, False), ('low_point_elevation_known', 'C-2.1', True, low_point_elevation_known, False), ('water_source_selected_in_advance', 'C-2.2', True, water_source_selected_in_advance, True), ('disposal_sites_selected_in_advance', 'C-2.2', True, disposal_sites_selected_in_advance, True), ('water_use_and_disposal_regulations_checked', 'C-2.2', True, water_use_and_disposal_regulations_checked, True), ('disposal_impacts_addressed', 'C-2.2', True, disposal_impacts_addressed, True), ('depressants_handled_with_caution', 'C-2.3', freeze_point_depressants_used, depressants_handled_with_caution, True), ('depressant_disposal_planned', 'C-2.3', freeze_point_depressants_used, depressant_disposal_planned, False), ('depressant_disposal_executed_as_planned', 'C-2.3', freeze_point_depressants_used, depressant_disposal_executed_as_planned, False), ('filling_continuous', 'C-2.4', True, filling_continuous, True), ('squeegees_or_spheres_used', 'C-2.4', True, squeegees_or_spheres_used, True), ('fill_progress_metered_and_calculated', 'C-2.4', True, fill_progress_metered_and_calculated, True), ('temperature_stabilization_provided', 'C-2.4', temperature_stabilization_needed, temperature_stabilization_provided, True))
    checks += (('test_medium_heated', 'C-2.3', test_medium_heating_needed, test_medium_heated, True), ('freeze_point_depressants_used', 'C-2.3', freeze_point_depressants_needed, freeze_point_depressants_used, True))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=advisory, page=244) for field, clause, applies, value, advisory in checks))

def review_test_equipment(*, anticipated_maximum_test_pressure=None, pump_pressure_rating=None, test_head_design_pressure=None, piping_design_pressure=None, minimum_hose_pressure_rating=None, minimum_valve_pressure_rating=None, pump_flow_capacity_adequate=None, equipment_inspected_before_test=None, equipment_condition_satisfactory=None):
    """See the public API and extraction documentation."""
    maximum = _measurement(anticipated_maximum_test_pressure, _piping_reference_rc3('rc3:b3112.app_c_proof_testing:331:62'), 0)
    findings = []
    for field, value, clause in (('pump_pressure_rating', pump_pressure_rating, 'C-2.5'), ('test_head_design_pressure', test_head_design_pressure, 'C-2.6'), ('piping_design_pressure', piping_design_pressure, 'C-2.6'), ('minimum_hose_pressure_rating', minimum_hose_pressure_rating, 'C-2.6'), ('minimum_valve_pressure_rating', minimum_valve_pressure_rating, 'C-2.6')):
        rating = _measurement(value, field, 0)
        adequate = None
        if rating is not None and maximum is not None:
            adequate = rating > maximum if clause == 'C-2.5' else rating >= maximum
        findings.append(_work_control_finding(field, clause, True, adequate, page=244))
    findings.extend((_work_control_finding(field, clause, True, value, advisory=True, page=244) for field, clause, value in (('pump_flow_capacity_adequate', 'C-2.5', pump_flow_capacity_adequate), ('equipment_inspected_before_test', 'C-2.6', equipment_inspected_before_test), ('equipment_condition_satisfactory', 'C-2.6', equipment_condition_satisfactory))))
    return tuple(findings)
