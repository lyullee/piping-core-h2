"""Owned numeric inputs and traceable GR-5.6.1 calculations.

Units and pressure datum are caller declarations, not field verification or
authority to approve continued operation. Grinding currently accepts inches.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from dataclasses import dataclass, field, asdict
from decimal import Decimal
from fractions import Fraction
from .provenance import SourceSnapshot
from .repair_limits import PressureReduction, GrindingLimits, _nonnegative, _grinding_limit_squared, check_pressure_reduction, check_grinding_limits
CALCULATION_VERSION = 'b3112.repair_limits/2'

@dataclass(frozen=True)
class PressureReductionInput:
    discovery_pressure: Decimal
    reduced_pressure: Decimal
    pressure_unit: str
    pressure_basis: str

    def __post_init__(self):
        _nonnegative(discovery_pressure=self.discovery_pressure, reduced_pressure=self.reduced_pressure)
        if type(self.pressure_unit) is not str or self.pressure_unit not in ('Pa', 'kPa', 'MPa', 'bar', 'psi'):
            raise ValueError('Declare one supported pressure unit for both values')
        if type(self.pressure_basis) is not str or self.pressure_basis not in ('gauge', 'absolute'):
            raise ValueError('Declare the common pressure basis; no gauge/absolute conversion is inferred')

@dataclass(frozen=True)
class GrindingInput:
    nominal_od: Decimal
    nominal_wall: Decimal
    indentation: Decimal
    ground_depth: Decimal
    ground_length: Decimal
    length_unit: str

    def __post_init__(self):
        _nonnegative(**{name: getattr(self, name) for name in ('nominal_od', 'nominal_wall', 'indentation', 'ground_depth', 'ground_length')})
        if self.nominal_od == 0 or self.nominal_wall == 0:
            raise ValueError('Nominal OD and wall must be positive')
        if type(self.length_unit) is not str or self.length_unit != 'in':
            raise ValueError('Grinding calculation requires inch inputs; convert using an explicit upstream policy')

@dataclass(frozen=True)
class RepairCalculation:
    inputs: PressureReductionInput | GrindingInput
    value: PressureReduction | GrindingLimits
    unit_basis: Mapping
    exact_limit: Fraction | None
    limit_role: str
    source_identity: Mapping = field(default_factory=dict)
    calculation_version: str = CALCULATION_VERSION

    def __post_init__(self):
        if type(self.calculation_version) is not str or self.calculation_version != CALCULATION_VERSION:
            raise ValueError('Unsupported repair calculation version')
        if not isinstance(self.inputs, (PressureReductionInput, GrindingInput)):
            raise ValueError('Expected a repair input DTO')
        if isinstance(self.inputs, PressureReductionInput):
            expected_type, role = (PressureReduction, 'maximum_reduced_pressure')
            units = {'pressure': self.inputs.pressure_unit, 'pressure_basis': self.inputs.pressure_basis}
        else:
            expected_type, role = (GrindingLimits, 'maximum_longitudinal_length_squared')
            units = {'length': 'in', 'limit': 'in^2'}
        if not isinstance(self.value, expected_type) or type(self.limit_role) is not str or self.limit_role != role:
            raise ValueError('Calculation input/result/limit role mismatch')
        if dict(self.unit_basis) != units:
            raise ValueError('Calculation unit basis does not match its input')
        if self.exact_limit is not None and (not isinstance(self.exact_limit, Fraction) or self.exact_limit < 0):
            raise ValueError('Exact limit must be a nonnegative Fraction or explicitly unavailable')
        object.__setattr__(self, 'unit_basis', SourceSnapshot(units))
        object.__setattr__(self, 'source_identity', SourceSnapshot(self.source_identity))

def calculate_repair_limits(inputs, *, source_identity=None):
    """Recompute rather than accepting a caller's boolean or rounded limit."""
    if isinstance(inputs, PressureReductionInput):
        value = check_pressure_reduction(inputs.discovery_pressure, inputs.reduced_pressure)
        exact = Fraction(inputs.discovery_pressure) * Fraction(_piping_reference_rc3('rc3:b3112.repair_calculation:79:59'), _piping_reference_rc3('rc3:b3112.repair_calculation:79:61'))
        units = {'pressure': inputs.pressure_unit, 'pressure_basis': inputs.pressure_basis}
        role = 'maximum_reduced_pressure'
    elif isinstance(inputs, GrindingInput):
        dimensions = asdict(inputs)
        dimensions.pop('length_unit')
        value = check_grinding_limits(**dimensions)
        exact = _grinding_limit_squared(inputs.nominal_od, inputs.nominal_wall, inputs.ground_depth) if Fraction(_piping_reference_rc3('rc3:b3112.repair_calculation:86:27'), _piping_reference_rc3('rc3:b3112.repair_calculation:86:29')) * Fraction(inputs.nominal_wall) < Fraction(inputs.ground_depth) <= Fraction(_piping_reference_rc3('rc3:b3112.repair_calculation:86:103'), _piping_reference_rc3('rc3:b3112.repair_calculation:86:105')) * Fraction(inputs.nominal_wall) else None
        units = {'length': 'in', 'limit': 'in^2'}
        role = 'maximum_longitudinal_length_squared'
    else:
        raise ValueError('Supply PressureReductionInput or GrindingInput')
    return RepairCalculation(inputs, value, units, exact, role, {} if source_identity is None else source_identity)
