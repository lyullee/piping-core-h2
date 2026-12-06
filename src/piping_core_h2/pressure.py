"""Pressure and wall formulas using caller-resolved factors."""

from fractions import Fraction

from ._numbers import _dimension


def _pressure_per_wall(*, nominal_od, smys, design_factor, joint_factor, temperature_factor,
                       material_performance_factor):
    """Apply the resolved governing factors, including any special F restriction."""
    diameter = _dimension(nominal_od, "nominal OD")
    strength = _dimension(smys, "SMYS")
    coefficient = 2 * strength / diameter
    for value, field in (
        (design_factor, "F"), (joint_factor, "E"), (temperature_factor, "T"),
        (material_performance_factor, "Hf"),
    ):
        factor = _dimension(value, field)
        if factor > 1:
            raise ValueError(f"{field} must not exceed one")
        coefficient *= factor
    return coefficient


def design_pressure(nominal_wall, **basis) -> Fraction:
    """Return the formula pressure in the SMYS unit. Use consistent length units."""
    return _dimension(nominal_wall, "nominal wall") * _pressure_per_wall(**basis)


def required_nominal_wall(pressure, **basis) -> Fraction:
    """Invert the pressure equation before applying the additional PL-3.7.1(b) rules."""
    return _dimension(pressure, "design pressure", allow_zero=True) / _pressure_per_wall(**basis)
