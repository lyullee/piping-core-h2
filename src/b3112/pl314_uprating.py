"""Steel pipeline MAOP uprating review under PL-3.14."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl313_pressure_control import MaopLimit, calculate_maop

@owned_record
@dataclass(frozen=True)
class UpratingEvidence:
    existing_features_meet_operator_criteria: bool | None = None
    written_plan_covers_applicable_requirements: bool | None = None
    design_installation_tests_classes_materials_and_equipment_reviewed: bool | None = None
    condition_determined_from_surveys_exams_and_records: bool | None = None
    necessary_corrective_actions_completed_before_uprating: bool | None = None
    satisfactory_safe_operation_evidence_available: bool | None = None
    new_code_test_considered: bool | None = None
    physical_condition_verifies_higher_pressure: bool | None = None
    generally_agrees_with_code_design_requirements: bool | None = None
    new_line_test_successfully_completed: bool | None = None
    testing_needed_and_impracticable: bool | None = None
    new_maop_consistent_with_condition_and_design: bool | None = None
    increment_plan_considers_pressure_stress_condition_and_proximity: bool | None = None
    increments_sufficient_for_timely_leak_detection: bool | None = None
    uprating_records_retained_while_in_service: bool | None = None

@owned_record
@dataclass(frozen=True)
class PressureIncrement:
    pressure: Fraction
    leak_survey_performed: bool | None = None
    hazardous_leak_found: bool | None = None
    repaired_before_next_increase: bool | None = None

@owned_record
@dataclass(frozen=True)
class UpratingReview:
    findings: tuple[Finding, ...]
    highest_exposure_maop_limit: MaopLimit | None
    class1_new_line_maop_limit: Fraction | None = None
    common_pressure_ceiling: Fraction | None = None
    route_pressure_ceiling: Fraction | None = None
    known_pressure_ceiling: Fraction | None = None
    known_pressure_margin: Fraction | None = None
    governing_pressure_bases: tuple[str, ...] = ()
    prior_test_pressure_margin: Fraction | None = None

def review_uprating(evidence: UpratingEvidence, **inputs) -> tuple[Finding, ...]:
    """Return the individual checks for a selected uprating route."""
    return evaluate_uprating(evidence, **inputs).findings

def evaluate_uprating(evidence: UpratingEvidence, *, route: str, current_maop, proposed_maop, weakest_element_design_pressure, steel_design_formula_pressure, required_new_line_test_pressure=None, prior_test_pressure=None, highest_strength_test_or_operating_pressure=None, safe_pressure_from_history=None, location_class: int | None=None, new_line_maop=None, increments: tuple[PressureIncrement, ...] | None=None, final_leak_survey_at_higher_maop: bool | None=None) -> UpratingReview:
    """See the public API and extraction documentation."""
    routes = _piping_reference('b3112.pl314_uprating:70:13')
    if type(route) is not str or route not in routes:
        raise ValueError('Select one PL-3.14(h) route')
    if not isinstance(evidence, UpratingEvidence):
        raise ValueError('Expected UpratingEvidence')
    if location_class is not None and (type(location_class) is not int or location_class not in _piping_reference('b3112.pl314_uprating:75:96')):
        raise ValueError('location_class must be 1 through 4')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    old = _dimension(current_maop, 'current MAOP')
    proposed = _dimension(proposed_maop, _piping_reference_rc3('rc3:b3112.pl314_uprating:84:41'))
    weakest = _dimension(weakest_element_design_pressure, 'weakest element design pressure')
    formula = _dimension(steel_design_formula_pressure, 'steel design formula pressure')
    for value, label in ((required_new_line_test_pressure, 'required new line test pressure'), (prior_test_pressure, 'prior test pressure'), (highest_strength_test_or_operating_pressure, 'highest exposure pressure'), (safe_pressure_from_history, 'safe historical pressure'), (new_line_maop, 'new line MAOP')):
        if value is not None:
            _dimension(value, label)
    if increments is not None:
        if not isinstance(increments, (tuple, list)):
            raise ValueError('Pressure increments require a native record inventory')
        for step in increments:
            if not isinstance(step, PressureIncrement):
                raise ValueError('Pressure increments require PressureIncrement records')
            for value in (step.leak_survey_performed, step.hazardous_leak_found, step.repaired_before_next_increase):
                if value is not None and type(value) is not bool:
                    raise ValueError('Increment evidence must be bool or None')
    if proposed <= old:
        raise ValueError('An uprating requires a higher proposed MAOP')
    findings = []
    highest_exposure_limit = None
    class1_limit = None
    prior_test_margin = None

    def add(field, suffix, value, page=163, *, recommended=False, applies=True):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-3.14' + suffix, {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value] if applies else 'not_applicable', page))
    add('proposed_maop_within_weakest_element_design_pressure', '(a)', proposed <= weakest, 162)
    add('existing_features_meet_operator_criteria', '(a)', evidence.existing_features_meet_operator_criteria, 162)
    add('written_plan_covers_applicable_requirements', '(b)', evidence.written_plan_covers_applicable_requirements, 162)
    add('design_installation_tests_classes_materials_and_equipment_reviewed', '(c)(1)', evidence.design_installation_tests_classes_materials_and_equipment_reviewed, 162)
    add('condition_determined_from_surveys_exams_and_records', '(c)(2)', evidence.condition_determined_from_surveys_exams_and_records, 162)
    add('necessary_corrective_actions_completed_before_uprating', '(c)(3)', evidence.necessary_corrective_actions_completed_before_uprating)
    safe_operation_evidence = evidence.satisfactory_safe_operation_evidence_available
    add('new_code_test_considered', '(d)', evidence.new_code_test_considered if safe_operation_evidence is False else None, recommended=True, applies=safe_operation_evidence is not True)
    add('proposed_maop_within_steel_design_formula_pressure', '(f)', proposed <= formula)
    add('uprating_records_retained_while_in_service', '(g)', evidence.uprating_records_retained_while_in_service)
    clause = f'(h)({routes[route]})'
    if route in ('prior_test', 'highest_exposure'):
        add('physical_condition_verifies_higher_pressure', clause, evidence.physical_condition_verifies_higher_pressure)
    if route == 'prior_test':
        prior_test_margin = None if prior_test_pressure is None or required_new_line_test_pressure is None else _dimension(prior_test_pressure, 'prior test pressure') - _dimension(required_new_line_test_pressure, 'required new line test pressure')
        adequate = None if prior_test_margin is None else prior_test_margin >= 0
        add('generally_agrees_with_code_design_requirements', clause, evidence.generally_agrees_with_code_design_requirements)
        add('prior_test_at_least_new_line_test_pressure', clause, adequate)
    elif route == 'new_test':
        add('new_line_test_successfully_completed', clause, evidence.new_line_test_successfully_completed)
    elif route == 'highest_exposure':
        adequate = None
        if highest_strength_test_or_operating_pressure is not None and safe_pressure_from_history is not None:
            highest_exposure_limit = calculate_maop(kind='pipeline_or_main', weakest_element_design_pressure=weakest, safe_pressure_from_history=safe_pressure_from_history, postconstruction_test_pressure=highest_strength_test_or_operating_pressure)
            adequate = proposed <= highest_exposure_limit.limit
        add('proposed_maop_within_pl3132_limit', clause, adequate)
    else:
        add('location_class_one', clause, None if location_class is None else location_class == 1)
        add('testing_needed_and_impracticable', clause, evidence.testing_needed_and_impracticable)
        add('new_maop_consistent_with_condition_and_design', clause + '(-b)', evidence.new_maop_consistent_with_condition_and_design)
        if new_line_maop is not None:
            class1_limit = Fraction(_piping_reference_rc3('rc3:b3112.pl314_uprating:159:36'), _piping_reference_rc3('rc3:b3112.pl314_uprating:159:39')) * _dimension(new_line_maop, 'new line MAOP')
        add('proposed_maop_at_most_80_percent_of_new_line', clause + '(-b)', None if class1_limit is None else proposed <= class1_limit)
    add('increment_plan_considers_pressure_stress_condition_and_proximity', '(e)', evidence.increment_plan_considers_pressure_stress_condition_and_proximity)
    add('increments_sufficient_for_timely_leak_detection', '(e)', evidence.increments_sufficient_for_timely_leak_detection)
    step_surveys = []
    step_repairs = []
    if increments is None:
        add('increment_history_documented', '(e)', None)
        add('increment_sequence_valid', '(e)', None)
        add('increments_reached_proposed_maop', '(e)', None)
    else:
        last = old
        sequence_valid = bool(increments)
        for index, step in enumerate(increments, 1):
            pressure = _dimension(step.pressure, 'increment pressure')
            step_valid = last < pressure <= proposed
            add(f'increment_{index}_increases_without_exceeding_target', '(e)', step_valid)
            sequence_valid = sequence_valid and step_valid
            add(f'increment_{index}_leak_survey_performed', '(e)', step.leak_survey_performed)
            step_surveys.append(step.leak_survey_performed)
            if step.hazardous_leak_found is not None and type(step.hazardous_leak_found) is not bool:
                raise ValueError('Hazardous leak evidence must be bool or None')
            if index < len(increments) and step.hazardous_leak_found is not False:
                repaired = step.repaired_before_next_increase if step.hazardous_leak_found else None
                add(f'increment_{index}_hazardous_leak_repaired_before_next_increase', '(e)', repaired)
                step_repairs.append(repaired)
            last = pressure
        add('increment_sequence_valid', '(e)', sequence_valid)
        add('increments_reached_proposed_maop', '(e)', last == proposed)
    add('leak_survey_after_each_increment', '(e)', False if False in step_surveys else None if not step_surveys or None in step_surveys else True)
    add('hazardous_leaks_resolved_before_further_increase', '(e)', False if False in step_repairs else None if not increments or None in step_repairs else True)
    add('final_leak_survey_at_higher_maop', '(e)', final_leak_survey_at_higher_maop)
    ceilings = {'weakest_element_design_pressure': weakest, 'steel_design_formula_pressure': formula}
    route_ceiling = highest_exposure_limit.limit if highest_exposure_limit is not None else class1_limit
    if route_ceiling is not None:
        ceilings[route] = route_ceiling
    known_ceiling = min(ceilings.values())
    return UpratingReview(tuple(findings), highest_exposure_limit, class1_limit, common_pressure_ceiling=min(weakest, formula), route_pressure_ceiling=route_ceiling, known_pressure_ceiling=known_ceiling, known_pressure_margin=known_ceiling - proposed, governing_pressure_bases=tuple((basis for basis, ceiling in ceilings.items() if ceiling == known_ceiling)), prior_test_pressure_margin=prior_test_margin)
