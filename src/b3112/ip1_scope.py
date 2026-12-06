"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from enum import Enum
from .ip34_design_evidence import Finding
from .pl1_scope import _measurement

@owned_record
@dataclass(frozen=True)
class ElementServiceLimits:
    element_id: str
    minimum_temperature: object
    maximum_temperature: object
    maximum_pressure: object

def intersect_element_service_limits(elements):
    """See the public API and extraction documentation."""
    bounds = {}
    for element in _validated_elements(elements):
        key = element.element_id
        if not isinstance(key, str) or not key.strip() or key in bounds:
            raise ValueError('Supply unique nonempty element IDs')
        lower = _scope_measurement(element.minimum_temperature, _piping_reference_rc3('rc3:b3112.ip1_scope:33:64'))
        upper = _scope_measurement(element.maximum_temperature, _piping_reference_rc3('rc3:b3112.ip1_scope:34:64'))
        pressure = _scope_measurement(element.maximum_pressure, _piping_reference_rc3('rc3:b3112.ip1_scope:35:64'))
        if None in (lower, upper, pressure) or lower > upper:
            raise ValueError('Each element requires a valid temperature interval and pressure limit')
        bounds[key] = (lower, upper, pressure)
    if not bounds:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip1_scope:40:25'))
    lower = max((row[0] for row in bounds.values()))
    upper = min((row[1] for row in bounds.values()))
    pressure = min((row[2] for row in bounds.values()))
    return {'minimum_temperature': lower, 'maximum_temperature': upper, 'maximum_pressure': pressure, 'status': 'nonempty_intersection' if lower <= upper else 'no_common_temperature_range', 'controlling_elements': {field: tuple((key for key, row in bounds.items() if row[index] == value)) for index, (field, value) in enumerate((('minimum_temperature', lower), ('maximum_temperature', upper), ('maximum_pressure', pressure)))}}

@owned_record
@dataclass(frozen=True)
class IndustrialScopeReview:
    applicable: bool | None
    exceeds_class_2500_rating: bool | None
    referred_provisions: tuple[str, ...]
    findings: tuple[Finding, ...]

def review_industrial_scope(*, industrial_hydrogen_piping_or_equipment_connection_joint=None, excluded_equipment_or_heater_internal_component=None, elevated_temperature_service=None, owner_designated_high_pressure_service=None, design_pressure=None, class_2500_rating=None) -> IndustrialScopeReview:
    """See the public API and extraction documentation."""
    flags = {'industrial_hydrogen_piping_or_equipment_connection_joint': industrial_hydrogen_piping_or_equipment_connection_joint, 'excluded_equipment_or_heater_internal_component': excluded_equipment_or_heater_internal_component, 'elevated_temperature_service': elevated_temperature_service, 'owner_designated_high_pressure_service': owner_designated_high_pressure_service}
    for field, value in flags.items():
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
    pressure = _scope_measurement(design_pressure, _piping_reference_rc3('rc3:b3112.ip1_scope:80:51'), 0)
    rating = _scope_measurement(class_2500_rating, 'Class 2500 pressure rating', 0)
    if rating == 0:
        raise ValueError('Class 2500 pressure rating must be positive')
    exceeds = None if pressure is None or rating is None else pressure > rating
    checks = (('industrial_hydrogen_piping_or_equipment_connection_joint', 'IP-1.1.1', industrial_hydrogen_piping_or_equipment_connection_joint), ('outside_equipment_exclusion', 'IP-1.1.2(a)', _negate(excluded_equipment_or_heater_internal_component)), ('outside_elevated_temperature_exclusion', 'IP-1.1.2(b)', _negate(elevated_temperature_service)), ('outside_owner_designated_high_pressure_service', 'IP-1.1.2(c)', _negate(owner_designated_high_pressure_service)))
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = tuple((Finding(field, clause, statuses[value], 88) for field, clause, value in checks))
    values = tuple((value for _, _, value in checks))
    applicable = False if False in values else None if None in values else True
    references = []
    if elevated_temperature_service is True:
        references.append(_piping_reference_rc3('rc3:b3112.ip1_scope:97:26'))
    if owner_designated_high_pressure_service is True:
        references.append(_piping_reference_rc3('rc3:b3112.ip1_scope:99:26'))
    return IndustrialScopeReview(applicable, exceeds, tuple(references), findings)

def _negate(value):
    return None if value is None else not value
_RESPONSIBILITIES = _piping_reference('b3112.ip1_scope:105:20')

def review_industrial_responsibilities(*, role, evidence=None) -> tuple[Finding, ...]:
    """Review the GR-1.2 responsibilities referenced for one Part IP role."""
    if role not in _RESPONSIBILITIES:
        raise ValueError('Unknown IP-1.2 role')
    paragraph, fields = _RESPONSIBILITIES[role]
    evidence = {} if evidence is None else evidence
    unknown = evidence.keys() - set(fields)
    if unknown:
        raise ValueError(f"{_piping_reference_rc3('rc3:b3112.ip1_scope:118:27:f0')}{sorted(unknown)}")
    findings = []
    statuses = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    for field in fields:
        value = evidence.get(field)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, f'GR-1.2.{paragraph}', statuses[value], 17))
    return tuple(findings)

def _scope_measurement(value, field, minimum=None, maximum=None):
    if isinstance(value, Enum):
        raise ValueError(f'{field} cannot be an Enum domain')
    return _measurement(value, field, minimum, maximum)

def _validated_elements(elements):
    try:
        iterator = iter(elements)
    except TypeError as exc:
        raise ValueError('Provide an iterable of native ElementServiceLimits') from exc
    while True:
        try:
            element = next(iterator)
        except StopIteration:
            return
        if type(element) is not ElementServiceLimits or isinstance(element.element_id, Enum):
            raise ValueError('Provide native ElementServiceLimits with string element IDs')
        yield element

def validate_stored_case(case):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    wrapper, payload = (case.get('wrapper'), case.get('result'))
    if wrapper == 'intersect_ip_element_service_limits':
        handler, clauses = (intersect_element_service_limits, ('IP-1.4',))
    elif wrapper == 'review_industrial_scope':
        handler, clauses = (review_industrial_scope, ('IP-1.1.1', 'IP-1.1.2'))
    else:
        marker = payload.get('review') if isinstance(payload, Mapping) else None
        if isinstance(marker, IndustrialScopeReview) or (isinstance(marker, Mapping) and set(marker) == {'minimum_temperature', 'maximum_temperature', 'maximum_pressure', 'status', 'controlling_elements'}):
            raise ValueError('Industrial scope/service-limit result is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') not in clauses or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored industrial scope has the wrong clause/input/result/provider roles')
    try:
        signature(handler).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored industrial-scope inputs do not match the callable') from exc
    expected = handler(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored industrial-scope/service-limit result contradicts declared inputs')
    sources = payload.get('source_lines')
    if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip1_scope:180:102') for line in sources)):
        raise ValueError('Stored industrial scope/service limits lack the correct source page')
    if wrapper == 'review_industrial_scope':
        rows = payload.get('high_pressure_rule_evidence')
        if not isinstance(rows, (tuple, list)) or len(rows) != 1 or (not isinstance(rows[0], Mapping)) or (rows[0].get('id') != '6fb4c5ce33a461df2cf190d1') or (rows[0].get('clause_id') != 'IP-1.1.2') or (not isinstance(rows[0].get('sources'), (tuple, list))) or (not any((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip1_scope:188:105')) for row in rows[0]['sources']))):
            raise ValueError('Stored industrial scope lacks its high-pressure rule identity/source')
