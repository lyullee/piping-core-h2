"""MAOP ceilings and overpressure protection under PL-3.13.1–4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class MaopLimit:
    limit: Fraction
    governing_bases: tuple[str, ...]
    clause: str
    pdf_page: int = _piping_reference_rc3('rc3:b3112.pl313_pressure_control:19:20')
    weakest_element_design_pressure: Fraction | None = None
    safe_pressure_from_history: Fraction | None = None
    postconstruction_test_pressure_limit: Fraction | None = None

def calculate_maop(*, kind: str, weakest_element_design_pressure, safe_pressure_from_history, postconstruction_test_pressure=None) -> MaopLimit:
    """Calculate the PL-3.13 ceiling using pressures on a common basis."""
    if type(kind) is not str or kind not in ('pipeline_or_main', 'high_pressure_distribution_system'):
        raise ValueError('Select a supported system kind')
    if postconstruction_test_pressure is not None:
        postconstruction_test_pressure = _dimension(postconstruction_test_pressure, 'postconstruction test pressure')
    limits = {'weakest_element_design_pressure': _dimension(weakest_element_design_pressure, _piping_reference_rc3('rc3:b3112.pl313_pressure_control:33:87')), 'safe_pressure_from_history': _dimension(safe_pressure_from_history, 'safe historical pressure')}
    clause = 'PL-3.13.4'
    if kind == 'pipeline_or_main':
        limits['postconstruction_test_pressure_divided_by_1_4'] = _dimension(postconstruction_test_pressure, 'postconstruction test pressure') * Fraction(_piping_reference_rc3('rc3:b3112.pl313_pressure_control:39:100'), _piping_reference_rc3('rc3:b3112.pl313_pressure_control:39:103'))
        clause = 'PL-3.13.2(b)'
    limit = min(limits.values())
    return MaopLimit(limit, tuple((key for key, value in limits.items() if value == limit)), clause, weakest_element_design_pressure=limits['weakest_element_design_pressure'], safe_pressure_from_history=limits['safe_pressure_from_history'], postconstruction_test_pressure_limit=limits.get('postconstruction_test_pressure_divided_by_1_4'))

def _finding(field, clause, value, *, recommendation=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{field} must be bool or None')
    return Finding(field, clause, {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value], 160)

def pressure_control_setpoint_margin(*, maop, device_setpoint) -> Fraction:
    """Return MAOP minus the device setpoint in common pressure units."""
    return _dimension(maop, 'MAOP') - _dimension(device_setpoint, 'device setpoint', allow_zero=True)

def review_basic_protection(*, maop, connected_source_can_exceed_maop: bool | None=None, suitable_relief_or_limiting_device_installed: bool | None=None, pipeline_pressure_control_device_used: bool | None=None, device_setpoint=None) -> tuple[Finding, ...]:
    """Review protection when a connected source could overpressure the facility."""
    maximum = _dimension(maop, 'MAOP')
    for value in (connected_source_can_exceed_maop, suitable_relief_or_limiting_device_installed, pipeline_pressure_control_device_used):
        if value is not None and type(value) is not bool:
            raise ValueError('Applicability evidence must be bool or None')
    setpoint = None if device_setpoint is None else _dimension(device_setpoint, 'device setpoint', allow_zero=True)
    clause = 'PL-3.13.1'
    findings = []
    if connected_source_can_exceed_maop is not False:
        findings.append(_finding('suitable_relief_or_limiting_device_installed', clause, suitable_relief_or_limiting_device_installed if connected_source_can_exceed_maop else None))
    if pipeline_pressure_control_device_used is not False:
        setpoint_ok = None if setpoint is None or pipeline_pressure_control_device_used is None else pressure_control_setpoint_margin(maop=maximum, device_setpoint=setpoint) >= 0
        findings.append(_finding('pipeline_pressure_control_setpoint_at_most_maop', clause, setpoint_ok))
    return tuple(findings)

def review_bottle_tight_device(*, device_type: str, device_evidence_met: bool | None=None) -> Finding:
    """See the public API and extraction documentation."""
    rules = _piping_reference('b3112.pl313_pressure_control:90:12')
    if type(device_type) is not str or device_type not in rules:
        raise ValueError('Select a listed bottle-tight protective device')
    paragraph, field = rules[device_type]
    return _finding(field, f'PL-3.13.2(a)({paragraph})', device_evidence_met)

def review_high_pressure_distribution(*, maop, source_pressure=None, primary_regulator_adequate: bool | None=None, additional_overpressure_method_suitable: bool | None=None, protective_device_type: str | None=None, device_arrangement_or_conformance_met: bool | None=None, device_setpoint=None, remains_closed_until_manual_reset: bool | None=None, interruption_to_many_customers_avoided: bool | None=None) -> tuple[Finding, ...]:
    """See the public API and extraction documentation."""
    maximum = _dimension(maop, 'MAOP')
    supplied = None if source_pressure is None else _dimension(source_pressure, 'source pressure')
    setpoint = None if device_setpoint is None else _dimension(device_setpoint, 'device setpoint', allow_zero=True)
    for value in (primary_regulator_adequate, additional_overpressure_method_suitable, device_arrangement_or_conformance_met, remains_closed_until_manual_reset, interruption_to_many_customers_avoided):
        if value is not None and type(value) is not bool:
            raise ValueError('Distribution protection evidence must be bool or None')
    if protective_device_type is not None and type(protective_device_type) is not str:
        raise ValueError('Protective device type must be a native string')
    findings = []
    if supplied is None or supplied > maximum:
        findings.append(_finding('primary_regulator_capacity_and_service_design', 'PL-3.13.3(a)', primary_regulator_adequate if supplied is not None else None))
    findings.append(_finding('additional_overpressure_method_suitable', 'PL-3.13.3(b)', additional_overpressure_method_suitable))
    if protective_device_type is None:
        return tuple(findings)
    rules = _piping_reference('b3112.pl313_pressure_control:128:12')
    if protective_device_type not in rules:
        raise ValueError('Select a listed device or omit the type for another suitable method')
    number = rules[protective_device_type]
    clause = f'PL-3.13.3(b)({number})'
    findings.append(_finding('device_arrangement_or_conformance_met', clause, device_arrangement_or_conformance_met))
    if number in _piping_reference('b3112.pl313_pressure_control:137:17'):
        findings.append(_finding('device_setpoint_at_most_maop', clause, None if setpoint is None else setpoint <= maximum))
    if number == 5:
        findings.extend((_finding('remains_closed_until_manual_reset', clause, remains_closed_until_manual_reset), _finding('interruption_to_many_customers_avoided', clause, interruption_to_many_customers_avoided, recommendation=True)))
    return tuple(findings)
