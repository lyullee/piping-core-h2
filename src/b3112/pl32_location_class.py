"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class LocationClassReview:
    base_class: int | None
    required_design_class: int | None
    findings: tuple[Finding, ...]

def is_multistory_building(*, floors_above_ground: int) -> bool:
    """The ground floor counts toward the four-floor threshold."""
    if type(floors_above_ground) is not int or floors_above_ground < 0:
        raise ValueError('Above-ground floor count must be a nonnegative integer')
    return floors_above_ground >= 4

def maximum_surveyed_building_count(*, route_length_ft, occupancy_points: tuple[tuple[Fraction, Fraction, int], ...]) -> int:
    """Count the densest one-mile window of an already surveyed route.

    Each record is route station, shortest lateral offset in feet and
    occupancy count (separate dwelling units counted individually).
    """
    length = _dimension(route_length_ft, 'route length')
    if length < 5280:
        raise ValueError('Use a representative one-mile count for routes shorter than one mile')
    included = []
    for station, offset, count in occupancy_points:
        station = _dimension(station, 'route station', allow_zero=True)
        offset = _dimension(offset, 'lateral distance', allow_zero=True)
        if station > length or type(count) is not int or count < 1:
            raise ValueError('Provide a station on the route and a positive occupancy count')
        if offset <= 660:
            included.append((station, count))
    included.sort()
    left = total = maximum = 0
    for station, count in included:
        total += count
        while station - included[left][0] > 5280:
            total -= included[left][1]
            left += 1
        maximum = max(maximum, total)
    return maximum

def review_location_class(*, maximum_building_count_per_mile: int | None=None, class4_area_conditions: bool | None=None, near_public_assembly: bool | None=None, people_per_instance_or_location: int | None=None, dense_concentration_established: bool | None=None, facility_used_infrequently: bool | None=None, consequences_considered: bool | None=None, lifetime_cover_adequate: bool | None=None) -> LocationClassReview:
    """Use a surveyed maximum 1-mile count, or a representative count for short lines.

    Count separate dwelling units individually. Supply the Class 4 and proximity
    determinations from the route survey. Apply the infrequent-use exception
    in the Class 1 or 2 cases addressed by PL-3.3.1.
    Provide a documented concentration determination to apply PL-3.3.2
    without relying on the legacy headcount screen.
    """
    for value in (maximum_building_count_per_mile, people_per_instance_or_location):
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError('Counts must be nonnegative integers')
    for value in (class4_area_conditions, near_public_assembly, facility_used_infrequently, dense_concentration_established, consequences_considered, lifetime_cover_adequate):
        if value is not None and type(value) is not bool:
            raise ValueError('Survey and design evidence must be bool or None')
    count = maximum_building_count_per_mile
    base = None
    if class4_area_conditions is True:
        base = 4
    elif class4_area_conditions is False and count is not None:
        base = 1 if count <= 10 else 2 if count < 46 else 3
    if base is None:
        return LocationClassReview(None, None, (Finding('base_location_class_established', 'PL-3.2.2', 'needs_evidence', _piping_reference_rc3('rc3:b3112.pl32_location_class:92:85')),))
    if base == 4:
        return LocationClassReview(4, 4, ())
    people = people_per_instance_or_location
    dense = dense_concentration_established
    if dense is None and people is not None:
        dense = people >= 20
    if near_public_assembly is False or dense is False:
        return LocationClassReview(base, base, ())
    if near_public_assembly is None or dense is None or (base <= 2 and facility_used_infrequently is None):
        return LocationClassReview(base, None, (Finding('public_assembly_design_basis_established', 'PL-3.3', 'needs_evidence', _piping_reference_rc3('rc3:b3112.pl32_location_class:104:92')),))
    findings = []
    if base <= 2:
        findings.append(_finding('consequences_considered', 'PL-3.3.1', consequences_considered))
        findings.append(_finding('pl332_exception_eligible', 'PL-3.3.1', facility_used_infrequently))
        if facility_used_infrequently:
            findings.append(_finding('lifetime_cover_adequate', 'PL-3.3.1', lifetime_cover_adequate))
            return LocationClassReview(base, base, tuple(findings))
    findings.append(Finding('class_4_required_for_nearby_concentration', 'PL-3.3.2', 'required', 148))
    return LocationClassReview(base, 4, tuple(findings))

