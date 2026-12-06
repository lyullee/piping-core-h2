"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .gr52_operations import _both_conditions, _work_control_finding
from .ip106_hydrostatic import _number

def review_distribution_abandonment(*, inactive_facility_abandonment_plan=None, abandoned_in_place=None, physically_disconnected=None, applicable_open_ends_sealed=None, purge_need_considered=None, combustion_hazard_eliminated=None, remaining_hydrogen_volume_verified_nonhazardous=None, purged_with_air=None, no_combustible_mixture_after_air_purge=None, cathodic_protection_effects_considered=None, service_line_abandoned_from_active_main=None, disconnected_as_close_to_main_as_practicable=None, valves_left_in_segment=None, remaining_valves_closed=None, long_segment_with_few_valves=None, interval_plugging_considered=None, above_grade_equipment_or_covers_present=None, above_grade_equipment_and_covers_removed=None, vault_or_valve_box_voids_present=None, voids_filled_with_compacted_backfill=None):
    """See the public API and extraction documentation."""
    clause = 'GR-5.22.1'
    checks = (('inactive_facility_abandonment_plan', '', True, inactive_facility_abandonment_plan, False), ('physically_disconnected', '(a)', abandoned_in_place, physically_disconnected, False), ('applicable_open_ends_sealed', '(a)', abandoned_in_place, applicable_open_ends_sealed, False), ('purge_need_considered', '(a)', abandoned_in_place, purge_need_considered, False), ('combustion_hazard_eliminated', '(a)', abandoned_in_place, combustion_hazard_eliminated, False), ('remaining_hydrogen_volume_verified_nonhazardous', '(a)', abandoned_in_place, remaining_hydrogen_volume_verified_nonhazardous, False), ('no_combustible_mixture_after_air_purge', '(a)', _both_conditions(abandoned_in_place, purged_with_air), no_combustible_mixture_after_air_purge, False), ('cathodic_protection_effects_considered', '(a)', abandoned_in_place, cathodic_protection_effects_considered, False), ('disconnected_as_close_to_main_as_practicable', '(c)', service_line_abandoned_from_active_main, disconnected_as_close_to_main_as_practicable, True), ('remaining_valves_closed', '(d)', valves_left_in_segment, remaining_valves_closed, True), ('interval_plugging_considered', '(d)', long_segment_with_few_valves, interval_plugging_considered, True), ('above_grade_equipment_and_covers_removed', '(e)', above_grade_equipment_or_covers_present, above_grade_equipment_and_covers_removed, False), ('voids_filled_with_compacted_backfill', '(e)', vault_or_valve_box_voids_present, voids_filled_with_compacted_backfill, False))
    return tuple((_work_control_finding(field, clause + suffix, applies, value, advisory=advisory, page=82) for field, suffix, applies, value, advisory in checks))

def review_distribution_maintenance_records(*, underground_distribution_piping_uncovered=None, bare_pipe_pitted_or_corroded=None, bare_pipe_surface_condition_recorded=None, corrosion_under_deteriorated_coating=None, pipe_surface_and_coating_condition_recorded=None, damaged_coating_found=None, damaged_coating_recorded=None, repairs_made=None, repairs_recorded=None, condition_records_analyzed_periodically=None, remedial_action_indicated=None, remedial_action_taken=None, remedial_action_recorded=None):
    """Review exposed-pipe records and followup under GR-5.22.4."""
    uncovered = underground_distribution_piping_uncovered
    checks = (('bare_pipe_surface_condition_recorded', '(a)(1)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:56:59'), _both_conditions(uncovered, bare_pipe_pitted_or_corroded), bare_pipe_surface_condition_recorded), ('pipe_surface_and_coating_condition_recorded', '(a)(2)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:58:66'), _both_conditions(uncovered, corrosion_under_deteriorated_coating), pipe_surface_and_coating_condition_recorded), ('damaged_coating_recorded', '(a)(3)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:60:47'), _both_conditions(uncovered, damaged_coating_found), damaged_coating_recorded), ('repairs_recorded', '(a)(4)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:62:39'), _both_conditions(uncovered, repairs_made), repairs_recorded), ('condition_records_analyzed_periodically', '(b)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:63:59'), True, condition_records_analyzed_periodically), ('remedial_action_taken', '(b)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:64:41'), remedial_action_indicated, remedial_action_taken), ('remedial_action_recorded', '(b)', _piping_reference_rc3('rc3:b3112.gr521_distribution_service:65:44'), remedial_action_indicated, remedial_action_recorded))
    return tuple((_work_control_finding(field, 'GR-5.22.4' + suffix, applies, value, page=page) for field, suffix, page, applies, value in checks))

def review_distribution_main_repair(*, hoop_stress_percent_smys=None, gr55_met=None, gr510_met=None):
    """See the public API and extraction documentation."""
    stress = None if hoop_stress_percent_smys is None else _number(hoop_stress_percent_smys, 'hoop stress percent')
    if stress is not None and stress < 0:
        raise ValueError('Hoop stress percent cannot be negative')
    applies = None if stress is None else stress >= 30
    return (_work_control_finding('gr55_repair_procedures_met', 'GR-5.21', applies, gr55_met, page=_piping_reference_rc3('rc3:b3112.gr521_distribution_service:78:95')), _work_control_finding('gr510_testing_and_examination_met', 'GR-5.21', applies, gr510_met, page=_piping_reference_rc3('rc3:b3112.gr521_distribution_service:79:103')))

def review_distribution_decommissioning(*, method, secured_valve=None, flow_blocking_fitting_installed=None, customer_piping_disconnected=None, open_ends_sealed=None):
    """Review one selected temporary customer disconnection method."""
    routes = {'secured_valve': ('(a)', (('secured_valve', secured_valve),)), 'mechanical_barrier': ('(b)', (('flow_blocking_fitting_installed', flow_blocking_fitting_installed),)), 'physical_disconnect': ('(c)', (('customer_piping_disconnected', customer_piping_disconnected), ('open_ends_sealed', open_ends_sealed)))}
    if method not in routes:
        raise ValueError('Unknown GR-5.22.2 disconnection method')
    suffix, checks = routes[method]
    return tuple((_work_control_finding(field, 'GR-5.22.2' + suffix, True, value, page=82) for field, value in checks))

def review_distribution_reinstatement(*, planned_work_service_line=None, portion_used_for_continuous_service=None, service_line_designed_installed_tested_and_maintained_to_code=None, tested_as_new_before_reinstatement=None, required_portion_tested_as_new_before_reconnection=None):
    """Review a facility or one planned-work service line portion."""
    exception_inputs = (portion_used_for_continuous_service, service_line_designed_installed_tested_and_maintained_to_code)
    if any((value is not None and type(value) is not bool for value in exception_inputs)):
        raise ValueError('Exception evidence must be bool or None')
    exempt = True if True in exception_inputs else None if None in exception_inputs else False
    general = None if planned_work_service_line is None else not planned_work_service_line
    planned_test = _both_conditions(planned_work_service_line, None if exempt is None else not exempt)
    clause = 'GR-5.22.3'
    return (_work_control_finding('tested_as_new_before_reinstatement', clause, general, tested_as_new_before_reinstatement, page=_piping_reference_rc3('rc3:b3112.gr521_distribution_service:114:71')), _work_control_finding('required_portion_tested_as_new_before_reconnection', clause, planned_test, required_portion_tested_as_new_before_reconnection, page=_piping_reference_rc3('rc3:b3112.gr521_distribution_service:116:87')))
