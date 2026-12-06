"""Evidence reviews for IP-6 piping movements and support design objectives."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .gr52_operations import _both_conditions, _work_control_finding
from .ip106_hydrostatic import _number

def normalize_segment_displacement_stress(stress, *, operating_modulus, ambient_modulus):
    """Normalize a stress computed with the segment's operating modulus to ambient."""
    stress = _number(stress, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:10:29'))
    operating = _number(operating_modulus, 'operating elastic modulus', positive=True)
    ambient = _number(ambient_modulus, 'ambient elastic modulus', positive=True)
    return stress * ambient / operating

def review_flexibility_analysis_basis(*, combined_displacements=None, earth_settlement_exception_used=None, excessive_local_strain_avoided=None, excessive_end_reactions_avoided=None, unbalanced_system=None, appropriate_ip615_analysis_used=None, modulus_variation_significant=None, operating_moduli_used_per_segment=None, ambient_modulus_adjustment_applied_per_segment=None, governing_displacement_cycle_used=None, average_axial_stress_significant=None, average_axial_stress_included=None, cold_spring_used=None, no_cold_spring_credit_in_stress_range=None, cold_spring_accounted_for_in_thrusts_and_moments=None, balanced_layout_sought=None, restraint_flexibility_used=None, restraints_modeled_as_rigid=None, proportional_stress_strain_assumed=None, uniform_size=None, expansion_or_contraction_concentrated_in_short_offset=None):
    """Review assumptions and analysis evidence under IP-6.1.3."""
    checks = (('combined_displacements', '(a)(4)', True, combined_displacements, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:31:75')), ('excessive_local_strain_avoided', '(a)(3)', earth_settlement_exception_used, excessive_local_strain_avoided, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:32:118')), ('excessive_end_reactions_avoided', '(a)(3)', earth_settlement_exception_used, excessive_end_reactions_avoided, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:33:120')), ('appropriate_ip615_analysis_used', '(b)(2)', unbalanced_system, appropriate_ip615_analysis_used, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:34:106')), ('operating_moduli_used_per_segment', '(b)(2)(-d)', modulus_variation_significant, operating_moduli_used_per_segment, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:35:126')), ('ambient_modulus_adjustment_applied_per_segment', '(b)(2)(-d)', modulus_variation_significant, ambient_modulus_adjustment_applied_per_segment, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:37:57')), ('governing_displacement_cycle_used', '(c)(2)', True, governing_displacement_cycle_used, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:38:97')), ('average_axial_stress_included', '(c)(3)', average_axial_stress_significant, average_axial_stress_included, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:39:117')), ('no_cold_spring_credit_in_stress_range', '(d)', cold_spring_used, no_cold_spring_credit_in_stress_range, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:40:114')), ('cold_spring_accounted_for_in_thrusts_and_moments', '(d)', cold_spring_used, cold_spring_accounted_for_in_thrusts_and_moments, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:42:59')))
    findings = tuple((_work_control_finding(field, 'IP-6.1.3' + item, applies, value, page=page) for field, item, applies, value, page in checks))
    if restraint_flexibility_used is not None and type(restraint_flexibility_used) is not bool:
        raise ValueError('restraint_flexibility_used must be bool or None')
    if restraints_modeled_as_rigid is not None and type(restraints_modeled_as_rigid) is not bool:
        raise ValueError('restraints_modeled_as_rigid must be bool or None')
    if proportional_stress_strain_assumed is not None and type(proportional_stress_strain_assumed) is not bool:
        raise ValueError('proportional_stress_strain_assumed must be bool or None')
    short_offset_indicator = _both_conditions(uniform_size, expansion_or_contraction_concentrated_in_short_offset)
    return (*findings, _work_control_finding('balanced_layout_sought', 'IP-6.1.3(b)(1)', True, balanced_layout_sought, advisory=True, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:54:102')), _work_control_finding('restraint_flexibility_consistent_with_model', 'IP-6.1.3(a)(2)', restraint_flexibility_used, None if restraints_modeled_as_rigid is None else not restraints_modeled_as_rigid, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:57:95')), _work_control_finding('proportional_stress_strain_assumption_avoided', 'IP-6.1.3(b)(2)', unbalanced_system, None if proportional_stress_strain_assumed is None else not proportional_stress_strain_assumed, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:61:13')), _work_control_finding('short_offset_unbalance_considered', _piping_reference_rc3('rc3:b3112.ip6_design_objectives:63:45'), short_offset_indicator, unbalanced_system, advisory=True, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:64:47')))

