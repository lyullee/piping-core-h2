"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _finding(field, paragraph, value, page, *, applies=True):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'PL-3.18.' + paragraph, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value] if applies else 'not_applicable', page)

@owned_record
@dataclass(frozen=True)
class ServiceTestReview:
    route: str
    minimum_standup_test_psig: Fraction | None
    findings: tuple[Finding, ...]
    operating_hoop_stress_fraction_of_smys: Fraction | None = None

def review_service_test(*, proposed_maximum_operating_pressure_psig, operating_hoop_stress, smys, coating_can_temporarily_seal_leak: bool | None=None, tested_after_construction_and_before_service: bool | None=None, leak_tightness_demonstrated: bool | None=None, main_connection_included: bool | None=None, main_connection_inclusion_feasible: bool | None=None, air_or_gas_standup_test: bool | None=None, test_pressure_psig=None, duration_minutes=None, main_test_requirements_per_pl310_met: bool | None=None) -> ServiceTestReview:
    """Select a test route for a steel service line, with hoop stress and SMYS in common units."""
    pressure = _dimension(proposed_maximum_operating_pressure_psig, 'proposed pressure', allow_zero=True)
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl318_service_lines:42:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    hoop_fraction = hoop / strength
    for value in (coating_can_temporarily_seal_leak, tested_after_construction_and_before_service, leak_tightness_demonstrated, main_connection_included, main_connection_inclusion_feasible, air_or_gas_standup_test, main_test_requirements_per_pl310_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Service test applicability evidence must be bool or None')
    test_pressure = None if test_pressure_psig is None else _dimension(test_pressure_psig, 'standup test pressure', allow_zero=True)
    duration = None if duration_minutes is None else _dimension(duration_minutes, _piping_reference_rc3('rc3:b3112.pl318_service_lines:51:82'), allow_zero=True)
    connection_ok = True if main_connection_included is True or main_connection_inclusion_feasible is False else False if main_connection_included is False and main_connection_inclusion_feasible is True else None
    findings = [_finding('tested_after_construction_and_before_service', '1(e)', tested_after_construction_and_before_service, _piping_reference_rc3('rc3:b3112.pl318_service_lines:56:119')), _finding('leak_tightness_demonstrated', '1(e)', leak_tightness_demonstrated, _piping_reference_rc3('rc3:b3112.pl318_service_lines:57:85')), _finding('main_connection_tested_if_feasible', '1(e)', connection_ok, _piping_reference_rc3('rc3:b3112.pl318_service_lines:58:78'))]
    if hoop_fraction >= Fraction(_piping_reference_rc3('rc3:b3112.pl318_service_lines:60:33'), _piping_reference_rc3('rc3:b3112.pl318_service_lines:60:36')):
        findings.append(_finding('main_test_requirements_per_pl310_met', '1(e)(2)', main_test_requirements_per_pl310_met, 166))
        return ServiceTestReview('pl310_main', None, tuple(findings), hoop_fraction)
    if pressure < 1 and coating_can_temporarily_seal_leak is None:
        findings.append(_finding('coating_can_temporarily_seal_leak_established', '1(e)(1)', None, 165))
        return ServiceTestReview('needs_evidence', None, tuple(findings), hoop_fraction)
    low_pressure_unsealed = pressure < 1 and coating_can_temporarily_seal_leak is False
    minimum = Fraction(_piping_reference_rc3('rc3:b3112.pl318_service_lines:67:23')) if low_pressure_unsealed else max(pressure, Fraction(_piping_reference_rc3('rc3:b3112.pl318_service_lines:67:80')))
    paragraph = '1(e)(1)' if low_pressure_unsealed else '1(e)(2)'
    findings.extend((_finding('air_or_gas_standup_test', paragraph, air_or_gas_standup_test, _piping_reference_rc3('rc3:b3112.pl318_service_lines:70:80')), _finding('standup_test_pressure_meets_minimum', paragraph, None if test_pressure is None else test_pressure >= minimum, _piping_reference_rc3('rc3:b3112.pl318_service_lines:72:48')), _finding('standup_test_held_at_least_five_minutes', paragraph, None if duration is None else duration >= _piping_reference_rc3('rc3:b3112.pl318_service_lines:74:34'), _piping_reference_rc3('rc3:b3112.pl318_service_lines:74:37'))))
    return ServiceTestReview('standup', minimum, tuple(findings), hoop_fraction)

@owned_record
@dataclass(frozen=True)
class ServiceDesignReview:
    minimum_design_pressure_psig: Fraction
    findings: tuple[Finding, ...]

def review_service_design(**inputs) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    return evaluate_service_design(**inputs).findings

def evaluate_service_design(*, proposed_operating_pressure_psig, design_pressure_psig=None, gr2_steel_pipe_met: bool | None=None, design_per_pl371: bool | None=None, strain_and_external_loading_acceptable: bool | None=None, underground: bool, permitted_joint_method_and_qualification_met: bool | None=None, joint_method: str | None=None, joining_qualification_met: bool | None=None) -> ServiceDesignReview:
    """Review the minimum pressure basis and applicable steel service-line design evidence."""
    if type(underground) is not bool:
        raise ValueError('underground must be bool')
    if joining_qualification_met is not None and type(joining_qualification_met) is not bool:
        raise ValueError('joining_qualification_met must be bool or None')
    if permitted_joint_method_and_qualification_met is not None and type(permitted_joint_method_and_qualification_met) is not bool:
        raise ValueError('permitted_joint_method_and_qualification_met must be bool or None')
    if joint_method is not None and type(joint_method) is not str:
        raise ValueError('joint_method must be a native string')
    joint_ok = permitted_joint_method_and_qualification_met
    if underground and joint_ok is None and (joint_method is not None):
        if joint_method in ('welded', 'brazed'):
            joint_ok = joining_qualification_met
        else:
            joint_ok = joint_method in ('threaded_and_coupled', 'compression_fitting')
    minimum = max(Fraction(_piping_reference_rc3('rc3:b3112.pl318_service_lines:112:27')), _dimension(proposed_operating_pressure_psig, _piping_reference_rc3('rc3:b3112.pl318_service_lines:112:78'), allow_zero=True))
    findings = [_finding('gr2_steel_pipe_met', '2(a)(1)', gr2_steel_pipe_met, _piping_reference_rc3('rc3:b3112.pl318_service_lines:114:70')), _finding('design_per_pl371', '2(a)(2)', design_per_pl371, _piping_reference_rc3('rc3:b3112.pl318_service_lines:115:66')), _finding('design_pressure_meets_minimum', '2(a)(2)', None if design_pressure_psig is None else _dimension(design_pressure_psig, _piping_reference_rc3('rc3:b3112.pl318_service_lines:117:55'), allow_zero=True) >= minimum, _piping_reference_rc3('rc3:b3112.pl318_service_lines:117:103')), _finding('strain_and_external_loading_acceptable', '2(a)(3)', strain_and_external_loading_acceptable, _piping_reference_rc3('rc3:b3112.pl318_service_lines:118:110'))]
    findings.append(_finding('permitted_joint_method_and_qualification_met', '2(a)(4)', joint_ok if underground else None, 166, applies=underground))
    return ServiceDesignReview(minimum, tuple(findings))

@owned_record
@dataclass(frozen=True)
class ServiceValveEvidence:
    conforms_to_pl222: bool | None = None
    heat_vulnerable_soft_seat: bool | None = None
    meter_bar_bypass_valve: bool | None = None
    inside_building_or_hazardous_confined_location: bool | None = None
    core_removal_with_household_tools_minimized: bool | None = None
    operator_confirmed_suitability_by_testing_or_test_review: bool | None = None
    equivalent_to_pressure_lubricated_or_needle_valve: bool | None = None
    other_type_suitability_demonstrated_by_test: bool | None = None
    new_or_replacement_line: bool | None = None
    valve_readily_accessible_from_outside: bool | None = None
    upstream_of_meter_or_regulator_as_applicable: bool | None = None
    serves_large_assembly_building: bool | None = None
    outside_valve_installed: bool | None = None
    underground_valve: bool | None = None
    covered_durable_operable_box_or_standpipe: bool | None = None
    box_or_standpipe_independently_supported: bool | None = None

def review_service_valve(evidence: ServiceValveEvidence, *, operating_pressure_psig, nps, high_pressure_service: bool, design_operating_pressure_psig=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    pressure = _dimension(operating_pressure_psig, _piping_reference_rc3('rc3:b3112.pl318_service_lines:151:51'), allow_zero=True)
    design_operating_pressure = pressure if design_operating_pressure_psig is None else _dimension(design_operating_pressure_psig, 'design operating pressure', allow_zero=True)
    size = _dimension(nps, 'service line NPS')
    if type(high_pressure_service) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl318_service_lines:156:25'))
    _validate_evidence(evidence)
    soft = evidence.heat_vulnerable_soft_seat
    bypass = evidence.meter_bar_bypass_valve
    outside = True if pressure > 10 or size >= 2 else evidence.serves_large_assembly_building
    findings = [_finding('conforms_to_pl222', '1(b)(1)', evidence.conforms_to_pl222, _piping_reference_rc3('rc3:b3112.pl318_service_lines:162:77')), Finding('heat_vulnerable_soft_seat_avoided', 'PL-3.18.1(b)(2)', {True: 'recommendation_not_met', False: 'met', None: 'needs_evidence'}[soft], _piping_reference_rc3('rc3:b3112.pl318_service_lines:164:94')), _finding('not_a_meter_bar_bypass_valve', '1(b)(3)', None if bypass is None else not bypass, _piping_reference_rc3('rc3:b3112.pl318_service_lines:165:100')), _finding('upstream_of_meter_or_regulator_as_applicable', '1(c)(2)', evidence.upstream_of_meter_or_regulator_as_applicable, _piping_reference_rc3('rc3:b3112.pl318_service_lines:167:72'))]
    alternatives = (evidence.equivalent_to_pressure_lubricated_or_needle_valve, evidence.other_type_suitability_demonstrated_by_test)
    valve_type_ok = True if True in alternatives else None if None in alternatives else False
    findings.append(_finding('permitted_valve_type_or_tested_equivalent', '1(b)(6)', valve_type_ok, 165, applies=design_operating_pressure > 60))
    for field, clause, applies in (('core_removal_with_household_tools_minimized', '1(b)(4)', evidence.inside_building_or_hazardous_confined_location if pressure > _piping_reference_rc3('rc3:b3112.pl318_service_lines:176:79') else False), ('operator_confirmed_suitability_by_testing_or_test_review', '1(b)(5)', high_pressure_service), ('valve_readily_accessible_from_outside', '1(c)(1)', evidence.new_or_replacement_line), ('outside_valve_installed', '1(c)(3)', outside), ('covered_durable_operable_box_or_standpipe', '1(c)(4)', evidence.underground_valve), ('box_or_standpipe_independently_supported', '1(c)(4)', evidence.underground_valve)):
        findings.append(_finding(field, clause, getattr(evidence, field) if applies else None, 165, applies=applies is not False))
    return tuple(findings)

def _validate_evidence(evidence):
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')

@owned_record
@dataclass(frozen=True)
class ServiceInstallationEvidence:
    depth_protects_from_external_loads_and_local_activity: bool | None = None
    coated_pipe_in_bore: bool | None = None
    coating_protected_during_installation: bool | None = None
    coated_pipe_left_as_bore_or_drive_pipe: bool | None = None
    coating_durability_demonstrated_in_site_soil: bool | None = None
    rocky_open_bore_with_likely_significant_coating_damage: bool | None = None
    below_grade_foundation_penetration: bool | None = None
    foundation_sleeve_or_corrosion_protection: bool | None = None
    foundation_seal_prevents_gas_and_water_entry: bool | None = None
    underground_under_building: bool | None = None
    gas_tight_conduit: bool | None = None
    supplies_building_above_line: bool | None = None
    conduit_extends_to_usable_accessible_space: bool | None = None
    conduit_end_sealed_against_gas_entry: bool | None = None
    casing_vented_at_safe_location: bool | None = None
    significant_coating_damage_possible_from_boring_or_driving: bool | None = None
    oversized_bore_or_casing_provided: bool | None = None

def review_service_installation(evidence: ServiceInstallationEvidence, *, cover_in=None, warning_tape_height_in=None, main_connection_position: str | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    _validate_evidence(evidence)
    if main_connection_position is not None and (type(main_connection_position) is not str or main_connection_position not in ('top', 'side', 'other')):
        raise ValueError('Specify top, side or other connection position')
    position_status = _piping_reference('b3112.pl318_service_lines:223:22')
    findings = [_finding('depth_protects_from_external_loads_and_local_activity', '1(a)', evidence.depth_protects_from_external_loads_and_local_activity, _piping_reference_rc3('rc3:b3112.pl318_service_lines:228:81')), _finding('cover_at_least_24_inches', '1(a)', None if cover_in is None else _dimension(cover_in, 'cover', allow_zero=True) >= _piping_reference_rc3('rc3:b3112.pl318_service_lines:230:67'), _piping_reference_rc3('rc3:b3112.pl318_service_lines:230:71')), _finding('warning_tape_six_inches_above_line', '1(a)', None if warning_tape_height_in is None else _dimension(warning_tape_height_in, 'warning tape height', allow_zero=True) == _piping_reference_rc3('rc3:b3112.pl318_service_lines:232:95'), _piping_reference_rc3('rc3:b3112.pl318_service_lines:232:98')), Finding('top_or_side_main_connection', 'PL-3.18.1(d)', position_status[main_connection_position], _piping_reference_rc3('rc3:b3112.pl318_service_lines:233:106')), Finding('top_main_connection_preferred', 'PL-3.18.1(d)', _piping_reference('b3112.pl318_service_lines:233:16')[main_connection_position], _piping_reference_rc3('rc3:b3112.pl318_service_lines:235:97'))]
    rocky = evidence.rocky_open_bore_with_likely_significant_coating_damage
    damage_possible = evidence.significant_coating_damage_possible_from_boring_or_driving
    status = 'not_applicable' if damage_possible is False else {True: 'met', False: 'recommendation_not_met', None: 'needs_evidence'}[evidence.oversized_bore_or_casing_provided if damage_possible else None]
    findings.append(Finding('oversized_bore_or_casing_provided', 'PL-3.18.2(b)(2)', status, 166))
    findings.append(_finding('prohibited_rocky_open_bore_installation_avoided', '2(c)', None if rocky is None else not rocky, 166))
    under = evidence.underground_under_building
    supplies = evidence.supplies_building_above_line
    supplying_under_building = False if False in (under, supplies) else None if None in (under, supplies) else True
    for field, clause, applies in (('coating_protected_during_installation', '2(b)(1)', evidence.coated_pipe_in_bore), ('coating_durability_demonstrated_in_site_soil', '2(b)(2)', evidence.coated_pipe_left_as_bore_or_drive_pipe), ('foundation_sleeve_or_corrosion_protection', '2(d)(1)', evidence.below_grade_foundation_penetration), ('foundation_seal_prevents_gas_and_water_entry', '2(d)(1)', evidence.below_grade_foundation_penetration), ('gas_tight_conduit', '2(d)(2)', under), ('conduit_extends_to_usable_accessible_space', '2(d)(2)', supplying_under_building), ('conduit_end_sealed_against_gas_entry', '2(d)(2)', under), ('casing_vented_at_safe_location', '2(d)(2)', under)):
        findings.append(_finding(field, clause, getattr(evidence, field) if applies else None, 166, applies=applies is not False))
    return tuple(findings)
