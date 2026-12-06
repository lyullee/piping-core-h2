"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl371_pressure import DesignFactorBasis, FacilityFactorSource, facility_design_basis

def _finding(field, clause, value, *, recommendation=False, page=155):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, f'PL-3.7.3{clause}', {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value], page)

def review_cover(*, kind: str, cover_in=None, agricultural: bool=False, rock_excavation: bool=False, converted_to_hydrogen: bool=False, conversion_survey_done: bool | None=None, added_cover_used: bool=False, added_cover_remains_during_operation: bool | None=None, excessive_external_loads_possible: bool | None=None, main_encased_bridged_or_designed_for_loads: bool | None=None, deep_plowing_erosion_or_regrading_possible: bool | None=None, additional_protection_provided: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if type(kind) is not str or kind not in ('main', 'pipeline'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl373_buried_crossing:32:25'))
    for flag in (agricultural, rock_excavation, converted_to_hydrogen, added_cover_used):
        if type(flag) is not bool:
            raise ValueError('Site and conversion flags must be bool')
    for flag in (excessive_external_loads_possible, deep_plowing_erosion_or_regrading_possible, conversion_survey_done, added_cover_remains_during_operation, main_encased_bridged_or_designed_for_loads, additional_protection_provided):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Hazard flags must be bool or None')
    if kind == 'main' and converted_to_hydrogen:
        raise ValueError('The conversion route in (a)(2) applies to pipelines')
    cover = None if cover_in is None else _dimension(cover_in, 'cover', allow_zero=True)
    if kind == 'main':
        short = None if cover is None else cover < 36
        protection_needed = short is True or excessive_external_loads_possible is True
        if protection_needed:
            finding = _finding('main_encased_bridged_or_designed_for_loads', '(a)', main_encased_bridged_or_designed_for_loads)
        else:
            known_clear = short is False and excessive_external_loads_possible is False
            finding = _finding('main_cover_and_loading_basis_met', '(a)', True if known_clear else None)
        checks = [finding]
    else:
        minimum = (36 if converted_to_hydrogen else 48) if agricultural else 24 if rock_excavation else 36
        minimum_clause = '(a)(2)' if converted_to_hydrogen and agricultural else '(a)(1)'
        checks = [_finding(f'cover_at_least_{minimum}_in', minimum_clause, None if cover is None else cover >= minimum)]
        if converted_to_hydrogen:
            clause = '(a)(2)'
            checks.append(_finding('conversion_cover_survey_done', clause, conversion_survey_done))
            if agricultural:
                checks.append(_finding('preferred_cover_at_least_48_in', clause, None if cover is None else cover >= 48, recommendation=True))
            if added_cover_used:
                checks.append(_finding('added_cover_remains_during_operation', clause, added_cover_remains_during_operation))
    if deep_plowing_erosion_or_regrading_possible is not False:
        checks.append(_finding('additional_protection_provided', '(a)', additional_protection_provided if deep_plowing_erosion_or_regrading_possible else None))
    return tuple(checks)

def review_clearance(*, clearance_in=None, protective_precautions_taken: bool | None=None) -> Finding:
    """Apply the 18 in. clearance rule for an unrelated underground structure."""
    distance = None if clearance_in is None else _dimension(clearance_in, 'clearance', allow_zero=True)
    if protective_precautions_taken is not None and type(protective_precautions_taken) is not bool:
        raise ValueError('Protective precautions evidence must be bool or None')
    if distance is None:
        return _finding('clearance_established', '(b)', None)
    if distance >= 18:
        return _finding('minimum_clearance_met', '(b)', True)
    return _finding('protective_precautions_taken', '(b)', protective_precautions_taken)

def review_casing(*, superimposed_loads_withstood: bool | None=None, water_entry_possible: bool | None=None, ends_sealed: bool | None=None, seals_retain_carrier_maop: bool | None=None, casing_designed_for_carrier_maop_and_factor: bool | None=None, vents_installed: bool | None=None, vents_weather_protected: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    for flag in (superimposed_loads_withstood, water_entry_possible, ends_sealed, seals_retain_carrier_maop, casing_designed_for_carrier_maop_and_factor, vents_installed, vents_weather_protected):
        if flag is not None and type(flag) is not bool:
            raise ValueError('Casing applicability flags must be bool or None')
    checks = [_finding('superimposed_loads_withstood', '(c)', superimposed_loads_withstood)]
    if water_entry_possible is not False:
        checks.append(_finding('ends_sealed', '(c)', ends_sealed if water_entry_possible else None))
    if seals_retain_carrier_maop is not False:
        checks.append(_finding('casing_designed_for_carrier_maop_and_factor', '(c)', casing_designed_for_carrier_maop_and_factor if seals_retain_carrier_maop else None))
    checks.append(_finding('vents_installed', '(c)', vents_installed, recommendation=True))
    if vents_installed is True:
        checks.append(_finding('vents_weather_protected', '(c)', vents_weather_protected, recommendation=True))
    return tuple(checks)

@owned_record
@dataclass(frozen=True)
class CrossingProtectionEvidence:
    right_of_way_width_undefined: bool | None = None
    extension_need_evaluated_for_traffic_and_maintenance_loads: bool | None = None
    physical_barrier_used: bool | None = None
    right_of_way_maintenance_conflict_considered: bool | None = None
    straight_and_perpendicular_as_practicable: bool | None = None
    additional_protection_used: bool | None = None
    effective_education_program: bool | None = None
    continuing_surveillance: bool | None = None
    pipeline_patrolling: bool | None = None
    excavation_notification_available: bool | None = None
    excavation_notification_used: bool | None = None

@owned_record
@dataclass(frozen=True)
class CrossingProtectionReview:
    maximum_design_factor: Fraction
    findings: tuple[Finding, ...]
    factor_table: str = 'PL-3.7.1-5'
    factor_pdf_page: int = _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:131:27')
    factor_basis: DesignFactorBasis | None = None

def review_crossing_protection(source: FacilityFactorSource, evidence: CrossingProtectionEvidence, *, location_class: int, cased: bool, crossing_type: str, design_factor=None, proposed_wall_thickness=None, required_wall_thickness=None) -> CrossingProtectionReview:
    """See the public API and extraction documentation."""
    if type(cased) is not bool or type(crossing_type) is not str or crossing_type not in ('private', 'unimproved_public', 'hard_surface_or_rail'):
        raise ValueError('Specify casing status and a supported crossing type')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    facility = f"{('cased' if cased else 'uncased')}_{crossing_type}"
    basis = facility_design_basis(source, option='A', facility=facility, location_class=location_class)
    maximum = basis.value
    factor_ok = None if design_factor is None else _dimension(design_factor, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:154:77')) <= maximum
    checks = [_finding('design_factor_within_crossing_limit', '(d)', factor_ok)]
    if proposed_wall_thickness is not None or required_wall_thickness is not None:
        proposed = None if proposed_wall_thickness is None else _dimension(proposed_wall_thickness, 'proposed wall thickness')
        required = None if required_wall_thickness is None else _dimension(required_wall_thickness, 'required wall thickness')
        status = 'needs_evidence' if proposed is None or required is None else 'permitted' if proposed > required else 'not_applicable'
        checks.append(Finding('heavier_wall_protection', 'PL-3.7.3(d)(2)', status, 156))
    for field, applies, clause, recommendation, page in (('extension_need_evaluated_for_traffic_and_maintenance_loads', evidence.right_of_way_width_undefined, '(d)', False, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:166:62')), ('right_of_way_maintenance_conflict_considered', evidence.physical_barrier_used, '(d)(1)', True, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:167:105')), ('straight_and_perpendicular_as_practicable', True, '(d)(3)', True, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:168:76')), ('effective_education_program', evidence.additional_protection_used, '(d)(3)', False, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:169:94')), ('continuing_surveillance', evidence.additional_protection_used, '(d)(3)', False, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:170:90')), ('pipeline_patrolling', evidence.additional_protection_used, '(d)(3)', False, _piping_reference_rc3('rc3:b3112.pl373_buried_crossing:171:86'))):
        if applies is not False:
            checks.append(_finding(field, clause, getattr(evidence, field) if applies else None, recommendation=recommendation, page=page))
    notification = (evidence.additional_protection_used, evidence.excavation_notification_available)
    if False not in notification:
        checks.append(_finding('excavation_notification_used', '(d)(3)', evidence.excavation_notification_used if all(notification) else None, page=156))
    return CrossingProtectionReview(maximum, tuple(checks), factor_basis=basis)