def review_flexibility_applicability(*, thermal_or_other_imposed_movement=None, flexibility_and_stress_analysis_requirements_met=None, special_axial_displacement_case=None, average_axial_stress_considered=None):
    """See the public API and extraction documentation."""
    findings = (_work_control_finding('flexibility_and_stress_analysis_requirements_met', 'IP-6.1', thermal_or_other_imposed_movement, flexibility_and_stress_analysis_requirements_met, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:74:98')),)
    if special_axial_displacement_case is not None or average_axial_stress_considered is not None:
        findings += (_work_control_finding('average_axial_displacement_stress_considered', 'IP-6.1(c)', special_axial_displacement_case, average_axial_stress_considered, page=_piping_reference_rc3('rc3:b3112.ip6_design_objectives:79:83')),)
    return findings

def review_flexibility_calculation_basis(*, bending_or_torsion_predominant=None, ip2210d_limits_used=None, nonferrous_outside_low_cycle=None, nonferrous_stress_range_basis_reviewed=None, nominal_dimensions_used=None, directly_applicable_factors_available=None, appendix_d_covers_component=None, appendix_d_factors_used=None, geometry_comparison_used=None, comparable_geometry_documented=None):
    """See the public API and extraction documentation."""
    for field, value in locals().copy().items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    appendix_d_applies = False if directly_applicable_factors_available is True or appendix_d_covers_component is False else True if directly_applicable_factors_available is False and appendix_d_covers_component is True else None
    checks = (('ip2210d_limits_used', '(d)(1)', bending_or_torsion_predominant, ip2210d_limits_used, False), ('nonferrous_stress_range_basis_reviewed', '(d)(2)', nonferrous_outside_low_cycle, nonferrous_stress_range_basis_reviewed, True), ('nominal_dimensions_used', '(e)', True, nominal_dimensions_used, False), ('appendix_d_factors_used', '(f)', appendix_d_applies, appendix_d_factors_used, False), ('comparable_geometry_documented', '(f)', geometry_comparison_used, comparable_geometry_documented, False))
    return tuple((_work_control_finding(field, 'IP-6.1.4' + paragraph, applies, value, advisory=advisory, page=115) for field, paragraph, applies, value, advisory in checks))

def review_flexibility_requirements(*, stress_range=None, allowable_stress_range=None, reactions_acceptable=None, movements_within_limits=None, movements_accounted_for=None, overstress_and_fatigue_prevented=None, joint_leakage_prevented=None, detrimental_stress_or_distortion_prevented=None, inherent_flexibility_adequate=None, additional_flexibility_provided=None, additional_means_considered=None, end_force_restraints_needed=None, suitable_end_force_restraints_provided=None, expansion_joint_or_similar_device_used=None, device_stiffness_considered=None):
    """Review IP-6.1.1, .2, and .8 with a stress pair on one consistent basis."""
    stress = None if stress_range is None else _number(stress_range, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:122:69'))
    limit = None if allowable_stress_range is None else _number(allowable_stress_range, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:123:88'))
    if any((value is not None and value < 0 for value in (stress, limit))):
        raise ValueError('Stress ranges must be nonnegative')
    if inherent_flexibility_adequate is not None and type(inherent_flexibility_adequate) is not bool:
        raise ValueError('inherent_flexibility_adequate must be bool or None')
    deficit = None if inherent_flexibility_adequate is None else not inherent_flexibility_adequate
    checks = (('overstress_and_fatigue_prevented', 'IP-6.1.1(a)', True, overstress_and_fatigue_prevented, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:130:107')), ('joint_leakage_prevented', 'IP-6.1.1(b)', True, joint_leakage_prevented, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:131:89')), ('detrimental_stress_or_distortion_prevented', 'IP-6.1.1(c)', True, detrimental_stress_or_distortion_prevented, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:132:127')), ('stress_range_within_limit', 'IP-6.1.2(a)', True, None if None in (stress, limit) else stress <= limit, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:133:120')), ('reactions_acceptable', 'IP-6.1.2(b)', True, reactions_acceptable, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:134:83')), ('movements_within_limits', 'IP-6.1.2(c)', True, movements_within_limits, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:135:89')), ('movements_accounted_for', 'IP-6.1.2(c)', True, movements_accounted_for, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:136:89')), ('additional_flexibility_provided', 'IP-6.1.2(c)', deficit, additional_flexibility_provided, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:137:108')), ('additional_means_considered', 'IP-6.1.8', deficit, additional_means_considered, True, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:138:96')), ('suitable_end_force_restraints_provided', 'IP-6.1.8', end_force_restraints_needed, suitable_end_force_restraints_provided, False, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:140:56')), ('device_stiffness_considered', 'IP-6.1.8', expansion_joint_or_similar_device_used, device_stiffness_considered, True, _piping_reference_rc3('rc3:b3112.ip6_design_objectives:142:44')))
    return tuple((_work_control_finding(field, clause, applies, value, advisory=advisory, page=page) for field, clause, applies, value, advisory, page in checks))

def review_piping_movements(*, clearance_calculations_needed=None, displacement_and_rotation_calculated=None, small_branch_analyzed_separately_on_stiffer_run=None, junction_linear_movement_established=None, junction_angular_movement_established=None):
    """Review clearance calculations and branch junction inputs under IP-6.1.7."""
    checks = (('displacement_and_rotation_calculated', clearance_calculations_needed, displacement_and_rotation_calculated), ('junction_linear_movement_established', small_branch_analyzed_separately_on_stiffer_run, junction_linear_movement_established), ('junction_angular_movement_established', small_branch_analyzed_separately_on_stiffer_run, junction_angular_movement_established))
    return tuple((_work_control_finding(field, 'IP-6.1.7', applies, value, page=118) for field, applies, value in checks))
SUPPORT_OBJECTIVES = _piping_reference('b3112.ip6_design_objectives:164:21')

def review_support_objectives(*, evidence=None, drainage_slope_required=None, creep_under_repeated_thermal_cycling=None):
    """Review the documented support design against IP-6.2.1(a)–(j)."""
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - {field for _, field in SUPPORT_OBJECTIVES}
    if unknown:
        raise ValueError(f'Unknown support objective evidence: {sorted(unknown)}')
    conditional = {'h': drainage_slope_required, 'i': creep_under_repeated_thermal_cycling}
    return tuple((_work_control_finding(field, f'IP-6.2.1({item})', conditional.get(item, True), evidence.get(field), page=118) for item, field in SUPPORT_OBJECTIVES))
