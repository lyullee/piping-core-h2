"""Select the printed GR-3.5-1 minimum preheat temperature."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from operator import ge, gt, le, lt
from typing import Protocol
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
from .pl25_thermal import _exact
from .provenance import SourceSnapshot, ProvenanceIdentity

class PreheatSource(Protocol):

    def preheat_temperatures(self) -> list[dict]:
        ...

@owned_record
@dataclass(frozen=True)
class PreheatBasis(ProvenanceIdentity):
    minimum_preheat: int
    temperature_unit: str
    table_evidence: tuple[dict, ...]

    def __post_init__(self):
        object.__setattr__(self, 'table_evidence', tuple((SourceSnapshot(row) for row in self.table_evidence)))

def _matches(value, criterion):
    if isinstance(criterion, dict):
        operator = criterion['operator']
        if operator == 'any':
            return True
        return {'lt': lt, 'ge': ge, 'le': le, 'gt': gt}[operator](value, Fraction(criterion['limit']))
    if criterion == 'All':
        return True
    bound = Fraction(criterion[_piping_reference_rc3('rc3:b3112.gr35_preheat:39:31'):])
    return {'<': value < bound, '≥': value >= bound, '≤': value <= bound, '>': value > bound}[criterion[0]]

def select_preheat(source: PreheatSource, *, material_group: str, thickness, tensile_strength, unit_system: str) -> PreheatBasis:
    """See the public API and extraction documentation."""
    if type(unit_system) is not str or unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    if type(material_group) is not str or not material_group.strip():
        raise ValueError('material_group requires native nonempty text')
    if any((isinstance(value, Enum) for value in (thickness, tensile_strength))):
        raise ValueError('Preheat selection dimensions require native exact numbers')
    thickness = _dimension(thickness, _piping_reference_rc3('rc3:b3112.gr35_preheat:55:38'))
    strength = _dimension(tensile_strength, _piping_reference_rc3('rc3:b3112.gr35_preheat:56:44'))
    thickness_key, strength_key, temperature_key, unit = ('thickness_mm', 'minimum_tensile_strength_mpa', 'minimum_preheat_c', 'C') if unit_system == 'SI' else ('thickness_in', 'minimum_tensile_strength_ksi', 'minimum_preheat_f', 'F')
    group = material_group.strip().upper()
    rows = []
    for row in source.preheat_temperatures():
        if group not in {label.upper() for label in row['material_groups']}:
            continue
        criteria = row.get('criteria', {}).get(unit_system)
        thickness_condition = criteria['thickness'] if criteria else row[thickness_key]
        strength_condition = criteria['tensile_strength'] if criteria else row[strength_key]
        if _matches(thickness, thickness_condition) and _matches(strength, strength_condition):
            rows.append(row)
    if not rows:
        raise ValueError(f'No GR-3.5-1 row for material group {material_group!r} and supplied conditions')
    return PreheatBasis(max((row[temperature_key] for row in rows)), unit, tuple(rows))

def review_preheat_temperatures(basis: PreheatBasis, **evidence) -> tuple[Finding, ...]:
    """Return the preheat temperature findings."""
    return evaluate_preheat_temperatures(basis, **evidence)['findings']

def evaluate_preheat_temperatures(basis: PreheatBasis, *, wps_minimum_preheat=None, wps_maximum_interpass=None, observed_before_welding=None, observed_minimum_during_welding=None, observed_maximum_interpass=None, preheat_specified_by_engineering_design=None, preheat_demonstrated_by_procedure_qualification=None, preheat_binding=None) -> dict:
    """Compare one WPS/process/window; unbound positive evidence stays unknown."""
    from .preheat_binding import bind_temperatures, temperature
    values, assessment = bind_temperatures(basis, dict(wps_minimum_preheat=wps_minimum_preheat, wps_maximum_interpass=wps_maximum_interpass, observed_before_welding=observed_before_welding, observed_minimum_during_welding=observed_minimum_during_welding, observed_maximum_interpass=observed_maximum_interpass), preheat_binding)
    unit = basis.temperature_unit
    wps_min = temperature(values['wps_minimum_preheat'], unit)
    wps_max = temperature(values['wps_maximum_interpass'], unit)
    table_min = temperature(basis.minimum_preheat, unit)
    if table_min is None:
        raise ValueError('A selected preheat basis requires its printed temperature')
    nonferrous = any(('nonferrous' in row['material_groups'] for row in basis.table_evidence))
    minimum = wps_min if nonferrous else max(table_min, wps_min) if wps_min is not None else table_min

    def minimum_check(observed, phase):
        if observed is None:
            return None
        value = temperature(observed, unit)
        if minimum is not None and value < minimum:
            return False
        return True if wps_min is not None and assessment is not None and assessment['phase_coverage'][phase]['complete'] else None
    interpass = temperature(values['observed_maximum_interpass'], unit)
    before = temperature(values['observed_before_welding'], unit)
    during = temperature(values['observed_minimum_during_welding'], unit)
    if basis.temperature_unit not in {'C', 'F'}:
        raise ValueError('Preheat temperature basis must declare C or F')
    absolute_zero = Fraction(-_piping_reference_rc3('rc3:b3112.gr35_preheat:113:28'), _piping_reference_rc3('rc3:b3112.gr35_preheat:113:34')) if basis.temperature_unit == 'C' else Fraction(-_piping_reference_rc3('rc3:b3112.gr35_preheat:113:85'), _piping_reference_rc3('rc3:b3112.gr35_preheat:113:91'))
    if any((value is not None and value < absolute_zero for value in (minimum, wps_min, wps_max, interpass, before, during))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.gr35_preheat:115:25'))
    if minimum is not None and wps_max is not None and (minimum > wps_max):
        raise ValueError('Minimum preheat exceeds maximum interpass temperature')
    if during is not None and interpass is not None and (during > interpass):
        raise ValueError('Observed minimum during welding exceeds observed maximum interpass temperature')
    design_evidence = {'preheat_specified_by_engineering_design': preheat_specified_by_engineering_design, 'preheat_demonstrated_by_procedure_qualification': preheat_demonstrated_by_procedure_qualification}
    for field, value in design_evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    checks = [('wps_minimum_preheat_documented', 'GR-3.5-1 Note (4)' if nonferrous else 'GR-3.5-1 Note (3)', True if wps_min is not None and assessment is not None else None), ('preheat_before_welding', 'GR-3.5(c)(1)', minimum_check(before, 'before_welding')), ('preheat_maintained_during_welding', 'GR-3.5(e)', minimum_check(during, 'during_welding')), ('maximum_interpass_temperature', 'GR-3.5-1 Note (4)' if nonferrous else 'GR-3.5-1 Note (3)', None if wps_max is None or interpass is None else False if interpass > wps_max else True if assessment is not None and assessment['phase_coverage']['interpass']['complete'] else None)]
    checks.extend(((field, 'GR-3.5', value) for field, value in design_evidence.items()))
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(name, clause, status[met], 61 if clause.startswith('GR-3.5-1') else 60) for name, clause, met in checks))
    return {'findings': findings, 'preheat_temperature_review': {'minimum_preheat': minimum, 'observed_before_welding': before, 'observed_minimum_during_welding': during, 'unit': basis.temperature_unit}, **({'preheat_assessment': assessment} if assessment is not None else {})}

def review_preheat_work_practice(**evidence) -> tuple[Finding, ...]:
    """Return findings for preheat work practice."""
    return evaluate_preheat_work_practice(**evidence)['findings']

def evaluate_preheat_work_practice(*, unit_system, extension_beyond_first_edge=None, extension_beyond_second_edge=None, welding_interrupted=None, cooling_control_or_protection_used=None, wps_minimum_preheat=None, temperature_before_restart=None, preheat_binding=None) -> dict:
    """See the public API and extraction documentation."""
    if unit_system not in ('SI', 'US'):
        raise ValueError('unit_system must be SI or US')
    from .preheat_binding import bind_restart, temperature
    values, assessment = bind_restart(unit_system, dict(wps_minimum_preheat=wps_minimum_preheat, temperature_before_restart=temperature_before_restart, welding_interrupted=welding_interrupted), preheat_binding)
    wps_minimum_preheat = values['wps_minimum_preheat']
    temperature_before_restart = values['temperature_before_restart']
    welding_interrupted = values['welding_interrupted']
    unit = 'C' if unit_system == 'SI' else 'F'
    restart_minimum = temperature(wps_minimum_preheat, unit)
    restart_measured = temperature(temperature_before_restart, unit)
    for name, value in (('welding_interrupted', welding_interrupted), ('cooling_control_or_protection_used', cooling_control_or_protection_used)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    zone_limit = 25 if unit_system == 'SI' else 1
    findings = []
    zone = {'minimum_extension_each_edge': zone_limit, 'unit': 'mm' if unit_system == 'SI' else 'in'}
    for edge, distance in (('first_edge', extension_beyond_first_edge), ('second_edge', extension_beyond_second_edge)):
        name = f'preheat_zone_{edge}'
        measured = None if distance is None else _dimension(distance, name, allow_zero=True)
        zone[f'extension_beyond_{edge}'] = measured
        meets = None if measured is None else measured >= zone_limit
        findings.append(Finding(name, 'GR-3.5(d)', status[meets], 60))
    cooling_status = restart_status = 'needs_evidence'
    restart_temperatures = None
    if welding_interrupted is False:
        cooling_status = restart_status = 'not_applicable'
    elif welding_interrupted is True:
        cooling_status = status[cooling_control_or_protection_used]
        restart_temperatures = {'wps_minimum_preheat': restart_minimum, 'temperature_before_restart': restart_measured, 'unit': 'C' if unit_system == 'SI' else 'F'}
        if wps_minimum_preheat is not None and temperature_before_restart is not None:
            restart_status = 'not_met' if restart_measured < restart_minimum else 'met' if assessment is not None and assessment['phase_coverage']['before_restart']['complete'] else 'needs_evidence'
    findings.extend((Finding('controlled_cooling_or_protection', 'GR-3.5(f)(2)', cooling_status, _piping_reference_rc3('rc3:b3112.gr35_preheat:201:84')), Finding('wps_preheat_before_restart', 'GR-3.5(f)(2)', restart_status, _piping_reference_rc3('rc3:b3112.gr35_preheat:202:78'))))
    return {'findings': tuple(findings), 'preheat_zone': zone, **({'restart_temperatures': restart_temperatures} if restart_temperatures is not None else {}), **({'preheat_assessment': assessment} if assessment is not None else {})}

def review_temperature_verification(*, suitable_temperature_check=None, capacitor_discharge_attachment_used=None, attachment_wps_qualified=None, attachment_performance_qualified=None, removal_vt_completed=None, removal_pt_completed=None, removal_mt_completed=None) -> tuple[Finding, ...]:
    """Review GR-3.5(c) evidence for temperature checks and temporary attachments."""
    evidence = {'suitable_temperature_check': suitable_temperature_check, 'capacitor_discharge_attachment_used': capacitor_discharge_attachment_used, 'attachment_wps_qualified': attachment_wps_qualified, 'attachment_performance_qualified': attachment_performance_qualified, 'removal_vt_completed': removal_vt_completed, 'removal_pt_completed': removal_pt_completed, 'removal_mt_completed': removal_mt_completed}
    for name, value in evidence.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    surface_methods = (removal_pt_completed, removal_mt_completed)
    surface_exam = True if True in surface_methods else None if None in surface_methods else False
    findings = [Finding('suitable_temperature_check', 'GR-3.5(c)(1)', status[suitable_temperature_check], _piping_reference_rc3('rc3:b3112.gr35_preheat:230:106'))]
    for name, value in (('attachment_wps_qualified', attachment_wps_qualified), ('attachment_performance_qualified', attachment_performance_qualified), ('removal_vt_completed', removal_vt_completed), ('removal_pt_or_mt_completed', surface_exam)):
        if capacitor_discharge_attachment_used is False:
            outcome = 'not_applicable'
        else:
            outcome = status[value if capacitor_discharge_attachment_used else None]
        findings.append(Finding(name, 'GR-3.5(c)(2)', outcome, 60))
    return tuple(findings)

def review_preheat_materials(first: PreheatBasis | None, second: PreheatBasis | None, *, first_unlisted_wps_pqr_supported=None, second_unlisted_wps_pqr_supported=None, specified_minimum_preheat=None) -> tuple[Finding, ...]:
    """Review two weld materials. None denotes a material confirmed unlisted."""
    if first is not None and second is not None and (first.temperature_unit != second.temperature_unit):
        raise ValueError('Both table bases must use the same temperature unit')
    specified = None if specified_minimum_preheat is None else _exact(specified_minimum_preheat)
    findings = []
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    for side, basis, supported in (('first', first, first_unlisted_wps_pqr_supported), ('second', second, second_unlisted_wps_pqr_supported)):
        if supported is not None and type(supported) is not bool:
            raise ValueError('WPS/PQR support must be bool or None')
        if basis is None:
            findings.append(Finding(f'{side}_unlisted_material_wps_pqr', 'GR-3.5(b)', statuses[supported], 60))
    if first is not None and second is not None and (first.minimum_preheat != second.minimum_preheat):
        status = 'needs_evidence' if specified is None else 'met' if specified >= max(first.minimum_preheat, second.minimum_preheat) else 'recommendation_not_met'
        findings.append(Finding('higher_table_preheat_recommended', 'GR-3.5(f)(1)', status, 60))
    return tuple(findings)
