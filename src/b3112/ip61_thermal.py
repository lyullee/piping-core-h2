"""Thermal strain and displacement inputs for IP-6.1.4(a)–(c)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Context, Decimal, DecimalException, localcontext
from enum import Enum
from fractions import Fraction
from typing import Protocol
from .exact import decimal_exact
from .ip32_coefficient import TemperatureUnit

@owned_record
@dataclass(frozen=True)
class PropertyPoint:
    expansion_strain: Decimal
    elastic_modulus: Decimal
    source: str

class Properties(Protocol):

    def at(self, material: str, temperature: Decimal, unit: TemperatureUnit) -> PropertyPoint:
        ...

@owned_record
@dataclass(frozen=True)
class ThermalInputs:
    material: str
    length: Decimal
    minimum_temperature: Decimal
    maximum_temperature: Decimal
    installation_temperature: Decimal
    unit: TemperatureUnit
    poisson_ratio: Decimal = Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:36:37'))
    poisson_source: str = 'IP-6.1.4(c)'

@owned_record
@dataclass(frozen=True)
class ThermalResult:
    stress_range_displacement: Decimal
    low_reaction_displacement: Decimal
    high_reaction_displacement: Decimal
    reference_modulus: Decimal
    low_modulus: Decimal
    high_modulus: Decimal
    poisson_ratio: Decimal
    sources: tuple[tuple[str, Decimal, str], ...]
    clause: str = 'IP-6.1.4(a)–(c)'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip61_thermal:52:20')
    poisson_source: str = 'IP-6.1.4(c)'

def thermal_inputs(design: ThermalInputs, properties: Properties) -> ThermalResult:
    """See the public API and extraction documentation."""
    unit = _validate_design(design)
    if not callable(getattr(properties, 'at', None)):
        raise ValueError('Properties requires a callable at method')
    reference = Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:65:24') if unit is TemperatureUnit.CELSIUS else _piping_reference_rc3('rc3:b3112.ip61_thermal:65:67'))
    temperatures = {'minimum': design.minimum_temperature, 'maximum': design.maximum_temperature, 'installation': design.installation_temperature, 'reference': reference}
    points = {}
    for temp in dict.fromkeys(temperatures.values()):
        point = properties.at(design.material, temp, unit)
        _validate_point(point)
        points[temp] = PropertyPoint(point.expansion_strain, point.elastic_modulus, point.source)
    low, high = (points[design.minimum_temperature], points[design.maximum_temperature])
    installed = points[design.installation_temperature]
    trace = tuple(((name, temp, points[temp].source) for name, temp in temperatures.items()))
    return ThermalResult(_displacement(design.length, low.expansion_strain, high.expansion_strain), _displacement(design.length, installed.expansion_strain, low.expansion_strain), _displacement(design.length, installed.expansion_strain, high.expansion_strain), points[reference].elastic_modulus, low.elastic_modulus, high.elastic_modulus, design.poisson_ratio, trace, poisson_source=design.poisson_source)

def _text(value, name):
    if not isinstance(value, str) or isinstance(value, Enum) or (not value.strip()):
        raise ValueError(f'{name} requires nonempty text in its string role')

def _validate_design(design):
    if type(design) is not ThermalInputs:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_thermal:91:58'))
    unit = coerce_enum(TemperatureUnit, design.unit, field='unit')
    for value in (design.length, design.minimum_temperature, design.maximum_temperature, design.installation_temperature, design.poisson_ratio):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError('Use finite Decimal inputs')
    if design.length <= 0 or design.minimum_temperature > design.maximum_temperature:
        raise ValueError('Invalid length or temperature range')
    _text(design.material, 'material')
    _text(design.poisson_source, 'poisson_source')
    zero = Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:100:17')) if unit is TemperatureUnit.CELSIUS else Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:100:76'))
    if any((t < zero for t in (design.minimum_temperature, design.maximum_temperature, design.installation_temperature))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip61_thermal:102:25'))
    if not -1 < design.poisson_ratio < Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:103:47')):
        raise ValueError('Poisson ratio is outside the elastic interval')
    if design.poisson_ratio != Decimal(_piping_reference_rc3('rc3:b3112.ip61_thermal:105:39')) and design.poisson_source.strip() == 'IP-6.1.4(c)':
        raise ValueError('Provide the source for a nondefault Poisson ratio')
    return unit

def _validate_point(point):
    if type(point) is not PropertyPoint or not isinstance(point.expansion_strain, Decimal) or (not point.expansion_strain.is_finite()) or (not isinstance(point.elastic_modulus, Decimal)) or (not point.elastic_modulus.is_finite()) or (point.elastic_modulus <= 0):
        raise ValueError('Properties must return native PropertyPoint with finite strain and positive modulus')
    _text(point.source, 'property source')

def _displacement(length, start, end):
    exact = Fraction(length) * (Fraction(end) - Fraction(start))
    try:
        with localcontext(Context(prec=34)):
            old = length * (end - start)
        if old.is_finite() and Fraction(old) == exact:
            return old
    except DecimalException:
        pass
    return decimal_exact(exact)

def validate_context(design, properties, unit_basis):
    unit = _validate_design(design)
    if unit_basis.get('temperature') not in (None, unit):
        raise ValueError('Thermal temperature unit conflicts with evaluation context')
    if unit_basis.get('strain') not in (None, 'dimensionless', _piping_reference_rc3('rc3:b3112.ip61_thermal:131:61')):
        raise ValueError('Thermal expansion strain must be dimensionless')
    from .providers import ProviderRef
    if type(properties) is ProviderRef:
        if not {'temperature', 'stress', 'strain'} <= properties.unit_basis.keys():
            raise ValueError('Thermal ProviderRef requires temperature,stress and strain units')
        for name in ('temperature', 'stress'):
            if unit_basis.get(name) not in (None, properties.unit_basis[name]):
                raise ValueError('Thermal provider unit profile conflicts with evaluation context')

def validate_stored_case(case):
    """See the public API and extraction documentation."""
    if case.get('wrapper') != 'calculate_ip_thermal_inputs':
        return
    from collections.abc import Mapping
    from .codec import native_codec
    from .providers import ProviderRef, PropertyRequest, validate_stored_binding
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or (not isinstance(payload, Mapping)) or (len(args) > 1) or (args and 'design' in inputs) or set(inputs) - {'design', 'properties'} or (case.get('clause_id') != 'IP-6.1.4'):
        raise ValueError('Stored thermal case has invalid source/input/result shape')
    reference = inputs.get('properties')
    bindings = case.get('provider_bindings')
    if type(reference) is not ProviderRef or not isinstance(bindings, Mapping) or set(bindings) != {'properties'}:
        raise ValueError('Stored thermal result requires its explicit property ProviderRef and invocation audit')
    binding = bindings['properties']
    validate_stored_binding(binding, reference, 'calculate_ip_thermal_inputs')
    calls = binding['calls']

    class RecordedProperties:

        def __init__(self):
            self.index = 0

        def at(self, material, temperature, unit):
            if self.index >= len(calls):
                raise ValueError('Stored thermal property lookup is missing')
            call = calls[self.index]
            self.index += 1
            request = call['request']
            if call['method'] != 'at' or type(request) is not PropertyRequest or request.material != material or (request.temperature != temperature) or (request.unit != unit):
                raise ValueError('Stored thermal property lookup order/target differs from design')
            return call['result']
    design = args[0] if args else inputs.get('design')
    recorded = RecordedProperties()
    expected = thermal_inputs(design, recorded)
    if recorded.index != len(calls):
        raise ValueError('Stored thermal result contains unused property lookups')
    if type(payload.get('review')) is not ThermalResult or native_codec().dumps(payload['review']) != native_codec().dumps(expected):
        raise ValueError('Stored thermal displacement/modulus/trace contradicts declared property calls')
    sources = payload.get('source_lines')
    if not isinstance(sources, (list, tuple)) or not sources or any((not isinstance(row, Mapping) for row in sources)):
        raise ValueError('Stored thermal result lacks source lines')
