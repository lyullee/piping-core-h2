"""Fabricated branch reinforcement area calculation under PL-2.3.1(b)–(i)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from .ip34_design_evidence import Finding

def review_branch_load_evidence(*, pipe_stress_within_safe_limits: bool | None=None, remaining_wall_stress_accommodated: bool | None=None, pressure_shear_accommodated: bool | None=None, external_loads_accommodated: bool | None=None) -> tuple[Finding, ...]:
    """Review documented stress and load checks under PL-2.3.1(a)."""
    checks = {'pipe_stress_within_safe_limits': pipe_stress_within_safe_limits, 'remaining_wall_stress_accommodated': remaining_wall_stress_accommodated, 'pressure_shear_accommodated': pressure_shear_accommodated, 'external_loads_accommodated': external_loads_accommodated}
    for field, value in checks.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    return tuple((Finding(field, 'PL-2.3.1(a)', statuses[value], 140) for field, value in checks.items()))

def review_ring_or_saddle(*, ring_or_saddle_present: bool | None=None, covers_branch_to_header_weld: bool | None=None, vent_hole_provided: bool | None=None, vent_plugged_in_service: bool | None=None, plug_cannot_sustain_crevice_pressure: bool | None=None, accurately_fitted: bool | None=None, welding_qualities_comparable_to_pipe: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    if any((value is not None and type(value) is not bool for value in (ring_or_saddle_present, covers_branch_to_header_weld, vent_hole_provided, vent_plugged_in_service, plug_cannot_sustain_crevice_pressure, accurately_fitted, welding_qualities_comparable_to_pipe))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl231_reinforcement:45:25'))
    vent_conditions = (ring_or_saddle_present, covers_branch_to_header_weld)
    findings = []
    for field, paragraph, conditions, value, recommended in (('vent_hole_provided', 'h', vent_conditions, vent_hole_provided, False), ('vent_plugged_in_service', 'h', (*vent_conditions, vent_hole_provided), vent_plugged_in_service, True), ('plug_cannot_sustain_crevice_pressure', 'h', (*vent_conditions, vent_hole_provided, vent_plugged_in_service), plug_cannot_sustain_crevice_pressure, True), ('ring_or_saddle_accurately_fitted', 'k', (ring_or_saddle_present,), accurately_fitted, False), ('welding_qualities_comparable_to_pipe', 'g', (ring_or_saddle_present,), welding_qualities_comparable_to_pipe, False)):
        status = 'not_applicable'
        if False not in conditions:
            status = {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value if all(conditions) else None]
        findings.append(Finding(field, f'PL-2.3.1({paragraph})', status, 141))
    return tuple(findings)

def review_branch_attachment(*, full_thickness_branch_weld_with_fillet=None, concave_fillet_used=None, ring_or_saddle_present=None, reinforcement_attached_per_gr349=None, full_reinforcement_fillet_used=None, edge_relief_or_chamfer_meets_recommendation=None) -> tuple[Finding, ...]:
    """Review PL-2.3.1(j) using weld inspection and GR-3.4.9 evidence."""
    values = (full_thickness_branch_weld_with_fillet, concave_fillet_used, ring_or_saddle_present, reinforcement_attached_per_gr349, full_reinforcement_fillet_used, edge_relief_or_chamfer_meets_recommendation)
    if any((value is not None and type(value) is not bool for value in values)):
        raise ValueError('Branch attachment evidence must be bool or None')
    without_full_fillet = None if full_reinforcement_fillet_used is None else not full_reinforcement_fillet_used
    findings = []
    for field, value, conditions, recommended in (('full_thickness_branch_weld_with_fillet', full_thickness_branch_weld_with_fillet, (), False), ('concave_fillet_used', concave_fillet_used, (), True), ('reinforcement_attached_per_gr349', reinforcement_attached_per_gr349, (ring_or_saddle_present,), False), ('edge_relief_or_chamfer_meets_recommendation', edge_relief_or_chamfer_meets_recommendation, (ring_or_saddle_present, without_full_fillet), True)):
        status = 'not_applicable' if False in conditions else {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value if all(conditions) else None]
        findings.append(Finding(field, 'PL-2.3.1(j)', status, 141))
    return tuple(findings)

def _dimension(value, label, *, allow_zero=False):
    if isinstance(value, (str, bool, float, Enum)):
        raise ValueError(f'{label} requires an exact numeric value')
    try:
        exact = Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f'{label} must be finite') from error
    if exact < 0 or (exact == 0 and (not allow_zero)):
        raise ValueError(f'{label} is outside its valid range')
    return exact

def review_branch_angle(*, branch_angle_degrees=None, individual_design_study_completed: bool | None=None, reinforcement_compensates_for_reduced_strength: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    angle = None if branch_angle_degrees is None else _dimension(branch_angle_degrees, 'branch angle')
    if angle is not None and angle > 90:
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl231_reinforcement:113:25'))
    clause = 'PL-2.3.1(l)'
    findings = []
    for field, value in (('individual_design_study_completed', individual_design_study_completed), ('reinforcement_compensates_for_reduced_strength', reinforcement_compensates_for_reduced_strength)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        if angle is None:
            status = 'needs_evidence'
        elif angle >= 85:
            status = 'not_applicable'
        else:
            status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        findings.append(Finding(field, clause, status, 141))
    return tuple(findings)

@owned_record
@dataclass(frozen=True)
class ReinforcementZone:
    opening_dimension: Fraction
    axial_extent_each_side: Fraction
    normal_extent_from_header_surface: Fraction
    outward_extent_from_header_or_reinforcement: Fraction
    clause: str = 'PL-2.3.1(e)'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.pl231_reinforcement:138:33')

def reinforcement_zone(*, finished_opening_length_along_run, branch_inside_diameter, header_wall_thickness, branch_wall_thickness) -> ReinforcementZone:
    """Return the independent geometric limits, in consistent net dimensions."""
    opening = max(_dimension(finished_opening_length_along_run, 'opening length'), _dimension(branch_inside_diameter, 'branch inside diameter'))
    return ReinforcementZone(opening, opening, Fraction(_piping_reference_rc3('rc3:b3112.pl231_reinforcement:152:17'), _piping_reference_rc3('rc3:b3112.pl231_reinforcement:152:20')) * _dimension(header_wall_thickness, _piping_reference_rc3('rc3:b3112.pl231_reinforcement:152:59')), Fraction(_piping_reference_rc3('rc3:b3112.pl231_reinforcement:153:17'), _piping_reference_rc3('rc3:b3112.pl231_reinforcement:153:20')) * _dimension(branch_wall_thickness, _piping_reference_rc3('rc3:b3112.pl231_reinforcement:153:59')))

@owned_record
@dataclass(frozen=True)
class AddedMetal:
    """One in-zone, nonoverlapping area of weld or reinforcing metal."""
    area: Fraction
    allowable_working_stress: Fraction
    kind: str = 'eligible'

@owned_record
@dataclass(frozen=True)
class ReinforcementAreaReview:
    required_area: Fraction
    header_excess_area: Fraction
    branch_excess_area: Fraction
    credited_added_area: Fraction
    available_area: Fraction
    area_meets: bool
    clause: str = 'PL-2.3.1(b)-(i)'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.pl231_reinforcement:175:33')
    excluded_rib_and_gusset_area: Fraction = Fraction(_piping_reference_rc3('rc3:b3112.pl231_reinforcement:178:54'))

def review_reinforcement_area(zone: ReinforcementZone, *, required_header_wall_thickness, header_excess_area, branch_excess_area, header_allowable_working_stress, added_metal: tuple[AddedMetal, ...]=()) -> ReinforcementAreaReview:
    """See the public API and extraction documentation."""
    opening = _dimension(zone.opening_dimension, 'opening dimension')
    required = opening * _dimension(required_header_wall_thickness, 'required header wall')
    header_area = _dimension(header_excess_area, 'header excess area', allow_zero=True)
    branch_area = _dimension(branch_excess_area, 'branch excess area', allow_zero=True)
    header_stress = _dimension(header_allowable_working_stress, 'header allowable stress')
    credited = Fraction()
    excluded = Fraction()
    for metal in added_metal:
        area = _dimension(metal.area, 'added metal area', allow_zero=True)
        if type(metal.kind) is not str:
            raise ValueError('Added metal kind must be a native string')
        if metal.kind in ('rib', 'gusset'):
            excluded += area
            continue
        if metal.kind != 'eligible':
            raise ValueError('Added metal kind must be eligible, rib, or gusset')
        stress = _dimension(metal.allowable_working_stress, 'added metal allowable stress')
        credited += area * min(1, stress / header_stress)
    available = header_area + branch_area + credited
    return ReinforcementAreaReview(required, header_area, branch_area, credited, available, available >= required, excluded_rib_and_gusset_area=excluded)
