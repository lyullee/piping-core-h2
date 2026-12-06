"""Pipeline follow-up under PL-3.6.3 through PL-3.6.5."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 150)

def review_pressure_protection(*, lowered_under_pl362: bool | None=None, segment_maop=None, parent_maop=None, suitable_unconfined_device_installed_per_pl313: bool | None=None) -> Finding:
    clause = 'PL-3.6.3'
    for value in (lowered_under_pl362, suitable_unconfined_device_installed_per_pl313):
        if value is not None and type(value) is not bool:
            raise ValueError('Pressure protection evidence must be bool or None')
    segment = None if segment_maop is None else _dimension(segment_maop, 'segment MAOP')
    parent = None if parent_maop is None else _dimension(parent_maop, 'parent MAOP')
    field = 'suitable_unconfined_device_installed_per_pl313'
    if lowered_under_pl362 is False or (segment is not None and parent is not None and (segment >= parent)):
        return Finding(field, clause, 'not_applicable', 150)
    applies = lowered_under_pl362 is True and segment is not None and (parent is not None)
    return _check(field, clause, suitable_unconfined_device_installed_per_pl313 if applies else None)

def review_valve_locations(*, class_changed: bool | None=None, sectionalizing_valve_locations_reviewed: bool | None=None, access_routes_evaluated: bool | None=None, pipeline_evacuation_effects_determined: bool | None=None, new_routes_and_plans_needed: bool | None=None, required_routes_and_plans_developed: bool | None=None) -> tuple[Finding, ...]:
    clause = 'PL-3.6.4'
    for value in (class_changed, new_routes_and_plans_needed, sectionalizing_valve_locations_reviewed, access_routes_evaluated, pipeline_evacuation_effects_determined, required_routes_and_plans_developed):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    findings = []
    if class_changed is not True:
        findings.append(Finding('location_class_change', clause, 'not_applicable' if class_changed is False else 'needs_evidence', 150))
    for field, value, conditions in (('sectionalizing_valve_locations_reviewed', sectionalizing_valve_locations_reviewed, (class_changed,)), ('access_routes_evaluated', access_routes_evaluated, (class_changed,)), ('pipeline_evacuation_effects_determined', pipeline_evacuation_effects_determined, (class_changed,)), ('required_routes_and_plans_developed', required_routes_and_plans_developed, (class_changed, new_routes_and_plans_needed))):
        findings.append(Finding(field, clause, 'not_applicable', 150) if False in conditions else _check(field, clause, value if all(conditions) else None))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class PublicAssemblyEvidence:
    new_facility_near_existing_steel_pipeline: bool | None = None
    failure_consequences_considered: bool | None = None
    infrequent_use_and_occupancy_risk_acceptably_low: bool | None = None
    operator_study_establishes_adequate_safety: bool | None = None
    hydrostatic_retest: bool | None = None
    class3_patrol_and_leakage_survey_intervals_met: bool | None = None
    facility_likely_to_encourage_construction: bool | None = None
    appropriate_markers_provided: bool | None = None

def review_existing_public_assembly(evidence: PublicAssemblyEvidence, *, location_class: int, smys, maximum_allowable_hoop_stress=None, material_performance_factor=None, hydrostatic_retest_hours=None, hydrostatic_retest_hoop_stress=None, frequent_concentration_of_people: bool | None=None) -> tuple[Finding, ...]:
    """Check the 40% SMYS route or the operator's study and hydrostatic retest route."""
    if type(location_class) is not int or location_class not in _piping_reference('b3112.pl363_365_followup:79:64'):
        raise ValueError('location_class must be 1 through 4')
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    if frequent_concentration_of_people is not None and type(frequent_concentration_of_people) is not bool:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl363_365_followup:88:25'))
    strength = _dimension(smys, 'SMYS')
    maximum_allowable_hoop_stress = None if maximum_allowable_hoop_stress is None else _dimension(maximum_allowable_hoop_stress, _piping_reference_rc3('rc3:b3112.pl363_365_followup:90:129'), allow_zero=True)
    material_performance_factor = None if material_performance_factor is None else _dimension(material_performance_factor, _piping_reference_rc3('rc3:b3112.pl363_365_followup:91:123'))
    if material_performance_factor is not None and material_performance_factor > 1:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl363_365_followup:93:25'))
    hydrostatic_retest_hours = None if hydrostatic_retest_hours is None else _dimension(hydrostatic_retest_hours, 'hydrostatic retest hours', allow_zero=True)
    hydrostatic_retest_hoop_stress = None if hydrostatic_retest_hoop_stress is None else _dimension(hydrostatic_retest_hoop_stress, 'retest hoop stress')
    exception = evidence.infrequent_use_and_occupancy_risk_acceptably_low
    if frequent_concentration_of_people is True:
        if exception is True:
            raise ValueError('Frequent concentration conflicts with the infrequent-use exception')
        exception = False
    near = evidence.new_facility_near_existing_steel_pipeline
    if location_class > 2 or near is False:
        return (Finding('nearby_public_assembly', 'PL-3.6.5(a)', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl363_365_followup:103:83')),)
    if near is None:
        return (_check('nearby_public_assembly', 'PL-3.6.5(a)', None),)
    findings = [_check('failure_consequences_considered', 'PL-3.6.5(a)', evidence.failure_consequences_considered)]
    findings.append(Finding('paragraph_b_applicability', 'PL-3.6.5(a)(1)', {True: 'not_applicable', False: 'required', None: 'needs_evidence'}[exception], 150))
    findings.append(_check('paragraph_b_exception_eligible', 'PL-3.6.5(a)(2)', exception))
    alternative_fields = _piping_reference('b3112.pl363_365_followup:110:25')
    if exception is True:
        for field in ('maximum_allowable_hoop_stress_at_most_40_percent_smys', 'public_assembly_compliance_route_established'):
            findings.append(Finding(field, 'PL-3.6.5(b)', 'not_applicable', 150))
        findings.extend((Finding(field, 'PL-3.6.5' + paragraph, 'not_applicable', 150) for field, paragraph in alternative_fields))
        return tuple(findings)
    direct_ok = None if maximum_allowable_hoop_stress is None else 5 * _dimension(maximum_allowable_hoop_stress, _piping_reference_rc3('rc3:b3112.pl363_365_followup:121:54'), allow_zero=True) <= 2 * strength
    findings.append(_check('maximum_allowable_hoop_stress_at_most_40_percent_smys', 'PL-3.6.5(b)', direct_ok))
    if direct_ok:
        findings.append(_check('public_assembly_compliance_route_established', 'PL-3.6.5(b)', True))
        findings.extend((Finding(field, 'PL-3.6.5' + paragraph, 'not_applicable', 150) for field, paragraph in alternative_fields))
        return tuple(findings)
    alternative = []
    duration_ok = None if hydrostatic_retest_hours is None else _dimension(hydrostatic_retest_hours, 'hydrostatic retest hours', allow_zero=True) >= 2
    stress_ok = None
    if material_performance_factor is not None and hydrostatic_retest_hoop_stress is not None:
        hf = _dimension(material_performance_factor, _piping_reference_rc3('rc3:b3112.pl363_365_followup:134:53'))
        stress_ok = _dimension(hydrostatic_retest_hoop_stress, 'retest hoop stress') >= strength * hf
    calculated = {'hydrostatic_retest_at_least_two_hours': duration_ok, 'hydrostatic_retest_at_least_sm': stress_ok}
    for field, paragraph in alternative_fields[:-1]:
        value = calculated[field] if field in calculated else getattr(evidence, field)
        alternative.append(_check(field, 'PL-3.6.5' + paragraph, value))
    if evidence.facility_likely_to_encourage_construction is not False:
        alternative.append(_check('appropriate_markers_provided', 'PL-3.6.5(b)(3)', evidence.appropriate_markers_provided if evidence.facility_likely_to_encourage_construction else None))
    else:
        alternative.append(Finding('appropriate_markers_provided', 'PL-3.6.5(b)(3)', 'not_applicable', 150))
    alternative_statuses = {item.status for item in alternative}
    alternative_ok = False if 'not_met' in alternative_statuses else None if 'needs_evidence' in alternative_statuses else True
    findings.extend(alternative)
    route_ok = True if alternative_ok is True else False if direct_ok is False and alternative_ok is False and (exception is False) else None
    findings.append(_check('public_assembly_compliance_route_established', 'PL-3.6.5(b)', route_ok))
    return tuple(findings)
