"""Pressure design substantiation and closure review under PL-2.2.5–6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl25_thermal import _exact

def _finding(field, clause, value, *, applies=True):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    status = 'not_applicable' if applies is False else {True: 'met', False: 'not_met', None: 'needs_evidence'}[value if applies else None]
    return Finding(field, clause, status, 140)

@owned_record
@dataclass(frozen=True)
class PressureDesignEvidence:
    comparable_successful_service: bool | None = None
    code_consistent_analysis: bool | None = None
    proof_test_per_ug101: bool | None = None
    experimental_stress_analysis_per_viii_2: bool | None = None
    finite_element_analysis: bool | None = None

def review_other_pressure_design(evidence: PressureDesignEvidence) -> tuple[Finding, ...]:
    """Review components without an applicable Appendix II standard or Code design procedure."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    method_findings = tuple((Finding(field, f'PL-2.2.5({paragraph})', 'not_applicable', 140) if evidence.comparable_successful_service is True else _finding(field, f'PL-2.2.5({paragraph})', getattr(evidence, field)) for paragraph, field in _piping_reference('b3112.pl225_226_components:40:32')))
    if evidence.comparable_successful_service is True:
        return (_finding('comparable_successful_service', 'PL-2.2.5', True), _finding('pressure_design_substantiation', 'PL-2.2.5', True), *method_findings)
    methods = (evidence.proof_test_per_ug101, evidence.experimental_stress_analysis_per_viii_2, evidence.finite_element_analysis)
    substantiated = True if True in methods else None if None in methods else False
    analysis = evidence.code_consistent_analysis
    analysis_route = False if False in (analysis, substantiated) else True if analysis is True and substantiated is True else None
    if evidence.comparable_successful_service is None:
        resolved = True if analysis_route is True else None
        return (_finding('pressure_design_substantiation', 'PL-2.2.5', resolved), *method_findings)
    return (_finding('code_consistent_analysis', 'PL-2.2.5', analysis), _finding('proof_test_experimental_analysis_or_fea', _piping_reference_rc3('rc3:b3112.pl225_226_components:62:60'), substantiated), _finding('pressure_design_substantiation', 'PL-2.2.5', analysis_route), *method_findings)

def _closure_ratings_met(ratings_met, rated_pressure_at_design_temperature, design_pressure, maximum_rated_temperature, design_temperature):
    if ratings_met is not None and type(ratings_met) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl225_226_components:71:25'))
    pressure_ok = None
    if rated_pressure_at_design_temperature is not None and design_pressure is not None:
        pressure_ok = _positive_stress(rated_pressure_at_design_temperature) >= _positive_stress(design_pressure)
    temperature_ok = None
    if maximum_rated_temperature is not None and design_temperature is not None:
        temperature_ok = _exact(maximum_rated_temperature) >= _exact(design_temperature)
    comparisons = (pressure_ok, temperature_ok)
    calculated = False if False in comparisons else True if all(comparisons) else None
    if calculated is not None:
        if ratings_met is not None and ratings_met != calculated:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl225_226_components:82:29'))
        ratings_met = calculated
    return ratings_met

def review_quick_opening_closure(*, pressure_and_temperature_ratings_meet_design: bool | None=None, safety_locking_per_ug35b: bool | None=None, weld_end_preparation_per_gr343: bool | None=None, rated_pressure_at_design_temperature=None, design_pressure=None, maximum_rated_temperature=None, design_temperature=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    ratings_met = _closure_ratings_met(pressure_and_temperature_ratings_meet_design, rated_pressure_at_design_temperature, design_pressure, maximum_rated_temperature, design_temperature)
    return tuple((_finding(field, 'PL-2.2.6(a)', value) for field, value in (('pressure_and_temperature_ratings_meet_design', ratings_met), ('safety_locking_per_ug35b', safety_locking_per_ug35b), ('weld_end_preparation_per_gr343', weld_end_preparation_per_gr343))))

def review_weld_cap(*, standard: str | None=None, design_and_manufacture_conform: bool | None=None) -> tuple[Finding, ...]:
    return (_finding('permitted_weld_cap_standard', 'PL-2.2.6(b)', None if standard is None else standard in ('ASME B16.9', 'MSS SP-75')), _finding('design_and_manufacture_conform', 'PL-2.2.6(b)', design_and_manufacture_conform))

def _positive_stress(value):
    if isinstance(value, (bool, str, float)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl225_226_components:116:25'))
    try:
        result = Fraction(value)
    except (ValueError, TypeError, OverflowError) as error:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl225_226_components:120:25')) from error
    if result <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl225_226_components:122:25'))
    return result

def review_closure_head(*, designed_per_bpvc_viii_1: bool | None=None, pressure_and_temperature_ratings_meet_design: bool | None=None, allowable_stress_established_per_pl37: bool | None=None, allowable_stress=None, specified_minimum_yield_strength=None, fabrication_welds_present: bool | None=None, fabrication_welds_examined_per_part_pl: bool | None=None, rated_pressure_at_design_temperature=None, design_pressure=None, maximum_rated_temperature=None, design_temperature=None) -> tuple[Finding, ...]:
    """Use common units for rating comparisons and for stress and SMYS."""
    for value in (designed_per_bpvc_viii_1, fabrication_welds_present):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    clause = 'PL-2.2.6(c)'
    ratings_met = _closure_ratings_met(pressure_and_temperature_ratings_meet_design, rated_pressure_at_design_temperature, design_pressure, maximum_rated_temperature, design_temperature)
    findings = [_finding('pressure_and_temperature_ratings_meet_design', clause, ratings_met)]
    if designed_per_bpvc_viii_1 is None:
        findings.append(_finding('closure_head_design_basis_established', clause, None))
    stress_ok = None
    if designed_per_bpvc_viii_1 is False:
        allowable = None if allowable_stress is None else _positive_stress(allowable_stress)
        smys = None if specified_minimum_yield_strength is None else _positive_stress(specified_minimum_yield_strength)
        if allowable is not None and smys is not None:
            stress_ok = 2 * allowable <= smys
    uses_pl_stress = None if designed_per_bpvc_viii_1 is None else not designed_per_bpvc_viii_1
    findings.extend((_finding('allowable_stress_established_per_pl37', clause, allowable_stress_established_per_pl37 if uses_pl_stress else None, applies=uses_pl_stress), _finding('allowable_stress_at_most_half_smys', clause, stress_ok, applies=uses_pl_stress), _finding('fabrication_welds_examined_per_part_pl', clause, fabrication_welds_examined_per_part_pl if fabrication_welds_present else None, applies=fabrication_welds_present)))
    return tuple(findings)
