"""Owned, exact C/F criteria; printed unit pairs are independent literals."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from enum import Enum
from .provenance import SourceSnapshot
from .source_binding import SourceRef
PROFILES = frozenset(('aluminum', 'nickel', 'silicon_killed', 'graphitization', 'tantalum', 'austenitic', 'ferritic'))
PAIRS = frozenset(('nickel', 'graphitization', 'austenitic'))

def exact_number(value, name):
    if value is None or isinstance(value, (bool, Enum)) or (not isinstance(value, (int, float, Decimal, Fraction, str))):
        raise ValueError(f'{name} requires a finite number')
    try:
        return Fraction(str(value)) if isinstance(value, (float, str)) else Fraction(value)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError) as error:
        raise ValueError(f'{name} requires a finite number') from error

def temperature_value(value, unit, name):
    if type(unit) is not str or unit not in ('C', 'F'):
        raise ValueError('Select unit C or F')
    if value is None:
        return None
    number = exact_number(value, name)
    if number < {'C': Fraction(_piping_reference_rc3('rc3:b3112.material_criteria:23:28')), 'F': Fraction(_piping_reference_rc3('rc3:b3112.material_criteria:23:52'))}[unit]:
        raise ValueError(f'{name} is below absolute zero')
    return number

@dataclass(frozen=True)
class TemperatureCriteria:
    profile: str
    limits: Mapping
    source_kind: str = 'caller_supplied'
    source_refs: tuple[SourceRef, ...] = ()
    schema_version: int = 1
    authority_status: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.profile) is not str or self.profile not in PROFILES:
            raise ValueError('Unknown temperature criteria profile')
        if type(self.source_kind) is not str or self.source_kind not in ('caller_supplied', 'module_default', 'positioned_source'):
            raise ValueError('Unknown criteria source kind')
        if type(self.schema_version) is not int or self.schema_version != 1 or type(self.authority_status) is not str or (self.authority_status != 'not_evaluated'):
            raise ValueError('Unsupported criteria version or authority status')
        if not isinstance(self.limits, Mapping):
            raise ValueError(_piping_reference_rc3('rc3:b3112.material_criteria:40:64'))
        expected = {'C', 'F', 'minimum_silicon_percent'} if self.profile == 'silicon_killed' else {'C', 'F'}
        if any((type(key) is not str for key in self.limits)) or set(self.limits) != expected:
            raise ValueError('Temperature criteria need exactly the expected native C/F axes and profile fields')
        owned = {}
        for unit in ('C', 'F'):
            value = self.limits[unit]
            if self.profile in PAIRS:
                if not isinstance(value, (list, tuple)) or len(value) != 2:
                    raise ValueError('Criteria require exactly two thresholds per unit')
                values = tuple((temperature_value(item, unit, 'criteria threshold') for item in value))
                if any((item is None for item in values)) or values[0] >= values[1]:
                    raise ValueError('Criteria thresholds must be strictly ordered')
                owned[unit] = tuple((item if type(item) is int else normalized for item, normalized in zip(value, values)))
            else:
                normalized = temperature_value(value, unit, 'criteria threshold')
                if normalized is None:
                    raise ValueError('Criteria threshold is required')
                owned[unit] = value if type(value) is int else normalized
        if self.profile == 'silicon_killed':
            silicon = exact_number(self.limits['minimum_silicon_percent'], 'minimum silicon percent')
            if not 0 <= silicon <= 100:
                raise ValueError('Minimum silicon percent must be between 0 and 100')
            owned['minimum_silicon_percent'] = self.limits['minimum_silicon_percent']
        refs = tuple(self.source_refs)
        if any((not isinstance(ref, SourceRef) for ref in refs)):
            raise ValueError('Criteria source references must be SourceRef DTOs')
        if self.source_kind == 'positioned_source' and (not refs):
            raise ValueError('Positioned criteria require source occurrences')
        object.__setattr__(self, 'limits', SourceSnapshot(owned))
        object.__setattr__(self, 'source_refs', refs)

def temperature_criteria(profile, limits, *, default=None):
    if type(profile) is not str or profile not in PROFILES:
        raise ValueError('Unknown temperature criteria profile')
    if isinstance(limits, TemperatureCriteria):
        if limits.profile != profile:
            raise ValueError('Criteria profile does not match this calculation')
        return limits
    return TemperatureCriteria(profile, limits, 'module_default' if limits is default else 'caller_supplied')
