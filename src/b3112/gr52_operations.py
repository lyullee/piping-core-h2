"""Operating-company plan evidence under GR-5.2."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .ip106_hydrostatic import HydrostaticPressure, _number, validate_hydrostatic_result

@owned_record
@dataclass(frozen=True)
class PipelineIntegrityClass:
    location_class: int
    mandatory: bool
    findings: tuple[Finding, ...]

def review_pipeline_integrity(*, unit_system, design_pressure, smys, operating_location_class, adopted_location_class=None, b318s_applied=None, dry_hydrogen_embrittlement_considered=None) -> PipelineIntegrityClass:
    """Use the printed SI (kPa/MPa) or US (psi/ksi) threshold pair."""
    limits = _piping_reference('b3112.gr52_operations:25:13')
    if type(unit_system) is not str or unit_system not in limits:
        raise ValueError('unit_system must be SI or US')
    if any((isinstance(value, Enum) for value in (design_pressure, smys))):
        raise ValueError('Integrity pressure and SMYS require native exact numbers')
    pressure_limit, smys_limit = limits[unit_system]
    pressure = _number(design_pressure, _piping_reference_rc3('rc3:b3112.gr52_operations:33:40'), positive=True)
    strength = _number(smys, 'SMYS', positive=True)
    for location, required in ((operating_location_class, True), (adopted_location_class, False)):
        if location is None and (not required):
            continue
        if type(location) is not int or location not in _piping_reference('b3112.gr52_operations:36:56'):
            raise ValueError('Location classes must be integers from 1 to 4')
    mandatory = strength > smys_limit
    target = 4 if mandatory or pressure > pressure_limit or operating_location_class == 4 else 3
    adopted = None if adopted_location_class is None else adopted_location_class >= target
    findings = (_integrity_finding('b318s_applied', 'GR-5.2.1(c)', b318s_applied), _integrity_finding('minimum_integrity_location_class_adopted', 'GR-5.2.1(c)(1)', adopted, advisory=not mandatory), _integrity_finding('dry_hydrogen_embrittlement_considered', 'GR-5.2.1(c)(2)', dry_hydrogen_embrittlement_considered, advisory=True))
    return PipelineIntegrityClass(target, mandatory, findings)

@owned_record
@dataclass(frozen=True)
class IndustrialPipingIntegrity:
    hydrostatic_pressure_limit: Fraction
    predicted_failure_pressure: Fraction
    findings: tuple[Finding, ...]

def _integrity_finding(field, clause, value, *, advisory=False, page=72):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    statuses = {True: 'met', False: 'recommended_action' if advisory else 'not_met', None: 'needs_evidence'}
    return Finding(field, clause, statuses[value], page)

def _work_control_finding(field, clause, applies, value, *, advisory=False, page=73):
    if applies is not None and type(applies) is not bool:
        raise ValueError(f'{field}: applicability must be bool or None')
    finding = _integrity_finding(field, clause, value, advisory=advisory, page=page)
    if applies is False:
        return Finding(field, clause, 'not_applicable', page)
    if applies is None:
        return Finding(field, clause, 'needs_evidence', page)
    return finding

def _both_conditions(first, second):
    if any((value is not None and type(value) is not bool for value in (first, second))):
        raise ValueError('Work conditions must be bool or None')
    return False if False in (first, second) else None if None in (first, second) else True

def review_leakage_survey_plan(*, periodic_surveys_in_written_plan=None, survey_method_detects_potentially_hazardous_leaks=None, survey_extent_and_frequency_determined=None, operating_pressure_considered=None, hoop_stress_considered=None, piping_age_considered=None, location_class_considered=None, transmission_line=None, odorant_status_considered=None, maximum_interval_months=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    interval_met = None
    if maximum_interval_months is not None:
        interval_met = _number(maximum_interval_months, 'maximum survey interval', positive=True) <= 12
    checks = (('periodic_surveys_in_written_plan', True, periodic_surveys_in_written_plan), ('survey_method_detects_potentially_hazardous_leaks', True, survey_method_detects_potentially_hazardous_leaks), ('survey_extent_and_frequency_determined', True, survey_extent_and_frequency_determined), ('operating_pressure_considered', True, operating_pressure_considered), ('hoop_stress_considered', True, hoop_stress_considered), ('piping_age_considered', True, piping_age_considered), ('location_class_considered', True, location_class_considered), ('odorant_status_considered', transmission_line, odorant_status_considered), ('maximum_survey_interval_within_twelve_months', True, interval_met))
    return tuple((_work_control_finding(field, 'GR-5.4', applies, value, page=75) for field, applies, value in checks))

def review_repair_procedures(*, defect_evident=None, immediate_temporary_protection=None, permanent_repair_made_as_soon_as_feasible=None, welded_patch_used=None, facility_in_service_during_repair=None, safe_repair_pressure_verified=None, piping_opened_to_atmosphere=None, preopening_flammable_concentration_below_lfl=None, flammable_gas_reintroduced=None, air_reduced_to_prevent_combustible_mixture=None, full_encirclement_sleeve=None, welded_split_sleeve_with_welded_ends=None, sleeve_design_pressure=None, pipe_maop=None, sleeve_carries_full_longitudinal_stress=None, sleeve_design_strength_at_least_pipe_strength=None, sleeve_length=None, length_unit=None, circumferential_fillets_omitted=None, defect_is_leak=None, applicable_omission_conditions_met=None, longitudinal_weld_configuration_permitted=None, circumferential_edges_sealed=None, sleeve_fillet_welds_planned=None, preinstallation_lamination_ut_performed=None) -> tuple[Finding, ...]:
    """Review repair evidence under GR-5.5. Pressures must use the same units."""
    dimensions = _piping_reference('b3112.gr52_operations:122:17')
    if length_unit is not None and length_unit not in dimensions:
        raise ValueError('length_unit must be mm or in')
    length_ok = None
    if sleeve_length is not None:
        if length_unit is None:
            raise ValueError('A sleeve length requires length_unit')
        length_ok = _number(sleeve_length, 'sleeve length', positive=True) >= dimensions[length_unit]
    design_pressure = None if sleeve_design_pressure is None else _number(sleeve_design_pressure, 'sleeve design pressure', positive=True)
    maop = None if pipe_maop is None else _number(pipe_maop, 'pipe MAOP', positive=True)
    pressure_ok = None if None in (design_pressure, maop) else design_pressure >= maop
    for field, value in (('welded_patch_used', welded_patch_used), ('defect_is_leak', defect_is_leak)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    omission_ok = _both_conditions(None if defect_is_leak is None else not defect_is_leak, applicable_omission_conditions_met)
    welded_sleeve = _both_conditions(full_encirclement_sleeve, welded_split_sleeve_with_welded_ends)
    checks = (('immediate_temporary_protection', '(a)', defect_evident, immediate_temporary_protection, False), ('permanent_repair_made_as_soon_as_feasible', '(a)', defect_evident, permanent_repair_made_as_soon_as_feasible, False), ('welded_patch_avoided', '(a)', True, None if welded_patch_used is None else not welded_patch_used, False), ('safe_repair_pressure_verified', '(a)', facility_in_service_during_repair, safe_repair_pressure_verified, False), ('preopening_flammable_concentration_below_lfl', '(b)', piping_opened_to_atmosphere, preopening_flammable_concentration_below_lfl, False), ('air_reduced_to_prevent_combustible_mixture', '(b)', flammable_gas_reintroduced, air_reduced_to_prevent_combustible_mixture, False), ('sleeve_design_pressure_at_least_pipe_maop', '(c)', welded_sleeve, pressure_ok, False), ('sleeve_design_strength_at_least_pipe_strength', '(c)', _both_conditions(welded_sleeve, sleeve_carries_full_longitudinal_stress), sleeve_design_strength_at_least_pipe_strength, False), ('minimum_sleeve_length_met', '(c)', full_encirclement_sleeve, length_ok, False), ('circumferential_fillet_omission_permitted', '(d)', circumferential_fillets_omitted, omission_ok, False), ('longitudinal_weld_configuration_permitted', '(d)', circumferential_fillets_omitted, longitudinal_weld_configuration_permitted, False), ('circumferential_edges_sealed', '(d)', circumferential_fillets_omitted, circumferential_edges_sealed, True), ('preinstallation_lamination_ut_performed', '(d)', sleeve_fillet_welds_planned, preinstallation_lamination_ut_performed, False))
    return tuple((_work_control_finding(field, 'GR-5.5' + paragraph, applies, value, advisory=advisory, page=75) for field, paragraph, applies, value, advisory in checks))

def review_accidental_ignition_prevention(*, controlled_leak_hazard_area=None, ignition_sources_prohibited=None, hazardous_open_air_venting=None, ignition_sources_removed_before_venting=None, adequate_extinguishers_provided=None, equipment_approved_for_hazardous_atmosphere=None, hazard_area_exists=None, warning_signs_posted=None, piping_parted_or_joined=None, adequate_bonding_connected=None, area_rectifiers_present=None, area_rectifiers_turned_off=None, torch_cutting_or_welding=None, external_atmosphere_checked_before_hot_work=None, combustible_external_mixture_found=None, external_mixture_eliminated_before_hot_work=None, atmosphere_monitored_during_hot_work=None, welding_hydrogen_filled_pipeline=None, required_pressure_control_verified=None, backdraft_precautions_taken=None, line_may_contain_hydrogen_air_mixture=None, line_made_safe_before_hot_work=None, inert_gas_used_for_displacement=None, adequate_worker_ventilation_provided=None, combustible_mixture_present=None, static_discharge_precautions_taken=None, personnel_touching_dewars_or_vents=None, personnel_grounded=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    hot_work = torch_cutting_or_welding
    displacement = _both_conditions(hot_work, line_may_contain_hydrogen_air_mixture)
    checks = (('ignition_sources_prohibited', '', controlled_leak_hazard_area, ignition_sources_prohibited, False), ('ignition_sources_removed_before_venting', '(a)', hazardous_open_air_venting, ignition_sources_removed_before_venting, False), ('adequate_extinguishers_provided', '(a)', hazardous_open_air_venting, adequate_extinguishers_provided, False), ('equipment_approved_for_hazardous_atmosphere', '(a)', hazardous_open_air_venting, equipment_approved_for_hazardous_atmosphere, False), ('warning_signs_posted', '(b)', hazard_area_exists, warning_signs_posted, False), ('adequate_bonding_connected', '(c)', piping_parted_or_joined, adequate_bonding_connected, True), ('area_rectifiers_turned_off', '(c)', _both_conditions(piping_parted_or_joined, area_rectifiers_present), area_rectifiers_turned_off, False), ('external_atmosphere_checked_before_hot_work', '(d)', hot_work, external_atmosphere_checked_before_hot_work, False), ('external_mixture_eliminated_before_hot_work', '(d)', _both_conditions(hot_work, combustible_external_mixture_found), external_mixture_eliminated_before_hot_work, False), ('atmosphere_monitored_during_hot_work', '(d)', hot_work, atmosphere_monitored_during_hot_work, True), ('required_pressure_control_verified', '(e)', welding_hydrogen_filled_pipeline, required_pressure_control_verified, False), ('backdraft_precautions_taken', '(e)', welding_hydrogen_filled_pipeline, backdraft_precautions_taken, True), ('line_made_safe_before_hot_work', '(f)', displacement, line_made_safe_before_hot_work, False), ('adequate_worker_ventilation_provided', '(f)', _both_conditions(displacement, inert_gas_used_for_displacement), adequate_worker_ventilation_provided, False), ('static_discharge_precautions_taken', '(g)', combustible_mixture_present, static_discharge_precautions_taken, False), ('personnel_grounded', '(g)(2)', _both_conditions(combustible_mixture_present, personnel_touching_dewars_or_vents), personnel_grounded, True))
    return tuple((_work_control_finding(field, 'GR-5.2.4' + paragraph, applies, value, advisory=advisory) for field, paragraph, applies, value, advisory in checks))

def review_blasting_protection(*, protection_procedures_established=None, within_company_plan_distance=None, piping_located_and_marked=None, near_piping=None, minimum_distance_marking_considered=None, monitoring_needs_and_extent_assessed=None, blasting_completed=None, post_blast_leak_survey_completed=None) -> tuple[Finding, ...]:
    """Review facility protection and post-blast leak survey evidence under GR-5.2.5."""
    checks = (('protection_procedures_established', '', True, protection_procedures_established, False), ('piping_located_and_marked', '(a)', within_company_plan_distance, piping_located_and_marked, False), ('minimum_distance_marking_considered', '(a)', near_piping, minimum_distance_marking_considered, True), ('monitoring_needs_and_extent_assessed', '(b)', near_piping, monitoring_needs_and_extent_assessed, False), ('post_blast_leak_survey_completed', '(c)', _both_conditions(near_piping, blasting_completed), post_blast_leak_survey_completed, False))
    return tuple((_work_control_finding(field, 'GR-5.2.5' + paragraph, applies, value, advisory=advisory) for field, paragraph, applies, value, advisory in checks))

def review_industrial_piping_integrity(*, pressure_basis: HydrostaticPressure, test_pressure=None, test_interval_years=None, first_reassessment_interval_years=None, converted_to_hydrogen=None, assessed_at_conversion=None, conversion_reassessment_interval_years=None, inline_examination_required=None, designed_for_inline_examination=None, b318s_basis_used=None, hydrogen_material_compatibility_considered=None, industrial_failure_mode_listing_used=None, b318s_figure4_ordinates_used=None, b318s_hic_provisions_applied_to_all_forms=None) -> IndustrialPipingIntegrity:
    """See the public API and extraction documentation."""
    if not isinstance(pressure_basis, HydrostaticPressure):
        raise ValueError('pressure_basis must be an IP-10.6.2 HydrostaticPressure result')
    validate_hydrostatic_result(pressure_basis)
    limit = _number(pressure_basis.required_minimum, 'IP-10.6.2 pressure', positive=True)
    for field, value in (('converted_to_hydrogen', converted_to_hydrogen), ('assessed_at_conversion', assessed_at_conversion), ('inline_examination_required', inline_examination_required), ('designed_for_inline_examination', designed_for_inline_examination)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')

    def within(value, maximum, field):
        if value is None:
            return None
        if isinstance(value, Enum):
            raise ValueError(field + ' requires a native exact number')
        actual = _number(value, field)
        if actual < 0:
            raise ValueError(f'{field} cannot be negative')
        return actual <= maximum
    findings = [_integrity_finding('b318s_basis_used', 'GR-5.2.1(b)', b318s_basis_used, page=_piping_reference_rc3('rc3:b3112.gr52_operations:257:85')), _integrity_finding('hydrogen_material_compatibility_considered', 'GR-5.2.1(b)', hydrogen_material_compatibility_considered, page=_piping_reference_rc3('rc3:b3112.gr52_operations:259:76')), _integrity_finding('industrial_failure_mode_listing_used', 'GR-5.2.1(b)(1)', industrial_failure_mode_listing_used, page=_piping_reference_rc3('rc3:b3112.gr52_operations:261:70')), _integrity_finding('hydrostatic_pressure_within_limit', 'GR-5.2.1(b)(2)', within(test_pressure, limit, _piping_reference_rc3('rc3:b3112.gr52_operations:263:56'))), _integrity_finding('test_interval_within_ten_years', 'GR-5.2.1(b)(2)', within(test_interval_years, _piping_reference_rc3('rc3:b3112.gr52_operations:265:55'), 'test interval')), _integrity_finding('b318s_figure4_ordinates_used', 'GR-5.2.1(b)(3)', b318s_figure4_ordinates_used), _integrity_finding('b318s_hic_provisions_applied_to_all_forms', 'GR-5.2.1(b)(4)', b318s_hic_provisions_applied_to_all_forms), _integrity_finding('first_reassessment_within_five_years', 'GR-5.2.1(b)(5)', within(first_reassessment_interval_years, _piping_reference_rc3('rc3:b3112.gr52_operations:270:69'), 'first reassessment interval'))]
    if inline_examination_required is False:
        findings.append(Finding('designed_for_required_inline_examination', 'GR-5.2.1(b)(2)', 'not_applicable', 72))
    else:
        findings.append(_integrity_finding('designed_for_required_inline_examination', 'GR-5.2.1(b)(2)', designed_for_inline_examination if inline_examination_required else None, advisory=True))
    conversion_interval_met = within(conversion_reassessment_interval_years, 5, 'conversion reassessment interval')
    for field, value in (('assessed_at_conversion', assessed_at_conversion), ('reassessed_within_five_years_of_conversion', conversion_interval_met)):
        if converted_to_hydrogen is False:
            findings.append(Finding(field, 'GR-5.2.1(b)(5)', 'not_applicable', 72))
        else:
            findings.append(_integrity_finding(field, 'GR-5.2.1(b)(5)', value if converted_to_hydrogen else None))
    return IndustrialPipingIntegrity(limit, limit * Fraction(_piping_reference_rc3('rc3:b3112.gr52_operations:285:61'), _piping_reference_rc3('rc3:b3112.gr52_operations:285:65')), tuple(findings))
PLAN_REQUIREMENTS = _piping_reference('b3112.gr52_operations:286:20')
ADVISORY_EDUCATION_FIELDS = ('public_education_tailored_to_operations_and_environment', 'education_in_significant_community_languages', 'area_operators_coordinate_public_education')

def review_operations_plan(*, plan_path=None, network_role=None, evidence=None) -> tuple[Finding, ...]:
    """Evaluate GR-5.2 plan, emergency preparedness, and failure-investigation evidence."""
    requirements = dict(PLAN_REQUIREMENTS)
    if plan_path == 'prescriptive':
        requirements['GR-5.2.1(a)(1)'] = (_piping_reference_rc3('rc3:b3112.gr52_operations:302:12'), ('gr53_gr512_and_gr518_requirements_included',))
    elif plan_path == 'integrity_management':
        requirements['GR-5.2.1(a)(2)'] = (_piping_reference_rc3('rc3:b3112.gr52_operations:306:12'), ('applicable_modified_b318s_integrity_program_included', 'greatest_public_hazard_areas_prioritized'))
    elif plan_path is not None:
        raise ValueError('plan_path must be prescriptive, integrity_management, or None')
    advisory = ADVISORY_EDUCATION_FIELDS
    if network_role == 'distribution':
        advisory += ('education_communicated_to_distribution_area_customers_and_public',)
    elif network_role == 'transmission':
        advisory += ('education_communicated_to_right_of_way_residents',)
    elif network_role == 'both':
        advisory += ('education_communicated_to_distribution_area_customers_and_public', 'education_communicated_to_right_of_way_residents')
    elif network_role not in (None, 'other'):
        raise ValueError('network_role must be distribution, transmission, both, other, or None')
    checks = [(field, clause, page, False) for clause, (page, fields) in requirements.items() for field in fields]
    checks.append(('laboratory_sample_selection_procedure_when_needed', 'GR-5.2.3', _piping_reference_rc3('rc3:b3112.gr52_operations:325:84'), False))
    checks.extend(((field, 'GR-5.2.2(d)', _piping_reference_rc3('rc3:b3112.gr52_operations:326:41'), True) for field in advisory))
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - {field for field, _, _, _ in checks}
    if unknown:
        raise ValueError(f'Unrecognized or inapplicable evidence fields: {sorted(unknown)}')
    findings = [Finding('operating_plan_path_identified', 'GR-5.2.1(a)', 'needs_evidence' if plan_path is None else 'met', _piping_reference_rc3('rc3:b3112.gr52_operations:333:74'))]
    for field, clause, page, recommendation in checks:
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        statuses = {True: 'met', False: 'recommended_action' if recommendation else 'not_met', None: 'needs_evidence'}
        findings.append(Finding(field, clause, statuses[value], page))
    return tuple(findings)
