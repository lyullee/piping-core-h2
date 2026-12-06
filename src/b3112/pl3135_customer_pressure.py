"""Customer delivery pressure protection under PL-3.13.5."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension
SECONDARY_PRESSURE_LIMIT_PSI = 60
RECOMMENDED_OUTDOOR_RELIEF_INLET_LIMIT_PSI = 125

@owned_record
@dataclass(frozen=True)
class ServiceRegulator:
    reduces_to_appliance_pressure: bool | None = None
    single_port_and_manufacturer_orifice_limit_met: bool | None = None
    resilient_seat_meets_service_requirements: bool | None = None
    connection_nps: Fraction | None = None
    normal_regulation_accuracy_met: bool | None = None
    flowing_discharge_pressure: Fraction | None = None
    no_flow_discharge_pressure: Fraction | None = None
    self_contained_without_external_lines: bool | None = None

def _check(name, paragraph, value, *, recommendation=False):
    if value is not None and type(value) is not bool:
        raise ValueError(f'{name} must be bool or None')
    return Finding(name, 'PL-3.13.5' + paragraph, {True: 'met', False: 'recommendation_not_met' if recommendation else 'not_met', None: 'needs_evidence'}[value], 161)

def maximum_no_flow_discharge_pressure(flowing_discharge_pressure) -> Fraction:
    """Return the PL-3.13.5(a)(5) limit in the flowing pressure unit."""
    return Fraction(_piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:37:20'), _piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:37:23')) * _dimension(flowing_discharge_pressure, 'flowing pressure')

def review_service_regulator(evidence: ServiceRegulator) -> tuple[Finding, ...]:
    """Review (a)(1)–(6). Discharge pressures must use a common gauge unit."""
    if not isinstance(evidence, ServiceRegulator):
        raise ValueError('Expected ServiceRegulator evidence')
    connection = None if evidence.connection_nps is None else _dimension(evidence.connection_nps, 'connection NPS')
    flowing = None if evidence.flowing_discharge_pressure is None else _dimension(evidence.flowing_discharge_pressure, 'flowing pressure')
    no_flow = None if evidence.no_flow_discharge_pressure is None else _dimension(evidence.no_flow_discharge_pressure, 'no-flow pressure', allow_zero=True)
    return (_check('reduces_to_appliance_pressure', '(a)(1)', evidence.reduces_to_appliance_pressure), _check('single_port_and_manufacturer_orifice_limit_met', '(a)(2)', evidence.single_port_and_manufacturer_orifice_limit_met), _check('resilient_seat_meets_service_requirements', '(a)(3)', evidence.resilient_seat_meets_service_requirements), _check('connection_at_most_nps_2', '(a)(4)', None if connection is None else _dimension(connection, 'connection NPS') <= _piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:53:91')), _check('normal_regulation_accuracy_met', '(a)(5)', evidence.normal_regulation_accuracy_met), _check('no_flow_pressure_at_most_150_percent_of_flowing_pressure', '(a)(5)', None if flowing is None or no_flow is None else _dimension(no_flow, 'no-flow pressure', allow_zero=True) <= maximum_no_flow_discharge_pressure(flowing)), _check('self_contained_without_external_lines', '(a)(6)', evidence.self_contained_without_external_lines))

def review_customer_delivery(*, distribution_maop_psig, within_customer_pressure_and_demand_scope: bool | None=None, service_regulator: ServiceRegulator | None=None, gas_seriously_interferes: bool | None=None, additional_customer_protection_suitable: bool | None=None, method: str | None=None, safe_delivery_pressure_limited: bool | None=None, secondary_regulator_upstream: bool | None=None, secondary_setpoint_psi=None, interstage_device_adequate_and_correctly_located: bool | None=None, failure_inlet_limit_psi=None, interstage_device: str | None=None, shutoff_manually_reset: bool | None=None, monitor_and_service_regulator_installed: bool | None=None, relief_vented_outdoors_and_integral_or_downstream: bool | None=None, service_regulator_inlet_psi=None, manufacturer_safe_inlet_psi=None, low_pressure_protective_device_installation: str | None=None) -> tuple[Finding, ...]:
    """Review the selected delivery method; a different suitable method can be documented."""
    maop = _dimension(distribution_maop_psig, 'distribution MAOP')
    for value in (within_customer_pressure_and_demand_scope, gas_seriously_interferes, additional_customer_protection_suitable, safe_delivery_pressure_limited, secondary_regulator_upstream, interstage_device_adequate_and_correctly_located, shutoff_manually_reset, monitor_and_service_regulator_installed, relief_vented_outdoors_and_integral_or_downstream):
        if value is not None and type(value) is not bool:
            raise ValueError('Customer protection evidence must be bool or None')
    for value in (method, interstage_device, low_pressure_protective_device_installation):
        if value is not None and (type(value) is not str or not value.strip()):
            raise ValueError('Customer protection method and placement require native nonempty strings')
    for value, label, allow_zero in ((secondary_setpoint_psi, 'secondary setpoint', True), (failure_inlet_limit_psi, 'failure inlet limit', True), (service_regulator_inlet_psi, _piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:90:66'), False), (manufacturer_safe_inlet_psi, 'manufacturer rating', False)):
        if value is not None:
            _dimension(value, label, allow_zero=allow_zero)
    regulator = () if service_regulator is None else review_service_regulator(service_regulator)
    if within_customer_pressure_and_demand_scope is False:
        return (Finding('refer_to_high_pressure_distribution_review', 'PL-3.13.3', 'needs_evidence', _piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:96:101')),)
    if within_customer_pressure_and_demand_scope is None:
        return (_check('customer_pressure_and_demand_scope_established', '', None),)
    if maop <= 60:
        installation = low_pressure_protective_device_installation
        placement = () if installation is None else (_check('low_pressure_protective_device_placement_permitted', '(b)', installation in ('integral', 'separate')),)
        if additional_customer_protection_suitable is True:
            return (_check('additional_customer_protection_suitable', '(b)', True), *placement)
        if regulator and all((f.status == 'met' for f in regulator)) and (gas_seriously_interferes is False):
            return (*regulator, *placement)
        protection_required = gas_seriously_interferes is True or any((f.status == 'not_met' for f in regulator))
        return (_check('additional_customer_protection_suitable', '(b)', additional_customer_protection_suitable if protection_required else None), *placement)
    if low_pressure_protective_device_installation is not None:
        raise ValueError('This placement input applies only when distribution MAOP is at most 60 psig')
    findings = [_check('safe_delivery_pressure_limited', '(c)', safe_delivery_pressure_limited)]
    if method == 'secondary_regulator':
        if interstage_device not in (None, 'relief', 'automatic_shutoff'):
            raise ValueError('Invalid interstage device')
        clause = '(c)(1)'
        findings.extend(regulator or (_check('service_regulator_requirements_established', clause, None),))
        findings.extend((_check('secondary_regulator_upstream', clause, secondary_regulator_upstream), _check('secondary_setpoint_at_most_60_psi', clause, None if secondary_setpoint_psi is None else _dimension(secondary_setpoint_psi, 'secondary setpoint', allow_zero=True) <= SECONDARY_PRESSURE_LIMIT_PSI), _check('interstage_device_adequate_and_correctly_located', clause, interstage_device_adequate_and_correctly_located if interstage_device is not None else None), _check('failure_inlet_limit_at_most_60_psi', clause, None if failure_inlet_limit_psi is None else _dimension(failure_inlet_limit_psi, 'failure inlet limit', allow_zero=True) <= SECONDARY_PRESSURE_LIMIT_PSI)))
        if interstage_device == 'automatic_shutoff':
            findings.append(_check('shutoff_remains_closed_until_manual_reset', clause, shutoff_manually_reset))
    elif method == 'monitoring_regulator':
        findings.append(_check('monitor_and_service_regulator_installed', '(c)(2)', monitor_and_service_regulator_installed))
    elif method == 'outdoor_relief':
        clause = '(c)(3)'
        inlet = None if service_regulator_inlet_psi is None else _dimension(service_regulator_inlet_psi, _piping_reference_rc3('rc3:b3112.pl3135_customer_pressure:139:105'))
        rating = None if manufacturer_safe_inlet_psi is None else _dimension(manufacturer_safe_inlet_psi, 'manufacturer rating')
        findings.extend((_check('relief_vented_outdoors_and_integral_or_downstream', clause, relief_vented_outdoors_and_integral_or_downstream), _check('inlet_at_most_manufacturer_rating', clause, None if inlet is None or rating is None else inlet <= rating), _check('recommended_inlet_at_most_125_psi', clause, None if inlet is None else inlet <= RECOMMENDED_OUTDOOR_RELIEF_INLET_LIMIT_PSI, recommendation=True)))
    elif method == 'other':
        findings.append(_check('other_customer_protection_suitable', '(c)', additional_customer_protection_suitable))
    elif method is None:
        findings.append(_check('delivery_protection_method_established', '(c)', None))
    else:
        raise ValueError('Unknown delivery protection method')
    return tuple(findings)
