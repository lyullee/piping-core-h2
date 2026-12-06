"""Cathodic protection evidence for buried facilities under GR-5.3.1.1(c)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .ip106_hydrostatic import _number

def _review_corrosion_checks(checks):
    findings = []
    for field, clause, page, conditions, value, advisory in checks:
        if any((item is not None and type(item) is not bool for item in (*conditions, value))):
            raise ValueError(f'{field}: evidence and conditions must be bool or None')
        if False in conditions:
            status = 'not_applicable'
        elif None in conditions or value is None:
            status = 'needs_evidence'
        elif value:
            status = 'met'
        else:
            status = 'recommended_action' if advisory else 'not_met'
        findings.append(Finding(field, clause, status, page))
    return tuple(findings)

def review_external_corrosion(*, evaluation_procedures_established=None, corrective_action_needed=None, commensurate_corrective_actions_taken=None, buried_facility=None, survey_and_maintenance_records_reviewed_promptly=None, exposed_during_maintenance_or_construction=None, coating_and_metal_visually_examined=None, cathodic_protection_installed=None, cathodic_protection_effectiveness_monitored=None, continuing_corrosion_threatens_safety=None, mitigation_taken_and_maintained=None, mitigation_shown_inadequate=None, segment_reconditioned_or_replaced_and_protected=None, adverse_electrical_interference_detected=None, adverse_interference_mitigated=None, interference_mitigation_facilities_present=None, interference_facilities_monitored_periodically=None, metallic_casing_on_protected_main_or_pipeline=None, necessary_casing_isolation_maintained=None, timely_short_detection_tests_performed=None, casing_short_renders_protection_ineffective=None, carrier_pipe_corrosion_found_inside_casing=None, casing_corrosion_rate_reduced_to_acceptable_level=None, above_ground_exposed_to_atmosphere=None, periodically_examined_for_surface_corrosion=None, above_ground_corrosion_threatens_safety=None, above_ground_facility_reconditioned_or_replaced=None, near_ground_surfaces_given_special_consideration=None) -> tuple[Finding, ...]:
    """Review corrosion program, buried-facility controls, and atmospheric exposure."""
    casing_triggers = (casing_short_renders_protection_ineffective, carrier_pipe_corrosion_found_inside_casing)
    if any((value is not None and type(value) is not bool for value in casing_triggers)):
        raise ValueError('Casing conditions must be bool or None')
    casing_remediation = True if True in casing_triggers else None if None in casing_triggers else False
    buried = (buried_facility,)
    casing = (*buried, metallic_casing_on_protected_main_or_pipeline)
    atmospheric = (above_ground_exposed_to_atmosphere,)
    return _review_corrosion_checks((('evaluation_procedures_established', 'GR-5.3.1', _piping_reference_rc3('rc3:b3112.gr53_corrosion:54:58'), (), evaluation_procedures_established, False), ('commensurate_corrective_actions_taken', 'GR-5.3.1', _piping_reference_rc3('rc3:b3112.gr53_corrosion:55:62'), (corrective_action_needed,), commensurate_corrective_actions_taken, False), ('survey_and_maintenance_records_reviewed_promptly', 'GR-5.3.1.1(a)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:56:81'), buried, survey_and_maintenance_records_reviewed_promptly, False), ('coating_and_metal_visually_examined', 'GR-5.3.1.1(a)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:57:68'), (*buried, exposed_during_maintenance_or_construction), coating_and_metal_visually_examined, False), ('cathodic_protection_effectiveness_monitored', 'GR-5.3.1.1(a)(3)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:58:76'), (*buried, cathodic_protection_installed), cathodic_protection_effectiveness_monitored, False), ('mitigation_taken_and_maintained', 'GR-5.3.1.1(b)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:59:64'), (*buried, continuing_corrosion_threatens_safety), mitigation_taken_and_maintained, False), ('segment_reconditioned_or_replaced_and_protected', 'GR-5.3.1.1(b)(2)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:60:80'), (*buried, mitigation_shown_inadequate), segment_reconditioned_or_replaced_and_protected, False), ('adverse_interference_mitigated', 'GR-5.3.1.1(d)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:61:60'), (*buried, adverse_electrical_interference_detected), adverse_interference_mitigated, False), ('interference_facilities_monitored_periodically', 'GR-5.3.1.1(d)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:62:76'), (*buried, interference_mitigation_facilities_present), interference_facilities_monitored_periodically, False), ('necessary_casing_isolation_maintained', 'GR-5.3.1.1(e)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:63:67'), casing, necessary_casing_isolation_maintained, False), ('timely_short_detection_tests_performed', 'GR-5.3.1.1(e)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:64:68'), casing, timely_short_detection_tests_performed, False), ('casing_corrosion_rate_reduced_to_acceptable_level', 'GR-5.3.1.1(e)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:65:79'), (*casing, casing_remediation), casing_corrosion_rate_reduced_to_acceptable_level, False), ('periodically_examined_for_surface_corrosion', 'GR-5.3.1.2', _piping_reference_rc3('rc3:b3112.gr53_corrosion:66:70'), atmospheric, periodically_examined_for_surface_corrosion, False), ('above_ground_facility_reconditioned_or_replaced', 'GR-5.3.1.2', _piping_reference_rc3('rc3:b3112.gr53_corrosion:67:74'), (*atmospheric, above_ground_corrosion_threatens_safety), above_ground_facility_reconditioned_or_replaced, False), ('near_ground_surfaces_given_special_consideration', 'GR-5.3.1.2', _piping_reference_rc3('rc3:b3112.gr53_corrosion:68:75'), atmospheric, near_ground_surfaces_given_special_consideration, False)))

def review_internal_corrosion(*, leak_and_repair_records_examined=None, pipe_part_removed=None, accessible_surfaces_examined_and_evaluated=None, internal_corrosion_evidence_found=None, gas_analyzed_for_corrosive_agents=None, liquids_or_solids_removed=None, removed_material_analyzed=None, detrimental_corrosion_found=None, corrective_measures_taken=None, cleaning_pig_used=None, cleaning_pig_selection_evaluated=None, chemical_additive_system_present=None, chemical_additive_system_checked_periodically=None, coupons_and_test_spools_evaluated_periodically=None, corrosion_probes_checked_periodically=None, internal_corrosion_records_maintained=None, records_used_for_program_changes=None, remaining_wall_measured_periodically=None, corrosion_threatens_safety=None, portion_repaired_or_reconditioned=None, further_corrosion_mitigated=None, chemical_treatment_applied=None, chemical_treatment_protects_affected_piping=None, contaminant_holdup_control_selected=None, low_point_removal_or_reduced_holdup=None, internal_coating_selected=None, internal_coating_applied=None) -> tuple[Finding, ...]:
    """Review internal corrosion detection, corrective measures, and ongoing evaluation."""
    prefix = 'GR-5.3.1.3'
    return _review_corrosion_checks((('leak_and_repair_records_examined', prefix + '(a)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:88:64'), (), leak_and_repair_records_examined, False), ('accessible_surfaces_examined_and_evaluated', prefix + '(a)(2)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:89:74'), (pipe_part_removed,), accessible_surfaces_examined_and_evaluated, False), ('gas_analyzed_for_corrosive_agents', prefix + '(a)(3)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:90:65'), (internal_corrosion_evidence_found,), gas_analyzed_for_corrosive_agents, False), ('removed_material_analyzed', prefix + '(a)(4)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:91:57'), (liquids_or_solids_removed,), removed_material_analyzed, False), ('corrective_measures_taken', prefix + '(b)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:92:54'), (detrimental_corrosion_found,), corrective_measures_taken, False), ('cleaning_pig_selection_evaluated', prefix + '(b)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:93:64'), (cleaning_pig_used,), cleaning_pig_selection_evaluated, False), ('chemical_treatment_protects_affected_piping', prefix + '(b)(2)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:94:75'), (chemical_treatment_applied,), chemical_treatment_protects_affected_piping, False), ('low_point_removal_or_reduced_holdup', prefix + '(b)(3)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:96:67'), (contaminant_holdup_control_selected,), low_point_removal_or_reduced_holdup, False), ('internal_coating_applied', prefix + '(b)(4)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:98:56'), (internal_coating_selected,), internal_coating_applied, False), ('chemical_additive_system_checked_periodically', prefix + '(c)(1)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:100:77'), (chemical_additive_system_present,), chemical_additive_system_checked_periodically, False), ('coupons_and_test_spools_evaluated_periodically', prefix + '(c)(2)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:101:78'), (), coupons_and_test_spools_evaluated_periodically, False), ('corrosion_probes_checked_periodically', prefix + '(c)(3)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:102:69'), (), corrosion_probes_checked_periodically, False), ('internal_corrosion_records_maintained', prefix + '(c)(4)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:103:69'), (), internal_corrosion_records_maintained, False), ('records_used_for_program_changes', prefix + '(c)(4)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:104:64'), (), records_used_for_program_changes, True), ('remaining_wall_measured_periodically', prefix + '(c)(5)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:105:68'), (), remaining_wall_measured_periodically, False), ('portion_repaired_or_reconditioned', prefix + '(d)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:106:62'), (corrosion_threatens_safety,), portion_repaired_or_reconditioned, False), ('further_corrosion_mitigated', prefix + '(d)', _piping_reference_rc3('rc3:b3112.gr53_corrosion:107:56'), (corrosion_threatens_safety,), further_corrosion_mitigated, False)))

def review_corroded_pipe_disposition(*, prescribed_allowable_pressure, remaining_allowable_pressure=None, disposition=None, repair_completed=None, reduced_operating_pressure=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    prescribed = _number(prescribed_allowable_pressure, 'prescribed allowable pressure', positive=True)
    remaining = None if remaining_allowable_pressure is None else _number(remaining_allowable_pressure, 'remaining allowable pressure')
    if remaining is not None and remaining < 0:
        raise ValueError('Remaining allowable pressure cannot be negative')
    if disposition not in (None, 'repair', 'recondition', 'replace', 'reduce_pressure'):
        raise ValueError('Unknown corroded pipe disposition')
    if reduced_operating_pressure is not None and disposition != 'reduce_pressure':
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr53_corrosion:124:25'))
    reduced = None if reduced_operating_pressure is None else _number(reduced_operating_pressure, 'reduced operating pressure')
    if reduced is not None and reduced < 0:
        raise ValueError('Reduced operating pressure cannot be negative')
    deficient = None if remaining is None else remaining < prescribed
    clause = 'GR-5.3.2'
    return _review_corrosion_checks((('remaining_strength_assessed', clause, _piping_reference_rc3('rc3:b3112.gr53_corrosion:132:48'), (), True if remaining is not None else None, False), ('disposition_identified', clause, _piping_reference_rc3('rc3:b3112.gr53_corrosion:133:43'), (deficient,), True if disposition is not None else None, False), ('repair_reconditioning_or_replacement_completed', clause, _piping_reference_rc3('rc3:b3112.gr53_corrosion:134:67'), (deficient, None if disposition is None else disposition != 'reduce_pressure'), repair_completed, False), ('reduced_operating_pressure_within_remaining_strength', clause, _piping_reference_rc3('rc3:b3112.gr53_corrosion:136:73'), (deficient, None if disposition is None else disposition == 'reduce_pressure'), None if remaining is None or reduced is None else reduced <= remaining, False)))

@owned_record
@dataclass(frozen=True)
class CathodicProtectionReview:
    adequate_protection: bool | None
    findings: tuple[Finding, ...]

def review_cathodic_protection(*, facility_potential_cse_v=None, protective_current_shift_mv=None, polarization_shift_cse_mv=None, facility_to_electrolyte_v=None, tafel_onset_v=None, net_protective_current_demonstrated=None, other_adequate_control_demonstrated=None, examinations_maintain_effective_operation=None, periodic_electrical_tests_performed=None, examination_type_frequency_and_locations_adequate=None, frequency_risk_factors_considered=None, surveys_indicate_inadequate_protection=None, corrective_measures_taken=None) -> CathodicProtectionReview:
    """See the public API and extraction documentation."""
    if any((isinstance(value, Enum) for value in (facility_potential_cse_v, protective_current_shift_mv, polarization_shift_cse_mv, facility_to_electrolyte_v, tafel_onset_v))):
        raise ValueError('Cathodic protection voltages and shifts require native exact numbers')

    def at_least_as_negative(value, limit, field):
        return None if value is None else _number(value, field) <= limit
    tafel = None
    if facility_to_electrolyte_v is not None:
        _number(facility_to_electrolyte_v, _piping_reference_rc3('rc3:b3112.gr53_corrosion:166:43'))
    if tafel_onset_v is not None:
        threshold = _number(tafel_onset_v, 'Tafel onset potential')
        tafel = at_least_as_negative(facility_to_electrolyte_v, threshold, _piping_reference_rc3('rc3:b3112.gr53_corrosion:169:75'))
    criteria = (('facility_potential', '(-a)', at_least_as_negative(facility_potential_cse_v, Fraction(-_piping_reference_rc3('rc3:b3112.gr53_corrosion:172:96'), _piping_reference_rc3('rc3:b3112.gr53_corrosion:172:100')), 'CSE potential')), ('protective_current_shift', '(-b)', at_least_as_negative(protective_current_shift_mv, -_piping_reference_rc3('rc3:b3112.gr53_corrosion:173:96'), 'current shift')), ('polarization_shift', '(-c)', at_least_as_negative(polarization_shift_cse_mv, -_piping_reference_rc3('rc3:b3112.gr53_corrosion:174:88'), 'polarization shift')), ('tafel_potential', '(-d)', tafel), ('net_protective_current', '(-e)', net_protective_current_demonstrated), ('other_adequate_control', '(-f)', other_adequate_control_demonstrated))
    clause = 'GR-5.3.1.1(c)'
    checks = (('examinations_maintain_effective_operation', '(1)', examinations_maintain_effective_operation), ('periodic_electrical_tests_performed', '(2)', periodic_electrical_tests_performed), ('examination_type_frequency_and_locations_adequate', '(3)', examination_type_frequency_and_locations_adequate), *((field, '(5)' + paragraph, value) for field, paragraph, value in criteria))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = []
    for field, paragraph, value in checks + (('frequency_risk_factors_considered', '(3)', frequency_risk_factors_considered), ('surveys_indicate_inadequate_protection', '(4)', surveys_indicate_inadequate_protection), ('corrective_measures_taken', '(4)', corrective_measures_taken)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    for field, paragraph, value in checks:
        findings.append(Finding(field, clause + paragraph, statuses[value], 74))
    recommendation = 'recommended_action' if frequency_risk_factors_considered is False else statuses[frequency_risk_factors_considered]
    findings.append(Finding('frequency_risk_factors_considered', clause + '(3)', recommendation, 74))
    results = tuple((value for _, _, value in criteria))
    adequate = True if True in results else None if None in results else False
    findings.append(Finding('at_least_one_protection_criterion_met', clause + '(5)', statuses[adequate], 74))
    if surveys_indicate_inadequate_protection is True or adequate is False:
        correction = statuses[corrective_measures_taken]
    elif surveys_indicate_inadequate_protection is False:
        correction = 'not_applicable'
    else:
        correction = 'needs_evidence'
    findings.append(Finding('corrective_measures_taken', clause + '(4)', correction, 74))
    return CathodicProtectionReview(adequate, tuple(findings))
