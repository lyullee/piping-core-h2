"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from dataclasses import dataclass, field
from fractions import Fraction
from enum import Enum
from typing import Protocol
from collections.abc import Mapping
from .provenance import SourceSnapshot, provenance_sha256

class SteelPropertySource(Protocol):

    def pl25_steel_properties(self, table_label: str) -> list[dict]:
        ...

@dataclass(frozen=True)
class SteelProperty:
    value: Fraction
    unit: str
    table_label: str
    pdf_page: int | None
    source_temperatures_f: tuple[int, ...]
    source_rows: tuple[Mapping, ...] = field(default=(), compare=False, repr=False)
    interpolation_fraction: Fraction | None = field(default=None, compare=False)
    source_identity: Mapping = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self):
        object.__setattr__(self, 'value', _exact(self.value))
        if any((type(v) is not str or not v.strip() for v in (self.unit, self.table_label))):
            raise ValueError('SteelProperty requires unit and table/source label')
        if self.pdf_page is not None and (type(self.pdf_page) is not int or self.pdf_page < _piping_reference_rc3('rc3:b3112.pl25_thermal:30:92')):
            raise ValueError('SteelProperty pdf_page must be a positive integer or None')
        temperatures = tuple((_temperature_f(t) for t in self.source_temperatures_f))
        if len(temperatures) > 2 or any((a >= b for a, b in zip(temperatures, temperatures[1:]))):
            raise ValueError('SteelProperty source temperatures must be an ordered bracket')
        weight = self.interpolation_fraction
        if weight is not None:
            weight = _exact(weight)
            if len(temperatures) != 2 or not 0 < weight < 1:
                raise ValueError('SteelProperty interpolation requires two endpoints and weight in (0,1)')
        elif len(temperatures) == 2:
            raise ValueError('SteelProperty bracket requires an interpolation weight')
        rows = tuple((SourceSnapshot(row) for row in self.source_rows))
        if rows and len(rows) != len(temperatures):
            raise ValueError('SteelProperty source rows and temperatures must correspond')
        object.__setattr__(self, 'source_temperatures_f', temperatures)
        object.__setattr__(self, 'interpolation_fraction', weight)
        object.__setattr__(self, 'source_rows', rows)
        object.__setattr__(self, 'source_identity', SourceSnapshot(self.source_identity))

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    def same_provenance(self, other):
        """Compare full declared evidence; ordinary equality keeps numeric compatibility."""
        return type(other) is type(self) and self.provenance_sha256 == other.provenance_sha256

