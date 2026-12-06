"""Maintenance evidence under GR-5.11."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .gr52_operations import _both_conditions, _work_control_finding
from .ip106_hydrostatic import _number

def review_valve_maintenance(*, valve_kind, emergency_operation_required=None, needed_for_safe_distribution_operation=None, outside_shutoff_serves_public_assembly=None, hydrogen_service=None, maximum_service_interval_months=None, examined_periodically=None, partial_operation_performed=None, checked_and_serviced=None, service_frequency_adequate=None, lubrication_needed=None, lubricated=None, valve_alignment_checked=None, box_or_vault_used=None, interfering_debris_removed=None, accessibility_checked=None, debris_checked=None, unsatisfactory_conditions_found=None, unsatisfactory_conditions_corrected=None, written_servicing_procedures_followed_by_trained_personnel=None, accurate_system_maps_available=None, security_as_required=None, maintenance_training_program_available=None, written_contingency_plans_available=None, emergency_hazard_training_provided=None, emergency_tools_and_equipment_provided=None, location_records_maintained=None, location_records_accessible_to_responders=None, accidental_operation_precautions_taken=None, employee_and_public_accidental_operation_considered=None, publicly_accessible_aboveground=None, publicly_accessible_vault=None, valve_locked=None, valve_identified=None, maximum_partial_operation_interval_months=None):
    """Review one valve category and its associated program evidence."""
    interval_ok = None
    if maximum_service_interval_months is not None:
        interval_ok = _number(maximum_service_interval_months, 'maximum service interval', positive=True) <= 12
    if valve_kind == 'piping_or_transportation':
        partial_interval_ok = interval_ok
        if maximum_partial_operation_interval_months is not None:
            partial_interval_ok = _number(maximum_partial_operation_interval_months, 'maximum partial operation interval', positive=True) <= 12
        applies = emergency_operation_required
        subsection = '.1'
        checks = (('examined_periodically', _piping_reference_rc3('rc3:b3112.gr511_valves:35:38'), applies, examined_periodically, False), ('annual_partial_operation', _piping_reference_rc3('rc3:b3112.gr511_valves:36:41'), applies, _both_conditions(partial_operation_performed, partial_interval_ok), False), ('written_servicing_procedures_followed_by_trained_personnel', '.1(a)(1)', applies, written_servicing_procedures_followed_by_trained_personnel, False), ('accurate_system_maps_available', '.1(a)(2)', applies, accurate_system_maps_available, False), ('security_as_required', '.1(a)(3)', applies, security_as_required, False), ('maintenance_training_program_available', '.1(a)(4)', applies, maintenance_training_program_available, False), ('written_contingency_plans_available', '.1(b)(1)', applies, written_contingency_plans_available, False), ('emergency_hazard_training_provided', '.1(b)(2)', applies, emergency_hazard_training_provided, False), ('emergency_tools_and_equipment_provided', '.1(b)(3)', applies, emergency_tools_and_equipment_provided, False))
    elif valve_kind in ('distribution', 'service_line'):
        distribution = valve_kind == 'distribution'
        applies = needed_for_safe_distribution_operation if distribution else outside_shutoff_serves_public_assembly
        subsection = '.2' if distribution else '.3'
        checks = (('checked_and_serviced', subsection, applies, checked_and_serviced, False), ('service_frequency_adequate', subsection, applies, service_frequency_adequate, False), ('annual_hydrogen_service_interval', subsection, _both_conditions(applies, hydrogen_service), interval_ok, False), ('lubricated_when_needed', subsection, _both_conditions(applies, lubrication_needed), lubricated, False), ('valve_alignment_checked', subsection, applies, valve_alignment_checked, False))
        box_applies = _both_conditions(applies, box_or_vault_used)
        if distribution:
            checks += (('interfering_debris_removed', _piping_reference_rc3('rc3:b3112.gr511_valves:58:54'), box_applies, interfering_debris_removed, False),)
        else:
            checks += (('accessibility_checked', _piping_reference_rc3('rc3:b3112.gr511_valves:61:42'), applies, accessibility_checked, False), ('debris_checked', _piping_reference_rc3('rc3:b3112.gr511_valves:62:35'), box_applies, debris_checked, False), ('unsatisfactory_conditions_corrected', _piping_reference_rc3('rc3:b3112.gr511_valves:63:56'), _both_conditions(applies, unsatisfactory_conditions_found), unsatisfactory_conditions_corrected, False))
    else:
        raise ValueError('Unknown GR-5.11 valve kind')
    if subsection != '.3':
        checks += (('location_records_maintained', _piping_reference_rc3('rc3:b3112.gr511_valves:70:44'), applies, location_records_maintained, False), ('location_records_accessible_to_responders', _piping_reference_rc3('rc3:b3112.gr511_valves:71:58'), applies, location_records_accessible_to_responders, False), ('accidental_operation_precautions_taken', _piping_reference_rc3('rc3:b3112.gr511_valves:72:55'), applies, accidental_operation_precautions_taken, False), ('employee_and_public_accidental_operation_considered', _piping_reference_rc3('rc3:b3112.gr511_valves:73:68'), applies, employee_and_public_accidental_operation_considered, True), ('publicly_accessible_aboveground_valve_locked', '.5(a)', _both_conditions(applies, publicly_accessible_aboveground), valve_locked, True), ('publicly_accessible_vault_valve_locked', '.5(b)', _both_conditions(applies, publicly_accessible_vault), valve_locked, True), ('valve_identified', '.5(c)', applies, valve_identified, True))
    return tuple((_work_control_finding(field, 'GR-5.11' + paragraph, active, value, advisory=advisory, page=77 if field == 'examined_periodically' else 78) for field, paragraph, active, value, advisory in checks))
