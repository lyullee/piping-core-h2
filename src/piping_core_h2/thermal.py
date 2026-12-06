"""Compute signed displacement inputs from a caller-selected property curve."""

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from typing import Protocol

from ._numbers import decimal_exact


class TemperatureUnit(str, Enum):
    CELSIUS = "C"
    FAHRENHEIT = "F"


@dataclass(frozen=True)
class PropertyPoint:
    """One point on a common cumulative strain basis."""

    expansion_strain: Decimal
    elastic_modulus: Decimal
    source: str


class PropertyProvider(Protocol):
    def at(self, material: str, temperature: Decimal, unit: TemperatureUnit) -> PropertyPoint: ...


@dataclass(frozen=True)
class ThermalInputs:
    material: str
    length: Decimal
    minimum_temperature: Decimal
    maximum_temperature: Decimal
    installation_temperature: Decimal
    reference_temperature: Decimal
    unit: TemperatureUnit


@dataclass(frozen=True)
class ThermalResult:
    stress_range_displacement: Decimal
    low_reaction_displacement: Decimal
    high_reaction_displacement: Decimal
    reference_modulus: Decimal
    low_modulus: Decimal
    high_modulus: Decimal
    sources: tuple[tuple[str, Decimal, str], ...]


def thermal_inputs(design: ThermalInputs, properties: PropertyProvider) -> ThermalResult:
    """Return displacements in the supplied length unit.

    Use a provider that returns cumulative strain on a common reference basis
    and modulus values in one consistent stress unit.
    """
    if type(design) is not ThermalInputs or not callable(getattr(properties, "at", None)):
        raise ValueError("Supply ThermalInputs and a property provider")
    if isinstance(design.unit, Enum) and not isinstance(design.unit, TemperatureUnit):
        raise ValueError("Use the TemperatureUnit domain")
    unit = TemperatureUnit(design.unit)
    temperatures = {
        "minimum": design.minimum_temperature,
        "maximum": design.maximum_temperature,
        "installation": design.installation_temperature,
        "reference": design.reference_temperature,
    }
    if any(type(value) is not Decimal or not value.is_finite()
           for value in (design.length, *temperatures.values())):
        raise ValueError("Length and temperatures require finite Decimal values")
    if type(design.material) is not str or not design.material.strip():
        raise ValueError("Give the provider a nonempty material identifier")
    if design.length <= 0 or design.minimum_temperature > design.maximum_temperature:
        raise ValueError("Require positive length and ordered temperature limits")
    absolute_zero = Decimal("-273.15") if unit is TemperatureUnit.CELSIUS else Decimal("-459.67")
    if any(value < absolute_zero for value in temperatures.values()):
        raise ValueError("Temperature is below absolute zero")

    points = {}
    for temp in dict.fromkeys(temperatures.values()):
        point = properties.at(design.material, temp, unit)
        if (type(point) is not PropertyPoint or type(point.expansion_strain) is not Decimal
                or not point.expansion_strain.is_finite() or type(point.elastic_modulus) is not Decimal
                or not point.elastic_modulus.is_finite() or point.elastic_modulus <= 0):
            raise ValueError("Provider output requires finite strain and positive finite modulus")
        if type(point.source) is not str or not point.source.strip():
            raise ValueError("Provider output requires a nonempty source identifier")
        points[temp] = point

    low, high, install, reference = (points[value] for value in temperatures.values())
    low_strain, high_strain, installed_strain = (
        Fraction(point.expansion_strain) for point in (low, high, install)
    )
    length = Fraction(design.length)
    return ThermalResult(
        decimal_exact(length * (high_strain - low_strain)),
        decimal_exact(length * (low_strain - installed_strain)),
        decimal_exact(length * (high_strain - installed_strain)),
        reference.elastic_modulus,
        low.elastic_modulus,
        high.elastic_modulus,
        tuple((role, value, points[value].source) for role, value in temperatures.items()),
    )