def _exact(value):
    if isinstance(value, (str, float, bool, Enum)):
        raise ValueError('Provide an exact numeric value')
    try:
        return Fraction(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError('Provide a finite numeric value') from error

def _temperature_f(value):
    temperature = _exact(value)
    if temperature < Fraction(-_piping_reference_rc3('rc3:b3112.pl25_thermal:70:31'), _piping_reference_rc3('rc3:b3112.pl25_thermal:70:38')):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl25_thermal:71:25'))
    return temperature

def _source_identity(source):
    return dict(provider=f'{type(source).__module__}.{type(source).__qualname__}', edition=getattr(source, 'edition', None), document_sha256=getattr(source, 'sha256', None), catalog_sha256=getattr(source, 'verified_catalog_sha256', None), staging_sha256=getattr(source, 'verified_staging_sha256', None))

def _validated_rows(source, table, unit):
    operation = getattr(source, 'pl25_steel_properties', None)
    if not callable(operation):
        raise ValueError(f'{table}: provider must implement pl25_steel_properties')
    try:
        supplied = operation(table)
    except Exception as error:
        raise ValueError(f'{table}: property provider failed: {error}') from error
    if not isinstance(supplied, (list, tuple)) or not supplied:
        raise ValueError(f'{table}: property provider must return a nonempty row sequence')
    rows = []
    seen = set()
    for index, row in enumerate(supplied):
        context = f'{table}: provider row {index}'
        if not isinstance(row, Mapping):
            raise ValueError(f'{context} must be a mapping')
        try:
            owned = SourceSnapshot(row)
            if type(owned['table_label']) is not str or type(owned['unit']) is not str or owned['table_label'] != table or (owned['unit'] != unit):
                raise ValueError('table/unit does not match the requested property')
            temperature = _temperature_f(owned['temperature_f'])
            raw = owned['value']
            if isinstance(raw, (bool, float, Enum)) or raw is None:
                raise ValueError(_piping_reference_rc3('rc3:b3112.pl25_thermal:107:33'))
            value = Fraction(raw)
            if table == 'PL-2.5.5-1' and value <= 0:
                raise ValueError('elastic modulus must be positive')
            if type(owned['pdf_page']) is not int or owned['pdf_page'] < _piping_reference_rc3('rc3:b3112.pl25_thermal:111:71'):
                raise ValueError('pdf_page must be a positive integer')
            if temperature in seen:
                raise ValueError('duplicate temperature axis value')
        except (KeyError, TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
            raise ValueError(f'{context}: {error}') from error
        seen.add(temperature)
        rows.append((temperature, value, owned))
    return sorted(rows, key=lambda row: row[0])

def _property(source, table, temperature_f, unit):
    temperature = _temperature_f(temperature_f)
    identity = _source_identity(source)
    validated = _validated_rows(source, table, unit)
    if identity != _source_identity(source):
        raise ValueError(f'{table}: provider release declaration changed during lookup')
    if not validated[0][0] <= temperature <= validated[-1][0]:
        raise ValueError(f'Temperature is outside the tabulated range of {table}')
    for t, value, row in validated:
        if t == temperature:
            return SteelProperty(value, unit, table, row['pdf_page'], (t,), (row,), source_identity=identity)
    for lower, upper in zip(validated, validated[1:]):
        t0, v0, row0 = lower
        t1, v1, row1 = upper
        if t0 < temperature < t1:
            weight = (temperature - t0) / (t1 - t0)
            value = v0 + (v1 - v0) * weight
            return SteelProperty(value, unit, table, row0['pdf_page'], (t0, t1), (row0, row1), weight, identity)
    raise ValueError(f'Unusable property rows for {table}')

def elastic_modulus(source: SteelPropertySource, temperature_f) -> SteelProperty:
    """Return elastic modulus in million psi, with PL-2.5.5 linear interpolation."""
    return _property(source, 'PL-2.5.5-1', temperature_f, 'million psi')

def thermal_expansion(source: SteelPropertySource, temperature_f) -> SteelProperty:
    """Return total expansion from 32°F, using linear interpolation between rows."""
    return _property(source, 'PL-2.5.2-1', temperature_f, 'in/100 ft')

def thermal_displacement_in(source: SteelPropertySource, *, length_ft, start_f, end_f) -> Fraction:
    """Calculate signed free thermal displacement from two tabulated expansions."""
    return thermal_displacement_basis(source, length_ft=length_ft, start_f=start_f, end_f=end_f).displacement_in

@dataclass(frozen=True)
class ThermalDisplacementBasis:
    displacement_in: Fraction
    length_ft: Fraction
    start_temperature_f: Fraction
    end_temperature_f: Fraction
    start_expansion: SteelProperty
    end_expansion: SteelProperty
    external_reference: str | None = None

def thermal_displacement_basis(source: SteelPropertySource, *, length_ft, start_f, end_f, external_reference: str | None=None, external_expansion_in_per_100ft: tuple | None=None) -> ThermalDisplacementBasis:
    """Return signed free displacement with the expansion lookup for each endpoint."""
    length = _exact(length_ft)
    if length < 0:
        raise ValueError('length_ft must be nonnegative')
    start_temperature, end_temperature = (_temperature_f(start_f), _temperature_f(end_f))
    if external_expansion_in_per_100ft is None:
        if external_reference is not None:
            raise ValueError('External reference requires both expansion values')
        start = thermal_expansion(source, start_temperature)
        end = thermal_expansion(source, end_temperature)
    else:
        if type(external_reference) is not str or not external_reference.strip():
            raise ValueError(_piping_reference_rc3('rc3:b3112.pl25_thermal:185:29'))
        start_value, end_value = external_expansion_in_per_100ft
        identity = dict(source_kind='external_declaration', source_reference=external_reference)
        start = SteelProperty(_exact(start_value), 'in/100 ft', external_reference, None, (), source_identity=identity)
        end = SteelProperty(_exact(end_value), 'in/100 ft', external_reference, None, (), source_identity=identity)
        if start_temperature == end_temperature and start.value != end.value:
            raise ValueError('Expansion values at equal temperatures must agree')
    displacement = length * (end.value - start.value) / 100
    return ThermalDisplacementBasis(displacement, length, start_temperature, end_temperature, start, end, external_reference)
