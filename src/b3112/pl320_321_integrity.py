"""Defective weld disposition and hydrogen conversion pressure checks."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from math import ceil
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .pl319_inspection import _check

def review_defective_weld(*, operating_hoop_stress, smys, disposition: str | None=None, repair_per_api1104: bool | None=None, repair_welder_qualified_per_gr324: bool | None=None) -> tuple[Finding, ...]:
    """Review a known defective weld under PL-3.20."""
    hoop = _dimension(operating_hoop_stress, _piping_reference_rc3('rc3:b3112.pl320_321_integrity:21:45'), allow_zero=True)
    strength = _dimension(smys, 'SMYS')
    if disposition is not None and (type(disposition) is not str or disposition not in ('removed', 'repaired', 'left_in_place')):
        raise ValueError('Unknown weld disposition')
    for value in (repair_per_api1104, repair_welder_qualified_per_gr324):
        if value is not None and type(value) is not bool:
            raise ValueError('Weld repair evidence must be bool or None')
    if 5 * hoop < strength:
        return tuple((Finding(field, 'PL-3.20', 'not_applicable', 169) for field in ('defective_weld_disposition', 'defective_weld_repaired_or_removed', 'repair_per_api1104', 'repair_welder_qualified_per_gr324')))
    findings = [_check('defective_weld_repaired_or_removed', 'PL-3.20', None if disposition is None else disposition in ('removed', 'repaired'), _piping_reference_rc3('rc3:b3112.pl320_321_integrity:34:96'))]
    for field, value in (('repair_per_api1104', repair_per_api1104), ('repair_welder_qualified_per_gr324', repair_welder_qualified_per_gr324)):
        finding = _check(field, 'PL-3.20', value if disposition == 'repaired' else None, 169) if disposition in (None, 'repaired') else Finding(field, 'PL-3.20', 'not_applicable', 169)
        findings.append(finding)
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class ConversionPressureReview:
    known_upper_bound_psi: Fraction
    resolved_pressure_limit_psi: Fraction | None
    findings: tuple[Finding, ...]
    pressure_limit_without_option_a_or_b_psi: Fraction | None = None
    known_upper_bound_bases: tuple[str, ...] = ()

def review_conversion_qualification_testing(*, alternating_natural_gas_and_hydrogen: bool | None=None, initial_hydrogen_conversion: bool | None=None, qualification_testing_completed: bool | None=None, natural_gas_service_under_b318: bool | None=True) -> Finding:
    """Review the dual-service exception; legacy alternating-service inputs imply B31.8 service."""
    for value in (alternating_natural_gas_and_hydrogen, initial_hydrogen_conversion, qualification_testing_completed, natural_gas_service_under_b318):
        if value is not None and type(value) is not bool:
            raise ValueError('Conversion qualification evidence must be bool or None')
    field = 'qualification_testing_completed_when_required'
    if alternating_natural_gas_and_hydrogen is True and initial_hydrogen_conversion is False and (natural_gas_service_under_b318 is True):
        return Finding(field, 'PL-3.21', 'not_applicable', 169)
    applies = initial_hydrogen_conversion is True or alternating_natural_gas_and_hydrogen is False or natural_gas_service_under_b318 is False
    return _check(field, 'PL-3.21', qualification_testing_completed if applies else None, 169)

def review_conversion_pressure(*, proposed_maop_psi, steel_formula_pressure_psi, qualified_for_option_a_or_b: bool | None, all_points_pressure_limit_at_40_percent_smys_psi=None) -> ConversionPressureReview:
    """See the public API and extraction documentation."""
    if qualified_for_option_a_or_b is not None and type(qualified_for_option_a_or_b) is not bool:
        raise ValueError('Qualification evidence must be bool or None')
    pressure = _dimension(proposed_maop_psi, _piping_reference_rc3('rc3:b3112.pl320_321_integrity:87:45'))
    formula = _dimension(steel_formula_pressure_psi, 'steel formula pressure')
    bounds = {'steel_formula_pressure_psi': formula, 'code_maximum_psi': Fraction(_piping_reference_rc3('rc3:b3112.pl320_321_integrity:89:82'))}
    upper = min(bounds.values())
    upper_bases = tuple((basis for basis, value in bounds.items() if value == upper))
    stress_limit = None if all_points_pressure_limit_at_40_percent_smys_psi is None else _dimension(all_points_pressure_limit_at_40_percent_smys_psi, '40% SMYS pressure')
    unqualified_limit = None if stress_limit is None else min(upper, stress_limit)
    limit = upper if qualified_for_option_a_or_b is True else None
    findings = [_check('proposed_maop_within_formula_and_2220_psi', 'PL-3.21(i)', pressure <= upper, _piping_reference_rc3('rc3:b3112.pl320_321_integrity:96:101'))]
    if qualified_for_option_a_or_b is True:
        findings.append(_check('fracture_qualified_or_hoop_stress_within_40_percent_smys', 'PL-3.21(l)', True, 170))
    else:
        stress_check = None
        if stress_limit is not None:
            if pressure <= stress_limit:
                stress_check = True
            elif qualified_for_option_a_or_b is False:
                stress_check = False
        if qualified_for_option_a_or_b is False and stress_limit is not None:
            limit = unqualified_limit
        elif unqualified_limit == upper:
            limit = upper
        findings.append(_check('fracture_qualified_or_hoop_stress_within_40_percent_smys', 'PL-3.21(l)', stress_check, 170))
    return ConversionPressureReview(upper, limit, tuple(findings), unqualified_limit, upper_bases)

@owned_record
@dataclass(frozen=True)
class ConversionEvidence:
    risk_assessment_required: bool | None = None
    risk_assessment_completed: bool | None = None
    written_procedure_and_unusual_conditions_documented: bool | None = None
    conversion_records_retained_for_pipeline_life: bool | None = None
    original_design_inspection_and_testing_reviewed: bool | None = None
    operation_and_maintenance_data_reviewed: bool | None = None
    age_and_out_of_service_time_considered: bool | None = None
    aboveground_segments_examined_and_material_compared_where_possible: bool | None = None
    buildings_counted_and_segment_factors_determined: bool | None = None
    mill_certificates_available: bool | None = None
    hf_basis_per_gr2_and_hydrostatic_data: bool | None = None
    wall_loss_factors_evaluated: bool | None = None
    weld_and_base_metal_coupon_analyses_complete: bool | None = None
    wall_reduction_suspected: bool | None = None
    internal_inspection_performed: bool | None = None
    suitable_internal_inspection_along_pipeline: bool | None = None
    b31g_suitability_demonstrated: bool | None = None
    hydrostatic_test_performed: bool | None = None
    pressure_taken_at_required_high_elevation_point: bool | None = None
    hydrostatic_test_confirms_calculated_maop: bool | None = None
    component_pressure_ratings_adequate: bool | None = None
    cover_meets_pl373: bool | None = None

@owned_record
@dataclass(frozen=True)
class ConversionEvidenceReview:
    samples_at_one_per_mile: int
    lowest_sample_hf: Fraction | None
    findings: tuple[Finding, ...]
    hydrostatic_yield_pressure_margin: Fraction | None = None

def review_conversion_evidence(evidence: ConversionEvidence, *, pipeline_length_miles, material_sample_factors: tuple | None=None, coupon_count: int | None=None, sample_distribution_meets_one_per_mile: bool | None=None, selected_hf=None, minimum_measured_wall=None, formula_wall=None, hydrostatic_pressure=None, pressure_at_test_determined_yield=None, pressure_measurement_elevation=None, minimum_strength_section_high_elevation=None) -> ConversionEvidenceReview:
    """See the public API and extraction documentation."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    minimum = ceil(_dimension(pipeline_length_miles, 'pipeline length'))
    if coupon_count is not None and (type(coupon_count) is not int or coupon_count < 0):
        raise ValueError('coupon_count must be a nonnegative integer')
    if sample_distribution_meets_one_per_mile is not None and type(sample_distribution_meets_one_per_mile) is not bool:
        raise ValueError('Sample distribution evidence must be bool or None')
    if material_sample_factors is not None and type(material_sample_factors) not in (tuple, list):
        raise ValueError('Material sample factors must be a tuple or list')
    provided_samples = None if material_sample_factors is None else tuple((_dimension(value, 'sample Hf') for value in material_sample_factors))
    if provided_samples and max(provided_samples) > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl320_321_integrity:180:25'))
    if selected_hf is not None:
        selected_hf = _dimension(selected_hf, 'selected Hf')
        if selected_hf > 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl320_321_integrity:184:29'))
    minimum_measured_wall = None if minimum_measured_wall is None else _dimension(minimum_measured_wall, 'minimum measured wall')
    formula_wall = None if formula_wall is None else _dimension(formula_wall, 'formula wall')
    hydrostatic_pressure = None if hydrostatic_pressure is None else _dimension(hydrostatic_pressure, _piping_reference_rc3('rc3:b3112.pl320_321_integrity:187:102'))
    pressure_at_test_determined_yield = None if pressure_at_test_determined_yield is None else _dimension(pressure_at_test_determined_yield, 'pressure at test-determined yield')
    pressure_measurement_elevation = None if pressure_measurement_elevation is None else _exact(pressure_measurement_elevation)
    minimum_strength_section_high_elevation = None if minimum_strength_section_high_elevation is None else _exact(minimum_strength_section_high_elevation)
    findings = []

    def add(field, paragraph, value, *, applies=True):
        clause = f'PL-3.21({paragraph})'
        page = 169 if paragraph <= 'k' else 170
        findings.append(Finding(field, clause, 'not_applicable', page) if applies is False else _check(field, clause, value if applies else None, page))
    add('risk_assessment_completed', 'a', evidence.risk_assessment_completed, applies=evidence.risk_assessment_required)
    for field, paragraph in _piping_reference('b3112.pl320_321_integrity:199:28'):
        add(field, paragraph, getattr(evidence, field))
    if evidence.mill_certificates_available is None:
        add('mill_certificate_availability_established', 'k', None)
    lowest = None
    needs_sampling = None if evidence.mill_certificates_available is None else not evidence.mill_certificates_available
    samples = None
    if needs_sampling:
        samples = provided_samples
        lowest = min(samples, default=None) if samples is not None else None
    add('material_sample_count_at_least_one_per_mile', 'k', None if samples is None else len(samples) >= minimum, applies=needs_sampling)
    add('sample_distribution_meets_one_per_mile', 'k', sample_distribution_meets_one_per_mile, applies=needs_sampling)
    add('selected_hf_equals_lowest_sample', 'k', None if selected_hf is None or lowest is None else _dimension(selected_hf, 'selected Hf') == lowest, applies=needs_sampling)
    coupon_status = 'needs_evidence' if coupon_count is None else 'met' if coupon_count >= minimum else 'recommendation_not_met'
    findings.append(Finding('recommended_coupon_count', 'PL-3.21(n)', coupon_status, 170))
    route_ok = None
    inspection_ok = None
    if evidence.wall_reduction_suspected:
        wall_ok = None if minimum_measured_wall is None or formula_wall is None else _dimension(minimum_measured_wall, 'minimum measured wall') == _dimension(formula_wall, 'formula wall')
        inspection_route = (evidence.internal_inspection_performed, evidence.suitable_internal_inspection_along_pipeline, wall_ok)
        inspection_ok = False if False in inspection_route else None if None in inspection_route else True
        alternatives = (inspection_ok, evidence.b31g_suitability_demonstrated)
        route_ok = True if True in alternatives else None if None in alternatives else False
    add('wall_loss_evaluated_by_internal_inspection_or_b31g', 'o', route_ok, applies=evidence.wall_reduction_suspected)
    add('wall_loss_internal_inspection_and_minimum_wall_used', 'o', inspection_ok, applies=evidence.wall_reduction_suspected)
    add('wall_loss_b31g_suitability_demonstrated', 'o', evidence.b31g_suitability_demonstrated, applies=evidence.wall_reduction_suspected)
    if evidence.internal_inspection_performed is None:
        add('internal_inspection_status_established', 'p', None)
    internal = evidence.internal_inspection_performed
    needs_hydro = None if internal is None else not internal
    location_ok = evidence.pressure_taken_at_required_high_elevation_point
    if needs_hydro and pressure_measurement_elevation is not None and (minimum_strength_section_high_elevation is not None):
        matches = _exact(pressure_measurement_elevation) == _exact(minimum_strength_section_high_elevation)
        if location_ok is not None and location_ok != matches:
            raise ValueError('Hydrostatic pressure location evidence conflicts with the elevations')
        location_ok = matches
    add('hydrostatic_test_performed', 'p', evidence.hydrostatic_test_performed, applies=needs_hydro)
    add('pressure_taken_at_required_high_elevation_point', 'p', location_ok, applies=needs_hydro)
    add('hydrostatic_test_confirms_calculated_maop', 'p', evidence.hydrostatic_test_confirms_calculated_maop, applies=needs_hydro)
    margin = None
    if needs_hydro and hydrostatic_pressure is not None and (pressure_at_test_determined_yield is not None):
        test_pressure = _dimension(hydrostatic_pressure, _piping_reference_rc3('rc3:b3112.pl320_321_integrity:254:57'))
        yield_pressure = _dimension(pressure_at_test_determined_yield, 'pressure at test-determined yield')
        margin = yield_pressure - test_pressure
    add('hydrostatic_pressure_does_not_exceed_yield_pressure', 'p', None if margin is None else margin >= 0, applies=needs_hydro)
    return ConversionEvidenceReview(minimum, lowest, tuple(findings), margin)
