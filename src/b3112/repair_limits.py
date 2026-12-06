"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .exact import decimal_display
from .evaluation import Evaluation, CheckResult, boolean_status

@owned_record
@dataclass(frozen=True)
class PressureReduction:
    maximum_reduced_pressure: Decimal
    within_limit: bool
    permanent_repair: bool = False
    clause: str = 'GR-5.6.1(a)'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.repair_limits:18:20')

@owned_record
@dataclass(frozen=True)
class GrindingLimits:
    indentation_within_limit: bool
    depth_within_limit: bool
    maximum_longitudinal_length: Decimal | None
    length_within_limit: bool | None
    clause: str = 'GR-5.6.1(c)(3)'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.repair_limits:29:20')

    @property
    def within_dimensional_limits(self) -> bool:
        return self.indentation_within_limit and self.depth_within_limit and (self.length_within_limit is True)

    def evaluate_dimensions(self, target_id: str) -> Evaluation:
        """Return only the named defect's dimensional checks, including unresolved length."""
        checks = [CheckResult(target_id, name, boolean_status(value), 'Dimensional evidence was not supplied.' if value is None else '', {'clause': self.clause, 'pdf_page': self.pdf_page}) for name, value in (('indentation', self.indentation_within_limit), ('depth', self.depth_within_limit))]
        maximum = self.maximum_longitudinal_length
        if maximum is not None and (not isinstance(maximum, Decimal) or not maximum.is_finite() or maximum <= 0):
            checks.append(CheckResult(target_id, 'length', 'error', 'A computed length limit must be finite and positive.'))
        elif self.depth_within_limit is False and self.length_within_limit is None:
            checks.append(CheckResult(target_id, 'length', 'not_applicable', 'Depth is outside the permitted grinding branch.'))
        else:
            checks.append(CheckResult(target_id, 'length', boolean_status(self.length_within_limit), 'Length evaluation is missing.' if self.length_within_limit is None else '', {'maximum_longitudinal_length': maximum}))
        return Evaluation('grinding_dimensional_limits', (target_id,), tuple(checks))

def _nonnegative(**values):
    for field, value in values.items():
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{field} must be a finite nonnegative Decimal')

def check_pressure_reduction(discovery_pressure: Decimal, reduced_pressure: Decimal) -> PressureReduction:
    """See the public API and extraction documentation."""
    _nonnegative(discovery_pressure=discovery_pressure, reduced_pressure=reduced_pressure)
    with localcontext(Context(prec=34)):
        limit = discovery_pressure * Decimal(_piping_reference_rc3('rc3:b3112.repair_limits:64:45'))
        return PressureReduction(limit, Fraction(reduced_pressure) <= Fraction(discovery_pressure) * Fraction(_piping_reference_rc3('rc3:b3112.repair_limits:65:110'), _piping_reference_rc3('rc3:b3112.repair_limits:65:112')))

def check_grinding_limits(*, nominal_od: Decimal, nominal_wall: Decimal, indentation: Decimal, ground_depth: Decimal, ground_length: Decimal) -> GrindingLimits:
    """See the public API and extraction documentation."""
    _nonnegative(nominal_od=nominal_od, nominal_wall=nominal_wall, indentation=indentation, ground_depth=ground_depth, ground_length=ground_length)
    if nominal_od == 0 or nominal_wall == 0:
        raise ValueError('Nominal OD and wall must be positive')
    diameter, wall, depth, length = map(Fraction, (nominal_od, nominal_wall, ground_depth, ground_length))
    indentation_ok = Fraction(indentation) * 25 <= diameter
    if depth * 5 > wall * 2:
        return GrindingLimits(indentation_ok, False, None, None)
    if depth * 10 <= wall:
        return GrindingLimits(indentation_ok, True, None, True)
    limit_squared = _grinding_limit_squared(diameter, wall, depth)
    with localcontext(Context(prec=34)):
        limit = decimal_display(limit_squared, precision=50).sqrt()
    return GrindingLimits(indentation_ok, True, limit, length ** 2 <= limit_squared)

def _grinding_limit_squared(diameter, wall, depth):
    """Exact squared inch limit, only for 0.1 < depth/wall <= 0.4."""
    diameter, wall, depth = map(Fraction, (diameter, wall, depth))
    if diameter <= 0 or wall <= 0 or (not wall < 10 * depth <= 4 * wall):
        raise ValueError('Grinding length formula requires positive geometry and 0.1 < depth/wall <= 0.4')
    ratio = depth / wall
    term = ratio / (Fraction(_piping_reference_rc3('rc3:b3112.repair_limits:95:25'), _piping_reference_rc3('rc3:b3112.repair_limits:95:28')) * ratio - Fraction(_piping_reference_rc3('rc3:b3112.repair_limits:95:47'), _piping_reference_rc3('rc3:b3112.repair_limits:95:50')))
    return Fraction(_piping_reference_rc3('rc3:b3112.repair_limits:96:20'), _piping_reference_rc3('rc3:b3112.repair_limits:96:23')) ** 2 * diameter * wall * (term ** 2 - 1)
