"""Exercise the public calculation entry points without a catalog."""

from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import unittest

from piping_core_h2 import (
    PropertyPoint, TemperatureUnit, ThermalInputs, design_pressure,
    external_axial_stress, internal_pressure_end_force, required_nominal_wall,
    straight_bending_stress, thermal_inputs,
)


BASIS = dict(nominal_od=100, smys=300, design_factor=F(1, 2), joint_factor=F(4, 5),
             temperature_factor=F(9, 10), material_performance_factor=F(3, 4))


class ExampleProvider:
    def __init__(self):
        self.calls = []

    def at(self, material, temperature, unit):
        self.calls.append((material, temperature, unit))
        return PropertyPoint(temperature * D("0.00001"), D("200000"), "synthetic")


class CalculationTests(unittest.TestCase):
    def test_design_pressure(self):
        self.assertEqual(design_pressure(4, **BASIS), F(162, 25))

    def test_inverse_and_zero(self):
        self.assertEqual(required_nominal_wall(F(162, 25), **BASIS), 4)
        self.assertEqual(required_nominal_wall(0, **BASIS), 0)

    def test_factor_and_exact_unit_contract(self):
        for bad in (0, -1, F(1001, 1000), D("NaN"), True, 0.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                design_pressure(4, **{**BASIS, "design_factor": bad})

    def test_signed_stress(self):
        self.assertEqual(straight_bending_stress(-7, 3), F(-7, 3))
        self.assertEqual(external_axial_stress(7, 3), F(7, 3))

    def test_thrust_and_zero_area_error(self):
        self.assertEqual(internal_pressure_end_force(D(".25"), 10), F(5, 2))
        with self.assertRaises(ValueError):
            internal_pressure_end_force(1, 0)

    def test_property_provider_and_trace(self):
        points = ExampleProvider()
        design = ThermalInputs("M", D(1000), D(0), D(100), D(20), D(20), TemperatureUnit.CELSIUS)
        result = thermal_inputs(design, points)
        self.assertEqual(result.stress_range_displacement, D(1))
        self.assertEqual(result.low_reaction_displacement, D("-.2"))
        self.assertEqual(result.high_reaction_displacement, D(".8"))
        self.assertEqual(result.reference_modulus, D(200000))
        self.assertEqual(len(result.sources), 4)
        self.assertEqual(len(points.calls), 3)

    def test_thermal_exact_under_decimal_context(self):
        class Points:
            def at(self, material, temperature, unit):
                strain = D("0.123456789012345678901") if temperature == D(1) else D(0)
                return PropertyPoint(strain, D(1), "test")
        design = ThermalInputs("M", D(3), D(0), D(1), D(0), D(0), TemperatureUnit.FAHRENHEIT)
        with localcontext() as context:
            context.prec = 6
            self.assertEqual(thermal_inputs(design, Points()).stress_range_displacement,
                             D("0.370370367037037036703"))

    def test_invalid_temperature_rejected_before_lookup(self):
        points = ExampleProvider()
        design = ThermalInputs("M", D(1), D(-300), D(100), D(20), D(21), TemperatureUnit.CELSIUS)
        with self.assertRaises(ValueError):
            thermal_inputs(design, points)
        self.assertFalse(points.calls)

    def test_provider_error_propagates(self):
        class OutsideCurve:
            def at(self, material, temperature, unit):
                raise LookupError("No material data")
        design = ThermalInputs("M", D(1), D(0), D(1), D(0), D(0), TemperatureUnit.CELSIUS)
        with self.assertRaisesRegex(LookupError, "No material data"):
            thermal_inputs(design, OutsideCurve())

    def test_missing_property_source(self):
        class Unsourced:
            def at(self, material, temperature, unit):
                return PropertyPoint(D(0), D(1), "")
        design = ThermalInputs("M", D(1), D(0), D(1), D(0), D(0), TemperatureUnit.CELSIUS)
        with self.assertRaisesRegex(ValueError, "source"):
            thermal_inputs(design, Unsourced())
