"""Post-construction pipeline testing under PL-3.10."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass, fields
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

def _check(field, clause, value, page=158, *, recommended=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, f'PL-3.10.{clause}', {True: 'met', False: 'recommendation_not_met' if recommended else 'not_met', None: 'needs_evidence'}[value], page)

def minimum_strength_test_pressure(maop) -> Fraction:
    """See the public API and extraction documentation."""
    return Fraction(_piping_reference_rc3('rc3:b3112.pl310_construction_tests:21:20'), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:21:23')) * _dimension(maop, 'MAOP')
PNEUMATIC_HOOP_STRESS_LIMITS = {_piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:32'): Fraction(_piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:44'), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:47')), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:51'): Fraction(_piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:63'), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:24:66'))}

def pneumatic_maximum_operating_pressure(test_pressure) -> Fraction:
    """See the public API and extraction documentation."""
    return Fraction(_piping_reference_rc3('rc3:b3112.pl310_construction_tests:29:20'), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:29:23')) * _dimension(test_pressure, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:29:54'))

def review_strength_test(*, maop, test_pressure=None, hold_hours=None, medium=None, location_class=None, test_hoop_stress=None, smys=None, new_pipe=None, joint_factor=None, future_location_class_change_considered=None) -> tuple[Finding, ...]:
    """Review pipeline strength-test records with consistent pressure and stress units."""
    minimum_pressure = minimum_strength_test_pressure(maop)
    operating = minimum_pressure * Fraction(_piping_reference_rc3('rc3:b3112.pl310_construction_tests:39:44'), _piping_reference_rc3('rc3:b3112.pl310_construction_tests:39:47'))
    pressure = None if test_pressure is None else _dimension(test_pressure, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:40:76'))
    duration = None if hold_hours is None else _dimension(hold_hours, 'hold hours', allow_zero=True)
    hoop = None if test_hoop_stress is None else _dimension(test_hoop_stress, 'test hoop stress', allow_zero=True)
    strength = None if smys is None else _dimension(smys, 'SMYS')
    factor = None if joint_factor is None else _dimension(joint_factor, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:44:72'))
    if new_pipe is not None and type(new_pipe) is not bool:
        raise ValueError('new_pipe must be bool or None')
    if medium is not None and (type(medium) is not str or medium not in ('water', 'air', 'inert_gas', 'other')):
        raise ValueError('Unknown test medium')
    if location_class is not None and (type(location_class) is not int or not 1 <= location_class <= 4):
        raise ValueError('location_class must be 1 through 4')
    findings = [_check('test_pressure_at_least_150_percent_maop', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:52:58'), None if pressure is None else pressure >= minimum_pressure), _check('held_at_least_two_hours', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:53:42'), None if duration is None else duration >= _piping_reference_rc3('rc3:b3112.pl310_construction_tests:53:89')), _check('preferred_water_medium', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:54:41'), None if medium is None else medium == 'water', recommended=True), _check('future_location_class_change_considered', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:55:58'), future_location_class_change_considered, recommended=True)]
    if medium in ('air', 'inert_gas'):
        if location_class is None:
            findings.append(_check('location_class_established', '5', None))
        elif location_class >= 3:
            cap = PNEUMATIC_HOOP_STRESS_LIMITS[location_class]
            findings.extend((_check('test_hoop_stress_below_class_limit', '5(a)', None if hoop is None or strength is None else hoop < cap * strength), _check('maop_at_most_80_percent_of_field_test_pressure', '5(b)', None if pressure is None else operating <= pneumatic_maximum_operating_pressure(pressure)), _check('new_pipe', '5(c)', new_pipe), _check('longitudinal_joint_factor_equals_one', '5(c)', None if factor is None else factor == _piping_reference_rc3('rc3:b3112.pl310_construction_tests:68:109'))))
    return tuple(findings)

def review_postconstruction_scope(*, kind: str, tested_after_construction=None, pretested=None, welded_tie_in=None, circumferential_welds_examined_per_pl3192=None) -> tuple[Finding, ...]:
    """Review one section, fabricated assembly or tie-in under PL-3.10.1."""
    if type(kind) is not str or kind not in ('pipeline', 'fabricated_assembly', 'tie_in_section', 'tie_in_connection'):
        raise ValueError('Unknown construction test scope')
    for value in (tested_after_construction, pretested, welded_tie_in, circumferential_welds_examined_per_pl3192):
        if value is not None and type(value) is not bool:
            raise ValueError('Scope evidence must be bool or None')
    if kind == 'tie_in_connection':
        if tested_after_construction is True or welded_tie_in is False:
            return (Finding('tie_in_weld_examination', 'PL-3.10.1', 'not_applicable', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:85:86')),)
        examined = circumferential_welds_examined_per_pl3192
        if examined is not True and (tested_after_construction is None or welded_tie_in is None):
            examined = None
        return (_check('circumferential_welds_examined_per_pl3192', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:89:68'), examined),)
    if kind != 'pipeline':
        alternatives = (tested_after_construction, pretested)
        tested_after_construction = True if True in alternatives else None if None in alternatives else False
    return (_check('applicable_pressure_test_documented', _piping_reference_rc3('rc3:b3112.pl310_construction_tests:93:58'), tested_after_construction),)

@owned_record
@dataclass(frozen=True)
class LeakTestEvidence:
    tested_after_construction_before_operation: bool | None = None
    procedure_capable_of_disclosing_all_leaks: bool | None = None
    volume_and_location_considered: bool | None = None
    leak_detected: bool | None = None
    leaks_located_and_eliminated: bool | None = None
    air_or_gas_strength_test_at_least_20_percent_smys: bool | None = None
    entire_line_detector_exam_at_approximately_20_percent_smys: bool | None = None
    employee_and_public_safety_addressed: bool | None = None
    air_or_inert_gas_test_raised_from_50_percent_smys: bool | None = None
    non_test_personnel_excluded_for_required_period: bool | None = None

def review_leak_test(evidence: LeakTestEvidence, *, leak_test_pressure_psi=None, pressure_at_20_percent_smys_psi=None, leak_test_minutes=None) -> tuple[Finding, ...]:
    """Review leak detection, resolution and the gas/air strength-test prerequisites."""
    for field in fields(evidence):
        value = getattr(evidence, field.name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field.name} must be bool or None')
    pressure = None if leak_test_pressure_psi is None else _dimension(leak_test_pressure_psi, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:120:94'))
    upper = None if pressure_at_20_percent_smys_psi is None else _dimension(pressure_at_20_percent_smys_psi, 'pressure at 20% SMYS')
    minutes = None if leak_test_minutes is None else _dimension(leak_test_minutes, 'leak test minutes', allow_zero=True)
    findings = [_check('tested_after_construction_before_operation', '7(a)', evidence.tested_after_construction_before_operation), _check('procedure_capable_of_disclosing_all_leaks', '7(b)', evidence.procedure_capable_of_disclosing_all_leaks), _check('volume_and_location_considered', '7(b)', evidence.volume_and_location_considered), _check('employee_and_public_safety_addressed', '7(d)', evidence.employee_and_public_safety_addressed, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:127:110'))]
    if evidence.leak_detected is not False:
        findings.append(_check('leaks_located_and_eliminated', '7(a)', evidence.leaks_located_and_eliminated if evidence.leak_detected else None))
    if evidence.air_or_gas_strength_test_at_least_20_percent_smys is not False:
        checks = (None if pressure is None else pressure >= _piping_reference_rc3('rc3:b3112.pl310_construction_tests:133:60'), None if upper is None or pressure is None else pressure <= upper, None if minutes is None else minutes >= _piping_reference_rc3('rc3:b3112.pl310_construction_tests:135:58'))
        timed = False if False in checks else None if None in checks else True
        routes = (timed, evidence.entire_line_detector_exam_at_approximately_20_percent_smys)
        met = True if True in routes else None if None in routes else False
        findings.append(_check('timed_leak_test_or_detector_exam_met', '7(c)', met if evidence.air_or_gas_strength_test_at_least_20_percent_smys else None, 159))
    if evidence.air_or_inert_gas_test_raised_from_50_percent_smys is not False:
        findings.append(_check('non_test_personnel_excluded_for_required_period', '7(d)', evidence.non_test_personnel_excluded_for_required_period if evidence.air_or_inert_gas_test_raised_from_50_percent_smys else None, 159))
    return tuple(findings)

def review_test_records(*, maop_procedures_and_data_retained_for_useful_life=None) -> Finding:
    return _check('maop_procedures_and_data_retained_for_useful_life', '6', maop_procedures_and_data_retained_for_useful_life)

@owned_record
@dataclass(frozen=True)
class CrossingTestRecord:
    method: str | None = None
    pressure: int | Fraction | None = None

def review_crossing_test_exception(*, same_method_and_pressure_as_pipe_on_both_sides=None, crossing: CrossingTestRecord | None=None, side_a: CrossingTestRecord | None=None, side_b: CrossingTestRecord | None=None) -> Finding:
    """See the public API and extraction documentation."""
    records = (crossing, side_a, side_b)
    if any((record is not None and (not isinstance(record, CrossingTestRecord)) for record in records)):
        raise ValueError('Crossing comparisons require native CrossingTestRecord values')
    if any((record is not None for record in records)):
        if same_method_and_pressure_as_pipe_on_both_sides is not None:
            raise ValueError('Supply either a comparison result or the three test records')
        methods = set()
        pressures = set()
        for record in records:
            if record is None:
                continue
            if record.method is not None:
                if type(record.method) is not str or not record.method.strip():
                    raise ValueError('Test method must be a nonempty string')
                methods.add(record.method.strip().casefold())
            if record.pressure is not None:
                pressures.add(_dimension(record.pressure, _piping_reference_rc3('rc3:b3112.pl310_construction_tests:183:58')))
        if len(methods) > 1 or len(pressures) > 1:
            same_method_and_pressure_as_pipe_on_both_sides = False
        elif all((record is not None and record.method is not None and (record.pressure is not None) for record in records)):
            same_method_and_pressure_as_pipe_on_both_sides = True
    return _check('same_method_and_pressure_as_pipe_on_both_sides', '4', same_method_and_pressure_as_pipe_on_both_sides)
