"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal
from .material_schema import require_dto

@owned_record
@dataclass(frozen=True)
class ServiceabilityEvidence:
    unlisted_material_acceptable: bool | None = None
    qualified_temperature_range: tuple[Decimal, Decimal] | None = None
    design_limits_demonstrated: bool | None = None
    recognized_test_program: bool | None = None
    data_applicable_and_reliable: bool | None = None
    service_and_environment_resistance: bool | None = None
    allowable_stress_per_ip226: bool | None = None
    above_tabulated_use_not_prohibited: bool | None = None

@owned_record
@dataclass(frozen=True)
class ServiceabilityCheck:
    requirement: str
    clause_id: str
    met: bool | None
    pdf_page: int = _piping_reference_rc3('rc3:b3112.gr21_serviceability:30:20')

def review_operating_temperature_suitability(*, verified=None):
    """See the public API and extraction documentation."""
    if verified is not None and type(verified) is not bool:
        raise ValueError('verified must be bool or None')
    return ServiceabilityCheck('full_operating_temperature_range_suitable', 'GR-2.1.2', verified, pdf_page=29)

def review_column_a_weld_qualification(*, column_a_applies=None, design_minimum_temperature=None, unit='F', notes_2_or_3_exception=None, assigned_curve=None, aws_consumable_qualification_met=None, consumable_test_temperature=None, weld_impact_test_met=None, limits=None):
    """Review Column A weld-deposit impact testing and the AWS consumable exception."""
    from .gr52_operations import _both_conditions, _work_control_finding
    from .pl1_scope import _measurement
    limits = _piping_reference('b3112.gr21_serviceability:46:13') if limits is None else limits
    if unit not in limits or assigned_curve not in (None, 'A', 'B', 'C', 'D'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_serviceability:50:25'))
    if notes_2_or_3_exception is not None and type(notes_2_or_3_exception) is not bool:
        raise ValueError('notes_2_or_3_exception must be bool or None')
    design = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr21_serviceability:53:54'))
    test = _measurement(consumable_test_temperature, 'consumable test temperature')
    below = None if design is None else design < limits[unit]
    curve_eligible = None if assigned_curve is None else assigned_curve in ('C', 'D')
    sufficiently_cold = None if design is None or test is None else test <= design
    aws_exception = _both_conditions(curve_eligible, _both_conditions(aws_consumable_qualification_met, sufficiently_cold))
    exceptions = (notes_2_or_3_exception, aws_exception)
    non_exempt = False if True in exceptions else None if None in exceptions else True
    applies = _both_conditions(column_a_applies, _both_conditions(below, non_exempt))
    finding = _work_control_finding('column_a_weld_impact_test_met', _piping_reference_rc3('rc3:b3112.gr21_serviceability:62:69'), applies, weld_impact_test_met, page=35)
    return {'findings': (finding,), 'aws_consumable_exception_applies': aws_exception, 'temperature_threshold': limits[unit], 'unit': unit}

def review_column_b1_weld_qualification(*, column_b1_applies=None, notes_2_or_3_exception=None, base_heat_treatment_met=None, base_impact_test_met=None, weld_impact_test_met=None, haz_impact_test_met=None, below_curve_use_permitted_by_figure_notes=None, design_minimum_temperature=None, assigned_curve_minimum_temperature=None):
    """Review Column B-1, including weld and HAZ testing for permitted below-curve use."""
    from .gr52_operations import _both_conditions, _work_control_finding
    from .pl1_scope import _measurement
    if notes_2_or_3_exception is not None and type(notes_2_or_3_exception) is not bool:
        raise ValueError('notes_2_or_3_exception must be bool or None')
    non_exempt = None if notes_2_or_3_exception is None else not notes_2_or_3_exception
    applies = _both_conditions(column_b1_applies, non_exempt)
    evidence = {'b1_base_heat_treatment_met': base_heat_treatment_met, 'b1_base_impact_test_met': base_impact_test_met, 'b1_weld_impact_test_met': weld_impact_test_met, 'b1_haz_impact_test_met': haz_impact_test_met}
    curve_route = _both_conditions(column_b1_applies, below_curve_use_permitted_by_figure_notes)
    design = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.gr21_serviceability:85:54'))
    curve = _measurement(assigned_curve_minimum_temperature, 'assigned curve minimum temperature')
    with_temperatures = design is not None or curve is not None
    if with_temperatures:
        below_curve = None if design is None or curve is None else design < curve
        curve_route = _both_conditions(curve_route, below_curve)
    if with_temperatures or below_curve_use_permitted_by_figure_notes is not None:
        evidence.update(b1_below_curve_weld_impact_test_met=weld_impact_test_met, b1_below_curve_haz_impact_test_met=haz_impact_test_met)
    return tuple((_work_control_finding(field, _piping_reference_rc3('rc3:b3112.gr21_serviceability:94:46'), curve_route if field.startswith('b1_below_curve_') else applies, value, page=35) for field, value in evidence.items()))

def review_manufacturing_weld_impact(*, design_minimum=None, unit='F', manufacturing_weld=None, a3b_exception_applies=None, weld_and_haz_impact_qualified=None, limits=None, a3b_material_applies=None, filler_within_base_composition_range=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions, _work_control_finding
    limits = _piping_reference('b3112.gr21_serviceability:103:13') if limits is None else limits
    if unit not in limits:
        raise ValueError('Select unit C or F')
    if design_minimum is not None and (not isinstance(design_minimum, Decimal) or not design_minimum.is_finite()):
        raise ValueError('design_minimum must be a finite Decimal or None')
    if a3b_exception_applies is not None and type(a3b_exception_applies) is not bool:
        raise ValueError('a3b_exception_applies must be bool or None')
    if a3b_material_applies is not None or filler_within_base_composition_range is not None:
        if a3b_exception_applies is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_serviceability:114:29'))
        a3b_exception_applies = _both_conditions(a3b_material_applies, filler_within_base_composition_range)
    below = None if design_minimum is None else design_minimum < limits[unit]
    no_exception = None if a3b_exception_applies is None else not a3b_exception_applies
    applies = _both_conditions(manufacturing_weld, _both_conditions(below, no_exception))
    return (_work_control_finding('manufacturing_weld_and_haz_impact_qualified', 'Fig. GR-2.1.2-1 Note (3)', applies, weld_and_haz_impact_qualified, page=_piping_reference_rc3('rc3:b3112.gr21_serviceability:120:79')),)

def review_carbon_steel_general_minimum(*, carbon_steel=None, design_minimum=None, unit='F', limits=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions
    limits = _piping_reference('b3112.gr21_serviceability:125:13') if limits is None else limits
    if unit not in limits:
        raise ValueError('Select unit C or F')
    if design_minimum is not None and (not isinstance(design_minimum, Decimal) or not design_minimum.is_finite()):
        raise ValueError('design_minimum must be a finite Decimal or None')
    threshold = limits[unit]
    within = None if design_minimum is None else design_minimum >= threshold
    return ServiceabilityCheck('carbon_steel_general_minimum_eligible', 'Fig. GR-2.1.2-1 General Note (c)', _both_conditions(carbon_steel, within), 36)

def review_carbon_steel_curve_options(*, specification, grade=None, normalized=None, quenched_and_tempered=None, made_with_a516_plate=None):
    """See the public API and extraction documentation."""
    import re
    from .gr52_operations import _both_conditions
    if not isinstance(specification, str) or not specification.strip():
        raise ValueError('specification must be nonempty text')
    if grade is not None and (not isinstance(grade, str) or not grade.strip()):
        raise ValueError('grade must be nonempty text or None')
    for value in (normalized, quenched_and_tempered, made_with_a516_plate):
        if value is not None and type(value) is not bool:
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_serviceability:148:29'))
    spec = ''.join(specification.upper().split()).removeprefix('ASTM').removeprefix('API')
    grade = None if grade is None else grade.strip().upper()
    b_material = spec == 'A381'
    if spec == '5L':
        b_material = None if grade is None else bool(re.fullmatch('X\\d+[A-Z]*', grade))
    treatments = (normalized, quenched_and_tempered)
    b_treatment = True if True in treatments else None if None in treatments else False
    d_material = spec == 'A516'
    listed_pipe_grades = {'A671': {'CE55', 'CE60'}, 'A672': {'E55', 'E60'}}
    if spec in listed_pipe_grades:
        listed_grade = None if grade is None else grade in listed_pipe_grades[spec]
        options = (listed_grade, made_with_a516_plate)
        d_material = True if True in options else None if None in options else False
    return (ServiceabilityCheck('alternate_curve_b_eligible', 'Fig. GR-2.1.2-1 Note (1)', _both_conditions(b_material, b_treatment), _piping_reference_rc3('rc3:b3112.gr21_serviceability:164:71')), ServiceabilityCheck('alternate_curve_d_eligible', 'Fig. GR-2.1.2-1 Note (2)', _both_conditions(d_material, normalized), _piping_reference_rc3('rc3:b3112.gr21_serviceability:166:70')))

def review_listed_low_temperature_use(*, design_minimum, reference_minimum, column_a_qualified=None, column_b_qualified=None, below_minimum_use_prohibited=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions
    for value in (design_minimum, reference_minimum):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_serviceability:177:29'))
    for value in (column_a_qualified, column_b_qualified, below_minimum_use_prohibited):
        if value is not None and type(value) is not bool:
            raise ValueError('Qualification and prohibition evidence must be bool or None')
    if design_minimum >= reference_minimum:
        return (ServiceabilityCheck('column_a_qualification', 'GR-2.1.2(b)(1)', column_a_qualified),)
    allowed = None if below_minimum_use_prohibited is None else not below_minimum_use_prohibited
    return (ServiceabilityCheck('column_b_qualification_and_no_prohibition', 'GR-2.1.2(b)(3)', _both_conditions(allowed, column_b_qualified)),)

def review_below_minimum_rating(*, design_temperature, minimum_reference_temperature, proposed_value=None, value_at_reference_minimum=None):
    """See the public API and extraction documentation."""
    for name, value in (('design_temperature', design_temperature), ('minimum_reference_temperature', minimum_reference_temperature), ('proposed_value', proposed_value), ('value_at_reference_minimum', value_at_reference_minimum)):
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
            raise ValueError(f'{name} must be a finite Decimal or None')
    if any((value is not None and value <= 0 for value in (proposed_value, value_at_reference_minimum))):
        raise ValueError('Stress or rating values must be positive')
    applies = None if None in (design_temperature, minimum_reference_temperature) else design_temperature < minimum_reference_temperature
    met = None if applies is not True or None in (proposed_value, value_at_reference_minimum) else proposed_value <= value_at_reference_minimum
    status = 'not_applicable' if applies is False else {None: 'needs_evidence', True: 'met', False: 'not_met'}[met]
    return {'status': status, 'applies': applies, 'met': met, 'proposed_value': proposed_value, 'value_at_reference_minimum': value_at_reference_minimum}

@owned_record
@dataclass(frozen=True)
class UnlistedMaterialEvidence:
    published_specification_conformance: bool | None = None
    chemistry_covered: bool | None = None
    physical_and_mechanical_properties_covered: bool | None = None
    manufacturing_method_and_process_covered: bool | None = None
    heat_treatment_covered: bool | None = None
    quality_control_covered: bool | None = None
    other_code_requirements_met: bool | None = None
    allowable_stress_basis_at_least_as_conservative: bool | None = None

@owned_record
@dataclass(frozen=True)
class ReclaimedMaterialEvidence:
    listed_or_unlisted_requirements_met: bool | None = None
    other_code_requirements_met: bool | None = None
    cleaning_and_inspection_sufficient: bool | None = None
    minimum_wall_thickness_determined: bool | None = None
    freedom_from_defects_verified: bool | None = None

def review_material_specification(*, pressure_containing: bool, specification_known: bool | None, reclaimed: ReclaimedMaterialEvidence | None=None) -> tuple[ServiceabilityCheck, ...]:
    """Review specification identity and, when supplied, reclaimed-material evidence."""
    require_dto(reclaimed, ReclaimedMaterialEvidence, 'reclaimed', optional=True)
    if type(pressure_containing) is not bool:
        raise ValueError('pressure_containing must be bool')
    if specification_known is not None and type(specification_known) is not bool:
        raise ValueError('specification_known must be bool or None')
    checks = []
    if pressure_containing:
        checks.append(ServiceabilityCheck('specification_known', 'GR-2.1.1(c)', specification_known, 29))
    if reclaimed is not None:
        for field in fields(ReclaimedMaterialEvidence):
            value = getattr(reclaimed, field.name)
            if value is not None and type(value) is not bool:
                raise ValueError(f'{field.name} must be bool or None')
            checks.append(ServiceabilityCheck(field.name, 'GR-2.1.1(d)', value, 29))
    return tuple(checks)

def validate_serviceability_stored_result(case):
    """Recompute all shared check producers and bind service/operating-range inputs."""
    from collections.abc import Mapping
    from inspect import signature
    from .material_runtime import MaterialAssessment, MaterialNativeCall, call_frame
    from .provenance import provenance_sha256
    producers = {function.__name__: function for function in (review_serviceability, review_operating_temperature_suitability, review_material_specification, review_unlisted_material, review_carbon_steel_general_minimum, review_carbon_steel_curve_options, review_listed_low_temperature_use)}
    operation = case.get('wrapper')
    if operation not in set(producers) - {'review_operating_temperature_suitability'} | {'calculate_stress_ratio'}:
        return
    result = case.get('result')
    if not isinstance(result, Mapping) or not isinstance(result.get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored shared serviceability checks require their native material assessment')
    calls = result.get('native_calls')
    if not isinstance(calls, tuple) or any((type(call) is not MaterialNativeCall for call in calls)):
        raise ValueError('Stored serviceability checks require native material calls')
    expected_names = {operation, 'review_operating_temperature_suitability'} if operation == 'review_serviceability' else {operation}
    if len(calls) != len(expected_names) or {call.name for call in calls} != expected_names:
        raise ValueError('Stored shared serviceability call inventory differs')
    arguments = call_frame(operation, case['args'], case['inputs'])[0]
    if operation == 'review_serviceability':
        native_inputs = dict(arguments['inputs'])
        native_inputs.pop('temperature_basis', None)
        bound = signature(review_serviceability).bind(**native_inputs)
        bound.apply_defaults()
        operating = signature(review_operating_temperature_suitability).bind(verified=arguments['full_operating_range_verified'])
        operating.apply_defaults()
        expected_arguments = {operation: bound.arguments, 'review_operating_temperature_suitability': operating.arguments}
        if any((provenance_sha256(call.arguments) != provenance_sha256(expected_arguments[call.name]) for call in calls)):
            raise ValueError('Stored serviceability or operating-range inputs differ from original invocation')
    for call in calls:
        if call.name not in producers:
            continue
        function = producers[call.name]
        bound = signature(function).bind(**dict(call.arguments))
        bound.apply_defaults()
        if provenance_sha256(bound.arguments) != provenance_sha256(call.arguments):
            raise ValueError('Stored shared serviceability argument schema differs')
        expected = function(**bound.arguments)
        if provenance_sha256(call.result) != provenance_sha256(expected):
            raise ValueError('Stored shared serviceability checks contradict their native inputs')
    if operation == 'calculate_stress_ratio':
        names = ('longitudinal_stress_basis_verified', 'coincident_loads_verified')
        values = tuple((arguments[name] for name in names))
        if any((value is not None and type(value) is not bool for value in values)):
            raise ValueError('Stored stress-ratio check basis requires native bool or None')
        checks = result.get('checks')
        if not isinstance(checks, tuple) or len(checks) != 2 or any((type(check) is not ServiceabilityCheck for check in checks)) or (tuple(((check.requirement, check.clause_id, check.met, check.pdf_page) for check in checks)) != tuple(((name, 'Fig. GR-2.1.2-2', value, _piping_reference_rc3('rc3:b3112.gr21_serviceability:301:58')) for name, value in zip(names, values)))) or any((type(check.requirement) is not str or type(check.clause_id) is not str or type(check.pdf_page) is not int or (check.met is not None and type(check.met) is not bool) for check in checks)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.gr21_serviceability:304:29'))

def review_unlisted_material(evidence: UnlistedMaterialEvidence) -> tuple[ServiceabilityCheck, ...]:
    """Review GR-2.1.1(b) using documented evidence for each requirement."""
    require_dto(evidence, UnlistedMaterialEvidence, 'unlisted evidence')
    checks = []
    for field in fields(UnlistedMaterialEvidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
        checks.append(ServiceabilityCheck(field.name, 'GR-2.1.1(b)', value, 29))
    return tuple(checks)

def review_unlisted_impact_basis(*, published_specification_met=None, comparable_listed_material=None, listed_material_requirements_met=None, column_b_qualified=None, composition_comparable=None, heat_treatment_comparable=None, product_form_comparable=None):
    """See the public API and extraction documentation."""
    from .gr52_operations import _both_conditions, _work_control_finding
    if comparable_listed_material is not None and type(comparable_listed_material) is not bool:
        raise ValueError('comparable_listed_material must be bool or None')
    if any((value is not None for value in (composition_comparable, heat_treatment_comparable, product_form_comparable))):
        if comparable_listed_material is not None:
            raise ValueError('Provide either a comparability summary or individual comparison evidence')
        comparable_listed_material = _both_conditions(composition_comparable, _both_conditions(heat_treatment_comparable, product_form_comparable))
    checks = (('unlisted_published_specification_met', True, published_specification_met), ('comparable_listed_material_requirements_met', comparable_listed_material, listed_material_requirements_met), ('unlisted_column_b_qualified', None if comparable_listed_material is None else not comparable_listed_material, column_b_qualified))
    return tuple((_work_control_finding(field, _piping_reference_rc3('rc3:b3112.gr21_serviceability:340:46'), applies, value, page=35) for field, applies, value in checks))

def review_serviceability(*, listed: bool, design_minimum: Decimal, design_maximum: Decimal, highest_tabulated_temperature: Decimal | None=None, evidence: ServiceabilityEvidence=ServiceabilityEvidence(), unlisted_evidence: UnlistedMaterialEvidence | None=None) -> tuple[ServiceabilityCheck, ...]:
    """See the public API and extraction documentation."""
    require_dto(evidence, ServiceabilityEvidence, 'serviceability evidence', skip=('qualified_temperature_range',))
    require_dto(unlisted_evidence, UnlistedMaterialEvidence, 'unlisted_evidence', optional=True)
    if type(listed) is not bool:
        raise ValueError('listed must be bool')
    temperatures = [design_minimum, design_maximum]
    if highest_tabulated_temperature is not None:
        temperatures.append(highest_tabulated_temperature)
    qualified = evidence.qualified_temperature_range
    if qualified is not None:
        if not isinstance(qualified, tuple) or len(qualified) != 2:
            raise ValueError('qualified_temperature_range must contain two temperatures')
        temperatures.extend(qualified)
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if field.name != 'qualified_temperature_range' and value is not None and (type(value) is not bool):
            raise ValueError(f'{field.name} must be bool or None')
    if any((not isinstance(t, Decimal) or not t.is_finite() for t in temperatures)):
        raise ValueError('temperatures must be finite Decimals')
    if design_minimum > design_maximum or (qualified is not None and qualified[0] > qualified[1]):
        raise ValueError('temperature ranges must be ordered')
    if listed and highest_tabulated_temperature is None:
        return (ServiceabilityCheck('highest_tabulated_temperature', 'GR-2.1.2(a)', None),)
    if listed and design_maximum <= highest_tabulated_temperature:
        return ()
    prefix = 'GR-2.1.2'
    checks = []
    if listed:
        checks.append(ServiceabilityCheck('above_tabulated_use_not_prohibited', prefix + '(a)(1)', evidence.above_tabulated_use_not_prohibited))
    if not listed:
        covered = None if qualified is None else qualified[0] <= design_minimum <= design_maximum <= qualified[1]
        if unlisted_evidence is None:
            checks.append(ServiceabilityCheck('unlisted_material_acceptable', 'GR-2.1.1(b)', evidence.unlisted_material_acceptable, 29))
        else:
            if evidence.unlisted_material_acceptable is not None:
                raise ValueError('Supply either summary or detailed unlisted material evidence')
            checks.extend(review_unlisted_material(unlisted_evidence))
        checks.append(ServiceabilityCheck('qualified_temperature_range', prefix + '(c)', covered))
    for field, clause in _piping_reference('b3112.gr21_serviceability:394:25'):
        checks.append(ServiceabilityCheck(field, prefix + clause, getattr(evidence, field)))
    return tuple(checks)
