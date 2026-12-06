"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from bisect import bisect_left
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import Enum
from fractions import Fraction
from .exact import decimal_display
from .provenance import provenance_sha256

class SteelFamily(str, Enum):
    FERRITIC = 'ferritic_steels'
    AUSTENITIC = 'austenitic_steels'

class TemperatureUnit(str, Enum):
    CELSIUS = 'C'
    FAHRENHEIT = 'F'
AXES = {TemperatureUnit.CELSIUS: _piping_reference('b3112.ip32_coefficient:22:33'), TemperatureUnit.FAHRENHEIT: _piping_reference('b3112.ip32_coefficient:23:36')}
VALUES = {SteelFamily.FERRITIC: tuple(map(Decimal, _piping_reference('b3112.ip32_coefficient:25:45'))), SteelFamily.AUSTENITIC: tuple(map(Decimal, _piping_reference('b3112.ip32_coefficient:26:47')))}

@dataclass(frozen=True)
class CoefficientY:
    value: Decimal
    family: SteelFamily
    temperature: Decimal
    unit: TemperatureUnit
    method: str
    source_points: tuple[tuple[int, Decimal], ...]
    edition: str = 'B31.12-2014'
    table: str = 'IP-3.2-1'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip32_coefficient:42:20')
    bbox: tuple[int, int, int, int] = _piping_reference('b3112.ip32_coefficient:41:38')

    def __post_init__(self):
        object.__setattr__(self, 'source_points', tuple((tuple(point) for point in self.source_points)))
        object.__setattr__(self, 'bbox', tuple(self.bbox))

    @property
    def provenance_sha256(self):
        return provenance_sha256(self)

    def same_provenance(self, other):
        return type(other) is type(self) and self.provenance_sha256 == other.provenance_sha256

    @property
    def exact_value(self):
        """Recover exact Y after checking this result against its declared lookup.

        The value field remains its legacy Decimal display. This check neither
        qualifies a project's material nor establishes the thin-wall domain.
        """
        if type(self) is not CoefficientY or not isinstance(self.value, Decimal) or (not self.value.is_finite()) or (type(self.pdf_page) is not int) or any((type(value) is not int for value in self.bbox)) or any((type(point) is not tuple or len(point) != 2 or type(point[0]) is not int or (not isinstance(point[1], Decimal)) or (not point[1].is_finite()) for point in self.source_points)):
            raise ValueError('CoefficientY requires its native finite lookup fields')
        expected = lookup_y(self.family, self.temperature, self.unit)
        if self != expected:
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_coefficient:72:29'))
        if len(expected.source_points) == 1:
            return Fraction(expected.source_points[_piping_reference_rc3('rc3:b3112.ip32_coefficient:74:51')][_piping_reference_rc3('rc3:b3112.ip32_coefficient:74:54')])
        (left, first), (right, last) = expected.source_points
        return Fraction(first) + (Fraction(last) - Fraction(first)) * (Fraction(expected.temperature) - left) / (right - left)

def calculate_thick_wall_y(*, inside_diameter: Decimal, outside_diameter: Decimal, allowance: Decimal) -> Decimal:
    """See the public API and extraction documentation."""
    values = (inside_diameter, outside_diameter, allowance)
    if any((not isinstance(value, Decimal) or not value.is_finite() for value in values)):
        raise ValueError('Diameters and allowance must be finite Decimals')
    if not 0 < inside_diameter < outside_diameter or allowance < 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_coefficient:91:25'))
    return _thick_wall_y(inside_diameter=inside_diameter, outside_diameter=outside_diameter, allowance=Fraction(allowance))

def _thick_wall_y(*, inside_diameter, outside_diameter, allowance):
    """Exact structured allowance path; public Decimal-only contract is retained."""
    if any((not isinstance(value, Decimal) or not value.is_finite() for value in (inside_diameter, outside_diameter))):
        raise ValueError('Diameters must be finite Decimals')
    if type(allowance) is not Fraction or allowance < 0 or (not 0 < inside_diameter < outside_diameter):
        raise ValueError('Require ordered positive diameters and a nonnegative exact allowance')
    adjusted_inside = Fraction(inside_diameter) + 2 * allowance
    return decimal_display(adjusted_inside / (Fraction(outside_diameter) + adjusted_inside))

def lookup_y(family: SteelFamily, temperature: Decimal, unit: TemperatureUnit) -> CoefficientY:
    """See the public API and extraction documentation."""
    family = coerce_enum(SteelFamily, family, field='family')
    unit = coerce_enum(TemperatureUnit, unit, field='unit')
    if not isinstance(temperature, Decimal) or not temperature.is_finite():
        raise ValueError('temperature must be a finite Decimal')
    absolute_zero = Fraction(-_piping_reference_rc3('rc3:b3112.ip32_coefficient:113:31'), _piping_reference_rc3('rc3:b3112.ip32_coefficient:113:38')) if unit is TemperatureUnit.CELSIUS else Fraction(-_piping_reference_rc3('rc3:b3112.ip32_coefficient:114:36'), _piping_reference_rc3('rc3:b3112.ip32_coefficient:114:43'))
    if Fraction(temperature) < absolute_zero:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip32_coefficient:116:25'))
    axis, values = (AXES[unit], VALUES[family])
    index = bisect_left(axis, temperature)
    if index == len(axis):
        point = (axis[-_piping_reference_rc3('rc3:b3112.ip32_coefficient:120:23')], values[-_piping_reference_rc3('rc3:b3112.ip32_coefficient:120:35')])
        return CoefficientY(point[1], family, temperature, unit, 'upper_band', (point,))
    if axis[index] == temperature or index == 0:
        point = (axis[index], values[index])
        method = 'lower_band' if temperature < axis[0] else 'exact'
        return CoefficientY(point[1], family, temperature, unit, method, (point,))
    left, right = (index - _piping_reference_rc3('rc3:b3112.ip32_coefficient:126:26'), index)
    with localcontext(Context(prec=34)):
        fraction = (temperature - axis[left]) / (axis[right] - axis[left])
        value = values[left] + fraction * (values[right] - values[left])
    points = ((axis[left], values[left]), (axis[right], values[right]))
    return CoefficientY(value, family, temperature, unit, 'linear_interpolation', points)
