"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from datetime import date
from calendar import monthrange
from .pl25_thermal import _exact
from .gr52_operations import _work_control_finding

def _boolean_evidence(**values):
    for name, value in values.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')

def review_joining_construction_basis(*, process, stage, part, gr_requirements_applied=None, part_requirements_applied=None):
    """See the public API and extraction documentation."""
    if type(process) is not str or process not in ('welding', 'brazing'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr32_qualification:23:25'))
    if type(stage) is not str or stage not in ('qualification', 'production'):
        raise ValueError('stage must be qualification or production')
    if type(part) is not str or part not in ('IP', 'PL'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr32_qualification:27:25'))
    checks = (('gr_requirements_applied', gr_requirements_applied), (f'part_{part.lower()}_requirements_applied', part_requirements_applied))
    return tuple((_work_control_finding(field, 'GR-3.2', True, value, page=44) for field, value in checks))

@owned_record
@dataclass(frozen=True)
class QualificationCheck:
    field: str
    clause_id: str
    met: bool | None

def review_welding_process_requirements(*, welding_materials_met=None, test_sample_preheat_met=None, test_sample_pwht_met=None, hardness_required=None, hardness_met=None, consumable_insert_used=None, insert_qualified=None, shielding_or_backing_gas_used=None, gas_specification_met=None, backing_ring_used=None, backing_ring_design_permitted=None, backing_ring_qualified=None, reduced_bend_required=None, reduced_bend_within_five_degrees=None):
    """See the public API and extraction documentation."""
    if any((value is not None and type(value) is not bool for value in locals().values())):
        raise ValueError('Welding process evidence must be bool or None')
    clause = 'GR-3.2.5(a)'
    checks = [QualificationCheck('welding_materials_met', clause + '(1)', welding_materials_met), QualificationCheck('test_sample_preheat_met', clause + '(2)', test_sample_preheat_met), QualificationCheck('test_sample_pwht_met', clause + '(3)', test_sample_pwht_met)]
    for number, gate, applies, evidence in ((_piping_reference_rc3('rc3:b3112.gr32_qualification:61:9'), 'hardness_required', hardness_required, (('hardness_met', hardness_met),)), (_piping_reference_rc3('rc3:b3112.gr32_qualification:62:9'), 'consumable_insert_used', consumable_insert_used, (('insert_qualified', insert_qualified),)), (_piping_reference_rc3('rc3:b3112.gr32_qualification:63:9'), 'shielding_or_backing_gas_used', shielding_or_backing_gas_used, (('gas_specification_met', gas_specification_met),)), (_piping_reference_rc3('rc3:b3112.gr32_qualification:65:9'), 'backing_ring_used', backing_ring_used, (('backing_ring_design_permitted', backing_ring_design_permitted), ('backing_ring_qualified', backing_ring_qualified))), (_piping_reference_rc3('rc3:b3112.gr32_qualification:68:9'), 'reduced_bend_required', reduced_bend_required, (('reduced_bend_within_five_degrees', reduced_bend_within_five_degrees),))):
        reference = f'{clause}({number})'
        if applies is None:
            checks.append(QualificationCheck(gate, reference, None))
        elif applies:
            checks.extend((QualificationCheck(field, reference, value) for field, value in evidence))
    return tuple(checks)

def review_brazing_process_requirements(*, unit_system, filler_melting_temperature=None, filler_feed_permitted=None, cycle_peak_temperature=None, filler_liquidus=None, flux_active_at_target=None, design_temperature=None, first_tension_test_f=None, second_tension_test_f=None, first_joint_failed_in_braze=None, second_joint_failed_in_braze=None, base_metals_match_pqr=None, flux_and_fuel_gas_qualified=None, temperatures_qualified=None, production_joint_represented_by_qualified_detail=None, precleaning_qualified=None, inert_purge_qualified=None, postbraze_cleaning_qualified=None, purge_gas_is_inert=None, postbraze_heat_treatment_required=None, qualified_postbraze_heat_treatment_performed=None, production_type_test_joints=None, section_ix_testing_met=None):
    """Review GR-3.2.5(c) using the printed limits for one unit system."""
    _boolean_evidence(filler_feed_permitted=filler_feed_permitted, flux_active_at_target=flux_active_at_target, first_joint_failed_in_braze=first_joint_failed_in_braze, second_joint_failed_in_braze=second_joint_failed_in_braze, base_metals_match_pqr=base_metals_match_pqr, flux_and_fuel_gas_qualified=flux_and_fuel_gas_qualified, temperatures_qualified=temperatures_qualified, production_joint_represented_by_qualified_detail=production_joint_represented_by_qualified_detail, precleaning_qualified=precleaning_qualified, inert_purge_qualified=inert_purge_qualified, postbraze_cleaning_qualified=postbraze_cleaning_qualified, purge_gas_is_inert=purge_gas_is_inert, postbraze_heat_treatment_required=postbraze_heat_treatment_required, qualified_postbraze_heat_treatment_performed=qualified_postbraze_heat_treatment_performed, production_type_test_joints=production_type_test_joints, section_ix_testing_met=section_ix_testing_met)
    if type(unit_system) is not str or unit_system not in {'SI', 'US'}:
        raise ValueError('unit_system must be SI or US')
    melting_floor, cycle_limit, flux_margin = _piping_reference('b3112.gr32_qualification:100:46') if unit_system == 'SI' else _piping_reference('b3112.gr32_qualification:100:90')
    melting, peak, liquidus, design, first, second = (None if value is None else _exact(value) for value in (filler_melting_temperature, cycle_peak_temperature, filler_liquidus, design_temperature, first_tension_test_f, second_tension_test_f))
    evidence = [('base_metals_match_pqr', _piping_reference_rc3('rc3:b3112.gr32_qualification:110:34'), base_metals_match_pqr), ('filler_melting_temperature_above_floor', _piping_reference_rc3('rc3:b3112.gr32_qualification:111:51'), None if melting is None else melting > melting_floor), ('filler_feed_permitted', _piping_reference_rc3('rc3:b3112.gr32_qualification:112:34'), filler_feed_permitted), ('flux_and_fuel_gas_qualified', _piping_reference_rc3('rc3:b3112.gr32_qualification:113:40'), flux_and_fuel_gas_qualified), ('cycle_temperature_within_limit', _piping_reference_rc3('rc3:b3112.gr32_qualification:114:43'), None if peak is None else peak <= cycle_limit), ('flux_active_at_target', _piping_reference_rc3('rc3:b3112.gr32_qualification:115:34'), None if liquidus is None else flux_active_at_target), ('temperatures_qualified', _piping_reference_rc3('rc3:b3112.gr32_qualification:116:35'), temperatures_qualified), ('production_joint_represented_by_qualified_detail', _piping_reference_rc3('rc3:b3112.gr32_qualification:117:61'), production_joint_represented_by_qualified_detail), ('precleaning_qualified', _piping_reference_rc3('rc3:b3112.gr32_qualification:118:34'), precleaning_qualified), ('inert_purge_qualified', _piping_reference_rc3('rc3:b3112.gr32_qualification:119:34'), inert_purge_qualified), ('purge_gas_is_inert', _piping_reference_rc3('rc3:b3112.gr32_qualification:120:31'), purge_gas_is_inert), ('postbraze_cleaning_qualified', _piping_reference_rc3('rc3:b3112.gr32_qualification:121:41'), postbraze_cleaning_qualified), ('section_ix_testing_met', _piping_reference_rc3('rc3:b3112.gr32_qualification:122:35'), section_ix_testing_met)]
    if postbraze_heat_treatment_required is None:
        evidence.append(('postbraze_heat_treatment_required', _piping_reference_rc3('rc3:b3112.gr32_qualification:125:62'), None))
    elif postbraze_heat_treatment_required is True:
        evidence.append(('qualified_postbraze_heat_treatment_performed', _piping_reference_rc3('rc3:b3112.gr32_qualification:127:73'), qualified_postbraze_heat_treatment_performed))
    elif postbraze_heat_treatment_required is not False:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr32_qualification:130:25'))
    if design is None:
        evidence.append(('design_temperature_established', _piping_reference_rc3('rc3:b3112.gr32_qualification:132:59'), None))
    elif design >= melting_floor:
        design_f = design if unit_system == 'US' else design * 9 / 5 + 32
        evidence.extend((('production_type_test_joints', _piping_reference_rc3('rc3:b3112.gr32_qualification:136:44'), production_type_test_joints), ('first_tension_test_at_design_temperature', _piping_reference_rc3('rc3:b3112.gr32_qualification:137:57'), None if first is None else first == design_f), ('second_tension_test_at_105_percent_fahrenheit', _piping_reference_rc3('rc3:b3112.gr32_qualification:138:62'), None if second is None else second == design_f * _piping_reference_rc3('rc3:b3112.gr32_qualification:139:62') / _piping_reference_rc3('rc3:b3112.gr32_qualification:139:68')), ('first_joint_did_not_fail_in_braze', _piping_reference_rc3('rc3:b3112.gr32_qualification:140:50'), None if first_joint_failed_in_braze is None else first_joint_failed_in_braze is False), ('second_joint_did_not_fail_in_braze', _piping_reference_rc3('rc3:b3112.gr32_qualification:142:51'), None if second_joint_failed_in_braze is None else second_joint_failed_in_braze is False)))
    if any((value is not None and type(value) is not bool for _, _, value in evidence)):
        raise ValueError('Brazing evidence must be bool or None')
    for flag in (first_joint_failed_in_braze, second_joint_failed_in_braze, flux_active_at_target):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Brazing evidence must be bool or None')
    return {'checks': tuple((QualificationCheck(field, f'GR-3.2.5(c)({number})', value) for field, number, value in evidence)), 'flux_target_temperature': None if liquidus is None else liquidus + flux_margin}

def review_mechanized_welding_variables(*, filler_used=None, joint_details_documented=None, filler_joint_geometry_met=None, autogenous_joint_geometry_met=None, base_metals_supported_by_pqr=None, filler_metal_specification_met=None, filler_size_or_configuration_qualified=None, filler_classification_qualified=None, saw_used=None, saw_flux_qualified=None, shielding_or_plasma_gas_qualified=None, backing_gas_met=None, electrical_variables_qualified=None, tungsten_used=None, tungsten_electrode_qualified=None, arc_gap_controlled=None, arc_start_stop_controlled=None, bead_technique_identified=None, nozzle_size_limits_documented=None, oscillation_limits_documented=None, wire_and_travel_speed_qualified=None, pass_count_met=None, single_electrode_per_torch=None, mechanized_functions_supported_by_pqr=None):
    """Review the documented essential variables under GR-3.2.5(b)."""
    if any((value is not None and type(value) is not bool for value in locals().values())):
        raise ValueError('Mechanized welding evidence must be bool or None')
    clause = 'GR-3.2.5(b)'
    evidence = [('joint_details_documented', '(1)', joint_details_documented), ('base_metals_supported_by_pqr', '(4)', base_metals_supported_by_pqr), ('shielding_or_plasma_gas_qualified', '(6)', shielding_or_plasma_gas_qualified), ('backing_gas_met', '(6)', backing_gas_met), ('electrical_variables_qualified', '(7)(-a)', electrical_variables_qualified), ('arc_gap_controlled', '(7)(-c)', arc_gap_controlled), ('arc_start_stop_controlled', '(7)(-d)', arc_start_stop_controlled), ('bead_technique_identified', '(8)(-a)', bead_technique_identified), ('nozzle_size_limits_documented', '(8)(-b)', nozzle_size_limits_documented), ('oscillation_limits_documented', '(8)(-c)', oscillation_limits_documented), ('wire_and_travel_speed_qualified', '(8)(-d)', wire_and_travel_speed_qualified), ('single_electrode_per_torch', '(8)(-f)', single_electrode_per_torch), ('mechanized_functions_supported_by_pqr', '(8)(-g)', mechanized_functions_supported_by_pqr)]
    if filler_used is None:
        evidence.append(('filler_used', '', None))
    else:
        evidence.append(('pass_count_met', '(8)(-e)', pass_count_met))
        if filler_used:
            evidence.extend((('filler_joint_geometry_met', '(2)', filler_joint_geometry_met), ('filler_metal_specification_met', '(5)', filler_metal_specification_met), ('filler_size_or_configuration_qualified', '(5)(-a)', filler_size_or_configuration_qualified), ('filler_classification_qualified', '(5)(-b)', filler_classification_qualified)))
            if saw_used is not False:
                evidence.append(('saw_used' if saw_used is None else 'saw_flux_qualified', '(5)(-c)', None if saw_used is None else saw_flux_qualified))
        else:
            evidence.append(('autogenous_joint_geometry_met', '(3)', autogenous_joint_geometry_met))
    if tungsten_used is not False:
        evidence.append(('tungsten_used' if tungsten_used is None else 'tungsten_electrode_qualified', '(7)(-b)', None if tungsten_used is None else tungsten_electrode_qualified))
    return tuple((QualificationCheck(field, clause + suffix, value) for field, suffix, value in evidence))

def review_joining_material_compatibility(*, gr2_restrictions_met=None, process_based_on_selected_materials=None, heat_treatment_based_on_selected_materials=None, pwht_based_on_selected_materials=None, dissimilar_connection=None, engineering_design_met=None):
    """See the public API and extraction documentation."""
    evidence = locals()
    if any((value is not None and type(value) is not bool for value in evidence.values())):
        raise ValueError('Material compatibility evidence must be bool or None')
    clause = 'GR-3.2.1'
    checks = [QualificationCheck(field, clause, value) for field, value in evidence.items() if field not in {'dissimilar_connection', 'engineering_design_met'}]
    if dissimilar_connection is None:
        checks.append(QualificationCheck('dissimilar_connection_established', clause, None))
    elif dissimilar_connection:
        checks.append(QualificationCheck('dissimilar_connection_meets_design', clause, engineering_design_met))
    return tuple(checks)

def review_joining_organization_responsibility(*, section_ix_responsibility_met=None):
    """See the public API and extraction documentation."""
    if section_ix_responsibility_met is not None and type(section_ix_responsibility_met) is not bool:
        raise ValueError('Responsibility evidence must be bool or None')
    return QualificationCheck('section_ix_responsibility_met', 'GR-3.2.2', section_ix_responsibility_met)

def review_joining_process(*, method, process, filler_used=None, permitted_by_engineering_design_or_owner=None):
    """See the public API and extraction documentation."""
    listed = {'manual_welding': {'SMAW', 'GTAW', 'PAW'}, 'semiautomatic_welding': {'GMAW', 'FCAW'}, 'mechanized_welding': {'GTAW', 'GMAW', 'FCAW', 'PAW', 'SAW'}, 'manual_brazing': {'TORCH'}, 'other': set()}
    if type(method) is not str or method not in listed:
        raise ValueError('Unknown joining method')
    for value in (filler_used, permitted_by_engineering_design_or_owner):
        if value is not None and type(value) is not bool:
            raise ValueError('Process evidence must be bool or None')
    if type(process) is not str or not process.strip():
        raise ValueError('Provide the process designation')
    process = process.strip().upper()
    if method == 'mechanized_welding':
        if filler_used is None:
            return QualificationCheck('filler_use_established', 'GR-3.2.3(c)', None)
        if not filler_used:
            return QualificationCheck('autogenous_process', 'GR-3.2.3(c)(2)', process in {'GTAW', 'PAW'})
    paragraph = {'manual_welding': '(a)', 'semiautomatic_welding': '(b)', 'mechanized_welding': '(c)(1)', 'manual_brazing': '(d)'}
    if process in listed[method]:
        return QualificationCheck('listed_process', 'GR-3.2.3' + paragraph[method], True)
    return QualificationCheck('additional_process_permitted', 'GR-3.2.3(e)', permitted_by_engineering_design_or_owner)

def _transfer_welding_processes_met(processes):
    if processes is None:
        return None
    if isinstance(processes, str):
        raise ValueError('Supply a sequence of welding process designations')
    designations = tuple(processes)
    if any((type(item) is not str or not item.strip() for item in designations)):
        raise ValueError('Process designations must be nonempty strings')
    return all((item.strip().upper() in {'SMAW', 'GMAW', 'FCAW', 'GTAW'} for item in designations)) if designations else None

def review_external_procedure_qualification(*, method, inspector_approved=None, procedure_and_qualification_meet_code=None, participating_organizations_quality_controls_documented=None, procedure_adopted=None, procedure_unchanged=None, processes=None, silver_filler_manual_torch=None, signed_responsibility_accepted=None, current_employee_qualified_while_employed=None):
    """See the public API and extraction documentation."""
    if type(method) is not str:
        raise ValueError('Qualification method requires native text')
    _boolean_evidence(inspector_approved=inspector_approved, procedure_and_qualification_meet_code=procedure_and_qualification_meet_code, participating_organizations_quality_controls_documented=participating_organizations_quality_controls_documented, procedure_adopted=procedure_adopted, procedure_unchanged=procedure_unchanged, silver_filler_manual_torch=silver_filler_manual_torch, signed_responsibility_accepted=signed_responsibility_accepted, current_employee_qualified_while_employed=current_employee_qualified_while_employed)
    if processes is not None:
        if isinstance(processes, (str, bytes)):
            raise ValueError('Supply a sequence of welding process designations')
        processes = tuple(processes)
        _transfer_welding_processes_met(processes)
    if method == 'mechanized_welding':
        return (QualificationCheck('external_mechanized_procedure_permitted', 'GR-3.2.6(b)', False),)
    if method not in {'manual_welding', 'semiautomatic_welding', 'manual_brazing'}:
        raise ValueError('Unknown procedure qualification method')
    brazing = method == 'manual_brazing'
    clause = 'GR-3.2.6(c)' if brazing else 'GR-3.2.6(a)'
    evidence = (('inspector_approved', '', inspector_approved), ('procedure_and_qualification_meet_code', '(1)(-a)', procedure_and_qualification_meet_code), ('participating_organizations_quality_controls_documented', '(1)(-b)', participating_organizations_quality_controls_documented), ('procedure_adopted', '(1)(-c)', procedure_adopted), ('procedure_unchanged', '(1)(-d)', procedure_unchanged), ('process_within_allowed_scope', '(2)', silver_filler_manual_torch if brazing else _transfer_welding_processes_met(processes)), ('signed_responsibility_accepted', '(3)', signed_responsibility_accepted), ('current_employee_qualified_while_employed', '(4)', current_employee_qualified_while_employed))
    if any((value is not None and type(value) is not bool for _, _, value in evidence)):
        raise ValueError('Qualification evidence must be bool or None')
    return tuple((QualificationCheck(field, clause + suffix, value) for field, suffix, value in evidence))

def review_external_performance_qualification(*, role, inspector_approved=None, piping_procedure_equivalent=None, essential_variables_within_code=None, previous_organization_record_complete=None, processes=None, silver_filler_manual_torch=None, signed_responsibility_accepted=None, participating_organizations_quality_controls_documented=None):
    """See the public API and extraction documentation."""
    if type(role) is not str:
        raise ValueError('Qualification role requires native text')
    _boolean_evidence(inspector_approved=inspector_approved, piping_procedure_equivalent=piping_procedure_equivalent, essential_variables_within_code=essential_variables_within_code, previous_organization_record_complete=previous_organization_record_complete, silver_filler_manual_torch=silver_filler_manual_torch, signed_responsibility_accepted=signed_responsibility_accepted, participating_organizations_quality_controls_documented=participating_organizations_quality_controls_documented)
    if processes is not None:
        if isinstance(processes, (str, bytes)):
            raise ValueError('Supply a sequence of welding process designations')
        processes = tuple(processes)
        _transfer_welding_processes_met(processes)
    if role == 'welding_operator':
        return (QualificationCheck('external_operator_qualification_permitted', 'GR-3.2.7(b)', False),)
    if role not in {'welder', 'brazer'}:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr32_qualification:337:25'))
    clause = 'GR-3.2.7(a)' if role == 'welder' else 'GR-3.2.7(c)'
    process_met = silver_filler_manual_torch if role == 'brazer' else _transfer_welding_processes_met(processes)
    evidence = (('inspector_approved', '', inspector_approved), ('piping_procedure_equivalent', '(1)', piping_procedure_equivalent), ('essential_variables_within_code', '(1)', essential_variables_within_code), ('previous_organization_record_complete', '(2)', previous_organization_record_complete), ('process_within_allowed_scope', '(3)', process_met), ('signed_responsibility_accepted', '(4)', signed_responsibility_accepted), ('participating_organizations_quality_controls_documented', '(5)', participating_organizations_quality_controls_documented))
    if any((value is not None and type(value) is not bool for _, _, value in evidence)):
        raise ValueError('Qualification evidence must be bool or None')
    return tuple((QualificationCheck(field, clause + suffix, value) for field, suffix, value in evidence))

def review_operator_qualification(*, mechanized_wps_pqr=None, qualifying_code=None, sample_results=()):
    """Review the mechanized basis and the recorded sequence of qualification samples."""
    if qualifying_code is not None and type(qualifying_code) is not str:
        raise ValueError('Qualifying code requires native text or None')
    results = tuple(sample_results)
    if any((value is not None and type(value) is not bool for value in (mechanized_wps_pqr, *results))):
        raise ValueError('Qualification evidence must be bool or None')
    windows = [results[i:i + 3] for i in range(len(results) - 2)]
    samples_met = True if (True, True, True) in windows else None if not windows or any((False not in window for window in windows)) else False
    clause = 'GR-3.2.8'
    return (QualificationCheck('mechanized_wps_pqr', clause, mechanized_wps_pqr), QualificationCheck('qualifying_code', clause, None if qualifying_code is None else qualifying_code in ('ASME BPVC IX', 'API 1104')), QualificationCheck('three_consecutive_acceptable_samples', clause, samples_met))

def review_qualification_records(*, procedure_records_retained_during_use=None, performance_qualifications_retained=None, qualification_dates_and_results_retained=None, procedure_records_uniquely_identified=None, welders_and_operators_identified=None, production_joints_and_personnel_identified=None, records_available_to_inspector=None):
    """Review the seven record and access checks in GR-3.2.9."""
    evidence = locals()
    checks = []
    for i, (field, value) in enumerate(evidence.items(), 1):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        clause = 'GR-3.2.9(b)' if i == 7 else f'GR-3.2.9(a)({i})'
        checks.append(QualificationCheck(field, clause, value))
    return tuple(checks)

def review_requalification(*, last_process_use=None, as_of, requalified_per_qualifying_code=None):
    """Review one process using a six-calendar-month anniversary."""
    if type(as_of) is not date or (last_process_use is not None and type(last_process_use) is not date):
        raise ValueError('Use date values for process activity')
    if requalified_per_qualifying_code is not None and type(requalified_per_qualifying_code) is not bool:
        raise ValueError('Requalification evidence must be bool or None')
    if last_process_use is None:
        return {'required': None, 'due_on': None, 'met': None}
    if last_process_use > as_of:
        raise ValueError('Last process use cannot follow the review date')
    year_delta, month = divmod(last_process_use.month + 5, 12)
    year = last_process_use.year + year_delta
    month += 1
    due = date(year, month, min(last_process_use.day, monthrange(year, month)[1]))
    required = as_of >= due
    return {'required': required, 'due_on': due, 'met': requalified_per_qualifying_code if required else True}

def review_qualification(*, part, qualifying_code=None, chapter_and_part_requirements_met=None, engineering_design_requirements_met=None, compressor_station_welder=None, qualification_method=None, design_specifies_rt=None, rt_procedure_and_technique_met=None, rt_acceptance_criteria_met=None):
    """Review qualification basis and the Part PL compressor station test route."""
    codes = _piping_reference('b3112.gr32_qualification:414:12')
    if type(part) is not str or part not in codes:
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr32_qualification:418:25'))
    if qualification_method is not None and (type(qualification_method) is not str or qualification_method not in ('destructive_mechanical', 'rt', 'other')):
        raise ValueError('Unknown qualification method')
    if qualifying_code is not None and type(qualifying_code) is not str:
        raise ValueError('Qualifying code requires native text or None')
    evidence = (chapter_and_part_requirements_met, engineering_design_requirements_met, compressor_station_welder, design_specifies_rt, rt_procedure_and_technique_met, rt_acceptance_criteria_met)
    if any((item is not None and type(item) is not bool for item in evidence)):
        raise ValueError('Qualification evidence must be bool or None')
    clause = 'GR-3.2.4'
    route = clause + ('(a)' if part == 'IP' else '(b)')
    checks = [QualificationCheck('chapter_and_part_requirements_met', clause, chapter_and_part_requirements_met), QualificationCheck('qualifying_code', route, None if qualifying_code is None else qualifying_code in codes[part]), QualificationCheck('engineering_design_requirements_met', clause + '(c)', engineering_design_requirements_met)]
    if part == 'PL':
        if compressor_station_welder is None:
            checks.append(QualificationCheck('compressor_station_scope_known', route, None))
        elif compressor_station_welder:
            checks.append(QualificationCheck('qualification_method', route, None if qualification_method is None else qualification_method in {'destructive_mechanical', 'rt'}))
            if qualification_method == 'rt':
                checks.extend((QualificationCheck('design_specifies_rt', route, design_specifies_rt), QualificationCheck('rt_procedure_and_technique_met', route, rt_procedure_and_technique_met), QualificationCheck('rt_acceptance_criteria_met', route, rt_acceptance_criteria_met)))
    return tuple(checks)
