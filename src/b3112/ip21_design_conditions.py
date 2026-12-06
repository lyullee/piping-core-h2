"""Designer qualifications and component design conditions under IP-2.1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip34_design_evidence import Finding
from .pl1_scope import _measurement
from .gr52_operations import _work_control_finding

def review_design_condition_basis(*, unusual_conditions_apply=None, effects_on_pressures_considered=None, effects_on_temperatures_considered=None, effects_on_forces_considered=None, effects_on_other_design_conditions_considered=None) -> tuple[Finding, ...]:
    """Review the design basis for unusual conditions identified under IP-2.1."""
    checks = (('effects_on_pressures_considered', effects_on_pressures_considered), ('effects_on_temperatures_considered', effects_on_temperatures_considered), ('effects_on_forces_considered', effects_on_forces_considered), ('effects_on_other_design_conditions_considered', effects_on_other_design_conditions_considered))
    return tuple((_work_control_finding(field, 'IP-2.1', unusual_conditions_apply, value, advisory=True, page=89) for field, value in checks))

def _finding(field, clause, value, *, page=89):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def _all_evidence(*values):
    return False if False in values else None if None in values else True

def review_design_effects(*, temperature_unit, design_minimum_temperature=None, minimum_operating_temperature=None, exposed_to_ambient_air=None, static_fluid_can_be_heated=None, fluid_expansion_contained_or_relieved=None, atmospheric_icing_considered=None, icing_malfunctions_prevented=None, low_ambient_displacement_stress_considered=None, impact_forces_considered=None, piping_exposed_to_wind=None, wind_loading_considered=None, earthquake_loading_considered=None, harmful_vibration_effects_eliminated=None, letdown_or_discharge_present=None, discharge_reaction_forces_withstood=None, live_loads_combined=None, snow_and_ice_loads_considered=None, dead_loads_combined=None, restraint_thermal_loads_combined=None, temperature_gradient_loads_combined=None, differential_expansion_loads_combined=None, support_anchor_and_terminal_movements_considered=None, thin_wall_vacuum_jacketed_pipe=None, supports_at_reinforced_jacket_locations=None, reduced_ductility_effects_considered=None, fatigue_and_local_stress_considered=None, dry_hydrogen_service=None, dry_hydrogen_cyclic_effects_addressed=None, air_condensation_and_oxygen_enrichment_considered_in_material_selection=None, adequate_shielding_or_disposal_provided=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    limits = _piping_reference('b3112.ip21_design_conditions:55:13')
    if temperature_unit not in limits:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip21_design_conditions:59:25'))
    if exposed_to_ambient_air is not None and type(exposed_to_ambient_air) is not bool:
        raise ValueError('exposed_to_ambient_air must be bool or None')
    icing_limit, condensation_limit = limits[temperature_unit]
    design = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.ip21_design_conditions:63:54'))
    operating = _measurement(minimum_operating_temperature, 'minimum operating temperature')
    icing = None if design is None else design < icing_limit
    condensation = _all_evidence(exposed_to_ambient_air, None if operating is None else operating < condensation_limit)
    checks = (('fluid_expansion_contained_or_relieved', '7(a)', static_fluid_can_be_heated, fluid_expansion_contained_or_relieved), ('atmospheric_icing_considered', '7(b)', icing, atmospheric_icing_considered), ('icing_malfunctions_prevented', '7(b)', icing, icing_malfunctions_prevented), ('low_ambient_displacement_stress_considered', '7(c)', True, low_ambient_displacement_stress_considered), ('impact_forces_considered', '8(a)', True, impact_forces_considered), ('wind_loading_considered', '8(b)', piping_exposed_to_wind, wind_loading_considered), ('earthquake_loading_considered', '8(c)', True, earthquake_loading_considered), ('harmful_vibration_effects_eliminated', '8(d)', True, harmful_vibration_effects_eliminated), ('discharge_reaction_forces_withstood', '8(e)', letdown_or_discharge_present, discharge_reaction_forces_withstood), ('live_loads_combined', '8(f)(1)', True, live_loads_combined), ('snow_and_ice_loads_considered', '8(f)(1)', True, snow_and_ice_loads_considered), ('dead_loads_combined', '8(f)(2)', True, dead_loads_combined), ('restraint_thermal_loads_combined', '8(g)(1)', True, restraint_thermal_loads_combined), ('temperature_gradient_loads_combined', '8(g)(2)', True, temperature_gradient_loads_combined), ('differential_expansion_loads_combined', '8(g)(3)', True, differential_expansion_loads_combined), ('support_anchor_and_terminal_movements_considered', '8(h)', True, support_anchor_and_terminal_movements_considered), ('supports_at_reinforced_jacket_locations', '8(h)', thin_wall_vacuum_jacketed_pipe, supports_at_reinforced_jacket_locations), ('reduced_ductility_effects_considered', '8(i)', True, reduced_ductility_effects_considered), ('fatigue_and_local_stress_considered', '8(j)', True, fatigue_and_local_stress_considered), ('dry_hydrogen_cyclic_effects_addressed', '8(j)', dry_hydrogen_service, dry_hydrogen_cyclic_effects_addressed), ('air_condensation_and_oxygen_enrichment_considered_in_material_selection', '8(k)', condensation, air_condensation_and_oxygen_enrichment_considered_in_material_selection), ('adequate_shielding_or_disposal_provided', '8(k)', condensation, adequate_shielding_or_disposal_provided))
    findings = []
    for field, suffix, applies, value in checks:
        if applies is not None and type(applies) is not bool:
            raise ValueError(f'{field} applicability must be bool or None')
        finding = _finding(field, 'IP-2.1.' + suffix, value, page=90)
        status = finding.status
        if applies is False:
            status = 'not_applicable'
        elif applies is None:
            status = 'needs_evidence'
        elif field == 'supports_at_reinforced_jacket_locations' and value is False:
            status = 'recommended_action'
        findings.append(Finding(field, finding.clause, status, 90))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class DesignerQualification:
    owner_approval_required: bool | None
    findings: tuple[Finding, ...]

def review_designer_qualification(*, asme_b31_experience=None, accredited_engineering_degree=None, engineering_degree_study_years=None, locally_recognized_engineering_registration=None, accredited_technician_or_associate_degree=None, technician_degree_study_years=None, related_pressure_piping_design_years=None, owner_approval=None) -> DesignerQualification:
    """Review IP-2.1.1. Count only experience meeting the clause's definition."""
    for field, value in (('accredited_engineering_degree', accredited_engineering_degree), ('locally_recognized_engineering_registration', locally_recognized_engineering_registration), ('accredited_technician_or_associate_degree', accredited_technician_or_associate_degree), ('owner_approval', owner_approval)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    experience = _qualification_years(related_pressure_piping_design_years, 'related design experience')
    engineering = _qualification_years(engineering_degree_study_years, 'engineering degree study years')
    technician = _qualification_years(technician_degree_study_years, 'technician degree study years')
    routes = (('engineering_degree_and_experience', _all_evidence(accredited_engineering_degree, None if engineering is None else engineering >= _piping_reference_rc3('rc3:b3112.ip21_design_conditions:132:57'), None if experience is None else experience >= _piping_reference_rc3('rc3:b3112.ip21_design_conditions:132:106'))), ('recognized_registration_and_experience', _all_evidence(locally_recognized_engineering_registration, None if experience is None else experience > _piping_reference_rc3('rc3:b3112.ip21_design_conditions:134:54'))), ('technician_or_associate_degree_and_experience', _all_evidence(accredited_technician_or_associate_degree, None if technician is None else technician >= _piping_reference_rc3('rc3:b3112.ip21_design_conditions:136:55'), None if experience is None else experience >= _piping_reference_rc3('rc3:b3112.ip21_design_conditions:136:104'))), ('fifteen_years_related_design_experience', None if experience is None else experience >= _piping_reference_rc3('rc3:b3112.ip21_design_conditions:137:98')))
    values = tuple((value for _, value in routes))
    required = False if True in values else None if None in values else True
    root = 'IP-2.1.1'
    approval = _finding('owner_approval', root, owner_approval)
    if required is False:
        approval = Finding('owner_approval', root, 'not_applicable', 89)
    elif required is None and owner_approval is not True:
        approval = _finding('owner_approval', root, None)
    findings = (_finding('asme_b31_experience', root, asme_b31_experience), *(_finding(field, f'{root}({letter})', value) for letter, (field, value) in zip('abcd', routes)), approval)
    return DesignerQualification(required, findings)

def _qualification_years(value, field):
    if isinstance(value, Enum):
        raise ValueError(f'{field} requires years outside Enum domains')
    return _measurement(value, field, 0)

def _validate_designer_links(rows, expected, codec):
    from collections.abc import Mapping
    if not isinstance(rows, (tuple, list)) or len(rows) != 1:
        raise ValueError('Stored designer review lacks its linked B31 experience rule')
    row = rows[0]
    requirement = row.get('requirement') if isinstance(row, Mapping) else None
    if not isinstance(requirement, Mapping) or requirement.get('id') != 'bf4f260b85d21163c62bf6c1' or requirement.get('clause_id') != 'IP-2.1.1':
        raise ValueError('Stored designer review has the wrong linked rule identity')
    sources = requirement.get('sources')
    if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip21_design_conditions:173:102') for line in sources)):
        raise ValueError('Stored designer rule lacks its applicable source page')
    linked = row.get('findings')
    if not isinstance(linked, (tuple, list)) or len(linked) != 1 or codec.dumps(linked[0]) != codec.dumps(expected.findings[0]):
        raise ValueError('Stored designer linked finding contradicts the native review')
    if 'calculated_values' in row:
        values = row['calculated_values']
        if not isinstance(values, Mapping) or not values or any((name not in {'review', 'owner_approval_required', 'findings'} or codec.dumps(value) != codec.dumps(expected if name == 'review' else getattr(expected, name)) for name, value in values.items())):
            raise ValueError('Stored designer linked values contradict the native review')

def validate_designer_stored_case(case):
    """Check declared qualification inputs, native result and positioned evidence."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_designer_qualification':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), DesignerQualification):
            raise ValueError('Designer qualification is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-2.1.1' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored designer qualification has the wrong clause/input/result/provider roles')
    try:
        signature(review_designer_qualification).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored designer inputs do not match the callable') from exc
    expected = review_designer_qualification(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored designer qualification contradicts its declared inputs')
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip21_design_conditions:214:102') for line in lines)):
        raise ValueError('Stored designer qualification lacks its applicable source page')
    starts = [i for i, line in enumerate(lines) if isinstance(line.get('search_text'), str) and line['search_text'].startswith(('(a) ', '(b) ', '(c) ', '(d) '))]
    if len(starts) != 4 or any((not lines[start]['search_text'].startswith(f'({letter}) ') for letter, start in zip('abcd', starts))):
        raise ValueError('Stored designer qualification lacks four ordered alternative criteria')
    criteria = {f'IP-2.1.1({letter})': lines[start:end] for letter, start, end in zip('abcd', starts, [*starts[_piping_reference_rc3('rc3:b3112.ip21_design_conditions:222:71'):], len(lines)])}
    if codec.dumps(payload.get('qualification_criteria_source_lines')) != codec.dumps(criteria):
        raise ValueError('Stored designer alternative source slices contradict the declared source')
    _validate_designer_links(payload.get('rule_evidence'), expected, codec)

def select_governing_cases(demands):
    """See the public API and extraction documentation."""
    values = {}
    for case, demand in demands.items():
        if not isinstance(case, str) or not case.strip():
            raise ValueError('Provide nonempty governing case identifiers')
        values[case] = _measurement(demand, 'required thickness or rating', 0)
    if not values or None in values.values():
        return {'status': 'needs_evidence', 'cases': (), 'maximum': None, 'missing_cases': tuple((case for case, value in values.items() if value is None))}
    maximum = max(values.values())
    return {'status': 'resolved', 'cases': tuple((case for case, value in values.items() if value == maximum)), 'maximum': maximum}

def review_component_design_conditions(*, design_pressure=None, governing_coincident_pressure=None, governing_case_requires_highest_thickness_or_rating=None, separate_chambers=None, partition_based_on_governing_differential_and_temperature=None, expected_pressures_contained_or_relieved=None, can_operate_without_relief_protection=None, highest_developable_pressure=None, applicable_pressure_sources_considered=None, design_temperature_matches_governing_case=None, temperature_factors_considered=None, design_minimum_temperature=None, lowest_expected_component_temperature=None, design_temperature_differs_from_fluid=None, alternate_temperature_supported=None) -> tuple[Finding, ...]:
    """Review IP-2.1.2–.6 using a caller-established governing coincident case."""
    design = _measurement(design_pressure, _piping_reference_rc3('rc3:b3112.ip21_design_conditions:253:43'), 0)
    coincident = _measurement(governing_coincident_pressure, 'governing coincident pressure', 0)
    highest = _measurement(highest_developable_pressure, 'highest developable pressure', 0)
    minimum = _measurement(design_minimum_temperature, _piping_reference_rc3('rc3:b3112.ip21_design_conditions:256:55'))
    lowest = _measurement(lowest_expected_component_temperature, 'lowest expected component temperature')
    checks = (('design_pressure_at_least_governing_pressure', 'IP-2.1.2(a)', True, None if None in (design, coincident) else design >= coincident), ('governing_case_requires_highest_thickness_or_rating', 'IP-2.1.2(b)', True, governing_case_requires_highest_thickness_or_rating), ('partition_based_on_governing_differential_and_temperature', 'IP-2.1.2(d)', separate_chambers, partition_based_on_governing_differential_and_temperature), ('expected_pressures_contained_or_relieved', 'IP-2.1.3(a)', True, expected_pressures_contained_or_relieved), ('design_pressure_at_least_highest_unrelieved_pressure', 'IP-2.1.3(a)', can_operate_without_relief_protection, None if None in (design, highest) else design >= highest), ('applicable_pressure_sources_considered', 'IP-2.1.3(b)', True, applicable_pressure_sources_considered), ('design_temperature_matches_governing_case', 'IP-2.1.4', True, design_temperature_matches_governing_case), ('temperature_factors_considered', 'IP-2.1.4', True, temperature_factors_considered), ('design_minimum_temperature_covers_lowest_expected', 'IP-2.1.5', True, None if None in (minimum, lowest) else minimum <= lowest), ('alternate_temperature_supported', 'IP-2.1.6', design_temperature_differs_from_fluid, alternate_temperature_supported))
    findings = []
    for field, clause, applies, value in checks:
        if applies is not None and type(applies) is not bool:
            raise ValueError(f'{field} applicability must be bool or None')
        finding = _finding(field, clause, value)
        if applies is False:
            finding = Finding(field, clause, 'not_applicable', 89)
        elif applies is None:
            finding = _finding(field, clause, None)
        findings.append(finding)
    return tuple(findings)