def review_short_pipeline_location_class(*, route_length_ft, representative_building_count_per_mile: int | None=None, **survey_evidence) -> LocationClassReview:
    """Apply a representative one-mile density to a route shorter than one mile."""
    if _dimension(route_length_ft, 'route length') >= 5280:
        raise ValueError('PL-3.2.1(c) applies to routes shorter than one mile')
    return review_location_class(maximum_building_count_per_mile=representative_building_count_per_mile, **survey_evidence)

def _finding(field, clause, value, page=148):
    return Finding(field, clause, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], page)

def review_class1_division2(*, design_factor, test_pressure, maximum_operating_pressure) -> tuple[Finding, ...]:
    """Apply the Class 1 Division 2 general ceiling and test pressure ratio."""
    factor = _dimension(design_factor, _piping_reference_rc3('rc3:b3112.pl32_location_class:133:39'))
    test = _dimension(test_pressure, _piping_reference_rc3('rc3:b3112.pl32_location_class:134:37'))
    mop = _dimension(maximum_operating_pressure, _piping_reference_rc3('rc3:b3112.pl32_location_class:135:49'))
    clause = 'PL-3.2.2(a)(2)'
    return (_finding('general_design_factor_at_most_0_72', clause, factor <= Fraction(_piping_reference_rc3('rc3:b3112.pl32_location_class:138:82'), _piping_reference_rc3('rc3:b3112.pl32_location_class:138:86'))), _finding('tested_to_at_least_1_1_times_mop', clause, test >= Fraction(_piping_reference_rc3('rc3:b3112.pl32_location_class:139:78'), _piping_reference_rc3('rc3:b3112.pl32_location_class:139:82')) * mop))

def review_cluster_termination(*, distance_to_nearest_cluster_building_ft) -> Finding:
    """See the public API and extraction documentation."""
    distance = _dimension(distance_to_nearest_cluster_building_ft, 'cluster distance', allow_zero=True)
    return _finding('termination_at_least_660_ft_from_cluster', 'PL-3.2.1(b)', distance >= 660, 147)

def review_location_design_basis(location: LocationClassReview, *, location_class_used_for_design_construction_and_test_basis: bool | None=None, applicable_design_factor_evaluated_for_construction: bool | None=None, future_development_considered_in_classification: bool | None=None, future_development_likely_to_change_class: bool | None=None, likely_change_addressed_in_design: bool | None=None, likely_change_addressed_in_testing: bool | None=None) -> tuple[Finding, ...]:
    """Review how the surveyed location class was used under PL-3.4."""
    if not isinstance(location, LocationClassReview):
        raise ValueError('Provide a LocationClassReview')
    for value in (location.base_class, location.required_design_class):
        if value is not None and (type(value) is not int or value not in _piping_reference('b3112.pl32_location_class:160:73')):
            raise ValueError('Location classes must be native integers from one to four or None')
    if location.required_design_class is not None and (location.base_class is None or location.required_design_class < location.base_class):
        raise ValueError('The required design class cannot be established without or below the base class')
    evidence = {'location_class_used_for_design_construction_and_test_basis': location_class_used_for_design_construction_and_test_basis, 'applicable_design_factor_evaluated_for_construction': applicable_design_factor_evaluated_for_construction, 'future_development_considered_in_classification': future_development_considered_in_classification, 'future_development_likely_to_change_class': future_development_likely_to_change_class, 'likely_change_addressed_in_design': likely_change_addressed_in_design, 'likely_change_addressed_in_testing': likely_change_addressed_in_testing}
    for name, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    has_class = location.required_design_class is not None
    findings = [_finding('location_class_used_for_design_construction_and_test_basis', 'PL-3.4.1', location_class_used_for_design_construction_and_test_basis if has_class else None), _finding('applicable_design_factor_evaluated_for_construction', 'PL-3.4.1', applicable_design_factor_evaluated_for_construction if has_class else None), _finding('future_development_considered_in_classification', 'PL-3.4.2', future_development_considered_in_classification)]
    if future_development_likely_to_change_class is None:
        findings.append(_finding('likelihood_of_location_class_change_established', 'PL-3.4.2', None))
    for field in ('likely_change_addressed_in_design', 'likely_change_addressed_in_testing'):
        if future_development_likely_to_change_class is False:
            findings.append(Finding(field, 'PL-3.4.2', 'not_applicable', 148))
        else:
            findings.append(_finding(field, 'PL-3.4.2', evidence[field] if future_development_likely_to_change_class else None))
    return tuple(findings)
