"""Buried pipeline anchorage and trench support checks under PL-2.8."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class BuriedPipingEvidence:
    bend_or_offset_present: bool | None = None
    bend_thrust_resisted_by_anchorage_friction_or_pipe: bool | None = None
    bend_anchored_by_soil_bearing: bool | None = None
    soil_friction_restraint_in_doubt: bool | None = None
    soil_friction_calculated: bool | None = None
    additional_anchoring_indicated: bool | None = None
    indicated_anchoring_installed: bool | None = None
    bend_anchored: bool | None = None
    nearby_joints_resist_pullout_as_manufactured: bool | None = None
    bracing_or_strapping_absorbs_pressure_thrust: bool | None = None
    uniform_adequate_trench_support: bool | None = None
    branch_lateral_thrust_present: bool | None = None
    consolidated_fill_or_other_thrust_restraint_adequate: bool | None = None
    rock_shield_draped: bool | None = None
    suitable_backfill_and_padding_provide_continuous_support: bool | None = None
    new_branch_through_consolidated_backfill: bool | None = None
    header_and_branch_have_firm_foundation: bool | None = None
    connection_to_fixed_object_at_movement_location: bool | None = None
    flexibility_accommodates_differential_movement: bool | None = None
    anchor_limits_differential_movement: bool | None = None

@owned_record
@dataclass(frozen=True)
class BuriedPipingReview:
    findings: tuple[Finding, ...]
    peak_soil_bearing_pressure: Fraction | None
    soil_bearing_pressure_margin: Fraction | None

def review_buried_piping(evidence: BuriedPipingEvidence, **inputs) -> tuple[Finding, ...]:
    return evaluate_buried_piping(evidence, **inputs).findings

def evaluate_buried_piping(evidence: BuriedPipingEvidence, *, soil_bearing_pressure=None, allowable_soil_bearing_pressure=None, soil_bearing_load=None, effective_soil_bearing_area=None, peak_to_average_pressure_factor=None) -> BuriedPipingReview:
    """Use compatible load, area and pressure units for the bearing check.

    Supply a peak-to-average factor from the bearing analysis. Use 1 only
    for a uniform pressure distribution.
    """
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    actual = None if soil_bearing_pressure is None else _dimension(soil_bearing_pressure, 'soil bearing pressure', allow_zero=True)
    limit = None if allowable_soil_bearing_pressure is None else _dimension(allowable_soil_bearing_pressure, 'allowable soil bearing pressure')
    load = None if soil_bearing_load is None else _dimension(soil_bearing_load, 'soil bearing load', allow_zero=True)
    area = None if effective_soil_bearing_area is None else _dimension(effective_soil_bearing_area, 'effective soil bearing area')
    if peak_to_average_pressure_factor is not None:
        factor = _dimension(peak_to_average_pressure_factor, 'peak-to-average pressure factor')
        if factor < 1:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl28_buried_anchorage:72:29'))
        if load is not None and area is not None:
            calculated = factor * load / area
            if actual is not None and actual != calculated:
                raise ValueError('Supplied bearing pressure differs from the calculated peak pressure')
            actual = calculated
    bearing_ok = None if actual is None or limit is None else actual <= limit
    findings = []

    def check(field, paragraph, value, *conditions):
        if False in conditions:
            status = 'not_applicable'
        else:
            status = 'needs_evidence' if None in conditions else {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        findings.append(Finding(field, f'PL-2.8.{paragraph}', status, 146))

    def either(first, second):
        return True if True in (first, second) else None if None in (first, second) else False
    bend = evidence.bend_or_offset_present
    anchored = evidence.bend_anchored
    bearing = evidence.bend_anchored_by_soil_bearing
    if bearing is True:
        if anchored is False or bend is False:
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl28_buried_anchorage:98:29'))
        anchored = True
        bend = True
    elif anchored is True:
        if bend is False:
            raise ValueError('Bend anchorage requires a bend or offset')
        bend = True
    check('bend_thrust_resisted', 1, evidence.bend_thrust_resisted_by_anchorage_friction_or_pipe, bend)
    check('soil_bearing_pressure_within_capacity', 2, bearing_ok, bend, bearing)
    doubt = evidence.soil_friction_restraint_in_doubt
    check('soil_friction_calculated', 3, evidence.soil_friction_calculated, doubt)
    check('indicated_anchoring_installed', 3, evidence.indicated_anchoring_installed, doubt, evidence.additional_anchoring_indicated)
    check('nearby_joints_resist_pullout_or_are_braced', 4, either(evidence.nearby_joints_resist_pullout_as_manufactured, evidence.bracing_or_strapping_absorbs_pressure_thrust), bend, None if anchored is None else not anchored)
    check('uniform_adequate_trench_support', 5, evidence.uniform_adequate_trench_support)
    check('branch_lateral_thrust_resisted', 5, evidence.consolidated_fill_or_other_thrust_restraint_adequate, evidence.branch_lateral_thrust_present)
    check('rock_shield_backfill_and_padding', 5, evidence.suitable_backfill_and_padding_provide_continuous_support, evidence.rock_shield_draped)
    check('header_and_branch_have_firm_foundation', 5, evidence.header_and_branch_have_firm_foundation, evidence.new_branch_through_consolidated_backfill)
    check('differential_movement_accommodated_or_limited', 6, either(evidence.flexibility_accommodates_differential_movement, evidence.anchor_limits_differential_movement), evidence.connection_to_fixed_object_at_movement_location)
    peak = actual if bearing is True else None
    margin = None if peak is None or limit is None else limit - peak
    return BuriedPipingReview(tuple(findings), peak, margin)
