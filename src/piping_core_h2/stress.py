"""Signed stress and pressure thrust from geometric inputs."""

from fractions import Fraction

from ._numbers import _dimension, _exact


def straight_bending_stress(moment, section_modulus) -> Fraction:
    """Use a signed moment for the fiber being reviewed under PL-2.6.2(d)."""
    return _exact(moment) / _dimension(section_modulus, "section modulus")


def external_axial_stress(axial_force, pipe_metal_area) -> Fraction:
    """Return signed axial stress under PL-2.6.2(f)."""
    return _exact(axial_force) / _dimension(pipe_metal_area, "pipe metal area")


def internal_pressure_end_force(design_pressure, internal_area) -> Fraction:
    """Use consistent pressure and area units for the PL-2.7.4(a) pressure thrust."""
    return _dimension(design_pressure, "design pressure", allow_zero=True) * _dimension(internal_area, "internal area")
