"""Field cold bends and factory welding elbows under PL-3.7.5."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Protocol
from enum import Enum
from collections.abc import Mapping
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl371_pressure import thermal_exposure_pressure_factor
from .pl25_thermal import _temperature_f
from .provenance import SourceSnapshot, ProvenanceIdentity

class BendLimitSource(Protocol):

    def pl375_bend_limits(self) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class ColdBendReview(ProvenanceIdentity):
    table_radius_in: Fraction
    table_deflection_deg: Fraction | None
    findings: tuple[Finding, ...]
    table_evidence: dict | None = field(default=None, compare=False, repr=False)

    def __post_init__(self):
        if self.table_evidence is not None:
            object.__setattr__(self, 'table_evidence', SourceSnapshot(self.table_evidence))
        object.__setattr__(self, 'findings', tuple(self.findings))

def _finding(field, suffix, value):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, 'PL-3.7.5' + suffix, {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 156)

def review_cold_bend(source: BendLimitSource, *, nps, nominal_od_in, radius_in=None, deflection_per_od_deg=None, damage_free: bool | None=None, remaining_wall_in=None, minimum_wall_per_pl371a_in=None, all_other_section_requirements_met: bool | None=None) -> ColdBendReview:
    """See the public API and extraction documentation."""
    size = _dimension(nps, 'NPS')
    od = _dimension(nominal_od_in, 'nominal OD')
    supplied_rows = source.pl375_bend_limits()
    if not isinstance(supplied_rows, (tuple, list)) or not supplied_rows:
        raise ValueError('Provide bend-limit source rows')
    for row in supplied_rows:
        if not isinstance(row, Mapping):
            raise ValueError('Bend-limit source rows must be mappings')
        selectors = [key for key in ('nps', 'nps_lt', 'nps_ge') if key in row]
        if len(selectors) != 1:
            raise ValueError('Each bend-limit source row requires one NPS selector')
        _dimension(row[selectors[0]], 'bend table NPS')
        _dimension(row.get('minimum_radius_in_diameters'), 'bend table radius multiplier')
        angle_value = row.get('maximum_deflection_deg')
        if angle_value is not None:
            if isinstance(angle_value, (bool, float, Enum)):
                raise ValueError('Bend table deflection must be an exact number')
            try:
                _dimension(Fraction(angle_value), 'bend table deflection', allow_zero=True)
            except (TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
                raise ValueError('Bend table deflection must be an exact nonnegative number') from error
        if 'table_label' in row and (type(row['table_label']) is not str or row['table_label'] != 'PL-3.7.5-1'):
            raise ValueError('Bend-limit source table identity conflicts')
    for value in (damage_free, all_other_section_requirements_met):
        if value is not None and type(value) is not bool:
            raise ValueError('Bend evidence must be bool or None')
    for value, name, zero in ((radius_in, _piping_reference_rc3('rc3:b3112.pl375_bends:73:39'), False), (deflection_per_od_deg, 'deflection', True), (remaining_wall_in, _piping_reference_rc3('rc3:b3112.pl375_bends:74:47'), True), (minimum_wall_per_pl371a_in, 'required wall', False)):
        if value is not None:
            _dimension(value, name, allow_zero=zero)
    rows = [row for row in supplied_rows if size == row.get('nps') or ('nps_lt' in row and size < row['nps_lt']) or ('nps_ge' in row and size >= row['nps_ge'])]
    if len(rows) != 1:
        raise ValueError('NPS must match exactly one printed table row')
    row = rows[0]
    radius = od * _dimension(row['minimum_radius_in_diameters'], 'bend table radius multiplier')
    angle = row['maximum_deflection_deg']
    angle = None if angle is None else Fraction(angle)
    checks = [_finding('free_of_buckling_cracks_and_mechanical_damage', '(a)(1)', damage_free)]
    wall_ok = None if remaining_wall_in is None or minimum_wall_per_pl371a_in is None else _dimension(remaining_wall_in, _piping_reference_rc3('rc3:b3112.pl375_bends:88:38'), allow_zero=True) >= _dimension(minimum_wall_per_pl371a_in, 'required wall')
    if size < 12:
        checks.append(_finding('wall_after_bending_meets_pl371a', '(a)(4)', wall_ok))
    else:
        if radius_in is not None and deflection_per_od_deg is not None:
            raise ValueError('Provide one table method per review')
        geometry = None
        if radius_in is not None:
            geometry = _dimension(radius_in, _piping_reference_rc3('rc3:b3112.pl375_bends:97:45')) >= radius
        elif deflection_per_od_deg is not None:
            if angle is None:
                raise ValueError('The selected bend table has no numeric deflection limit')
            geometry = _dimension(deflection_per_od_deg, 'deflection', allow_zero=True) <= angle
        if geometry is False:
            checks.append(_finding('wall_after_bending_meets_pl371a', '(a)(3)', wall_ok))
            checks.append(_finding('other_requirements_for_shorter_radius_met', '(a)(3)', all_other_section_requirements_met))
        else:
            checks.append(_finding('table_bend_limit_met', '(a)(2)', geometry))
    return ColdBendReview(radius, angle, tuple(checks), row)

def review_factory_elbow(*, nps, crotch_arc_length_in=None) -> Finding:
    """See the public API and extraction documentation."""
    size = _dimension(nps, 'NPS')
    if crotch_arc_length_in is not None:
        _dimension(crotch_arc_length_in, 'crotch arc length')
    if size < 2:
        return Finding('minimum_crotch_arc_length', 'PL-3.7.5(b)', 'not_applicable', 156)
    value = None if crotch_arc_length_in is None else _dimension(crotch_arc_length_in, 'crotch arc length') >= 1
    return _finding('minimum_crotch_arc_length', '(b)', value)

def review_direction_change(*, method: str | None=None, applicable_limitations_met: bool | None=None) -> Finding:
    """See the public API and extraction documentation."""
    if method is not None and type(method) is not str:
        raise ValueError('method must be a string or None')
    if applicable_limitations_met is not None and type(applicable_limitations_met) is not bool:
        raise ValueError('applicable_limitations_met must be bool or None')
    permitted_method = None if method is None else method in ('bend', 'elbow', 'miter')
    eligible = False if permitted_method is False else applicable_limitations_met if permitted_method is True else None
    return _finding('direction_change_method_within_applicable_limits', '(a)', eligible)

@owned_record
@dataclass(frozen=True)
class HotBendReview:
    thermal_pressure_limit: Fraction | None
    findings: tuple[Finding, ...]

def review_hot_bend(*, cold_worked_or_heat_treated: bool | None=None, formula_pressure=None, proposed_pressure=None, maximum_exposure_temperature_f=None, hours_above_600_f=None, damage_free: bool | None=None) -> HotBendReview:
    """Review the bend and the thermal limit referenced by PL-3.7.5(a)(5).

    Pressures must use a common unit. Supply the exposure at the evaluated
    location. Other PL-3.7.1 pressure limits apply independently.
    """
    if cold_worked_or_heat_treated is not None and type(cold_worked_or_heat_treated) is not bool:
        raise ValueError('Material condition must be bool or None')
    for value, name, zero in ((formula_pressure, 'formula pressure', False), (proposed_pressure, 'proposed pressure', True), (hours_above_600_f, 'hours above 600F', True)):
        if value is not None:
            _dimension(value, name, allow_zero=zero)
    if maximum_exposure_temperature_f is not None:
        _temperature_f(maximum_exposure_temperature_f)
    findings = [_finding('free_of_buckling_cracks_and_mechanical_damage', '(a)(1)', damage_free)]
    if cold_worked_or_heat_treated is False:
        findings.append(Finding('thermal_pressure_limit', 'PL-3.7.5(a)(5)', 'not_applicable', 156))
        return HotBendReview(None, tuple(findings))
    limit = None
    if cold_worked_or_heat_treated and formula_pressure is not None and (maximum_exposure_temperature_f is not None):
        temperature = _temperature_f(maximum_exposure_temperature_f)
        if not 600 < temperature <= 900 or hours_above_600_f is not None:
            factor = thermal_exposure_pressure_factor(temperature, hours_above_600_f)
            limit = _dimension(formula_pressure, 'formula pressure') * factor
    pressure_ok = None if limit is None or proposed_pressure is None else _dimension(proposed_pressure, 'proposed pressure', allow_zero=True) <= limit
    findings.append(_finding('thermal_pressure_limit', '(a)(5)', pressure_ok))
    return HotBendReview(limit, tuple(findings))

def review_construction_specifications(*, specifications_cover_all_phases: bool | None=None, sufficient_detail_to_cover_code_requirements: bool | None=None, work_performed_per_specifications: bool | None=None) -> tuple[Finding, ...]:
    """Review construction specifications and their implementation under PL-3.7.4."""
    findings = []
    for field, value in (('specifications_cover_all_phases', specifications_cover_all_phases), ('sufficient_detail_to_cover_code_requirements', sufficient_detail_to_cover_code_requirements), ('work_performed_per_specifications', work_performed_per_specifications)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-3.7.4', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 156))
    return tuple(findings)
