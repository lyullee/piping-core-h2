"""IP-3.5(a)–(b) closure pressure thickness and BPVC design routing."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol
from fractions import Fraction
from .exact import decimal_exact

class Shape(str, Enum):
    ELLIPSOIDAL = 'ellipsoidal'
    TORISPHERICAL = 'torispherical'
    HEMISPHERICAL = 'hemispherical'
    CONICAL_WITHOUT_KNUCKLE = 'conical_without_knuckle'
    TORICONICAL = 'toriconical'
    FLAT = 'flat'
RULES = {Shape.ELLIPSOIDAL: ('UG-32(d)', 'UG-33(d)'), Shape.TORISPHERICAL: ('UG-32(e)', 'UG-33(e)'), Shape.HEMISPHERICAL: ('UG-32(f)', 'UG-33(c)'), Shape.CONICAL_WITHOUT_KNUCKLE: ('UG-32(g)', 'UG-33(f)'), Shape.TORICONICAL: ('UG-32(h)', 'UG-33(f)'), Shape.FLAT: ('UG-34', 'UG-34')}

@owned_record
@dataclass(frozen=True)
class ClosureInput:
    """Pressure and stress use the same unit, as do all lengths."""
    shape: Shape
    pressure_side: str
    design_gauge_pressure: Decimal
    allowable_stress: Decimal
    weld_strength_factor: Decimal
    material_factor: Decimal
    quality_factor: Decimal
    allowance: Decimal
    bpvc_edition: str
    geometry_id: str
    listed_per_ip31: bool
    covered_by_bpvc_rules: bool
    selected_minimum_wall: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class ClosureRequest:
    design: ClosureInput
    bpvc_rule: str
    effective_stress: Decimal
    reference: str = _piping_reference_rc3('rc3:b3112.ip35_closure:59:21')

class ClosureEngine(Protocol):

    def pressure_design_thickness(self, request: ClosureRequest) -> Decimal:
        ...

@owned_record
@dataclass(frozen=True)
class ClosureReview:
    status: str
    request: ClosureRequest | None = None
    pressure_wall: Decimal | None = None
    required_wall: Decimal | None = None
    margin: Decimal | None = None
    clause: str = 'IP-3.5'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip35_closure:75:20')
    table: str = 'IP-3.5-1'

def _validate_closure_input(design, *, pending_material=False):
    if type(design) is not ClosureInput:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip35_closure:81:25'))
    if type(design.listed_per_ip31) is not bool or type(design.covered_by_bpvc_rules) is not bool:
        raise ValueError('Design route flags must be boolean')
    inactive = design.listed_per_ip31 or not design.covered_by_bpvc_rules
    shape = None if inactive and design.shape is None else coerce_enum(Shape, design.shape, field='shape')
    if not (inactive and design.pressure_side is None):
        if type(design.pressure_side) is not str or (design.pressure_side not in ('concave', 'convex') and (not (design.pressure_side == 'either' and (shape is Shape.FLAT or (inactive and shape is None))))):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip35_closure:89:29'))
    for name in ('bpvc_edition', 'geometry_id'):
        value = getattr(design, name)
        if inactive and value is None:
            continue
        if type(value) is not str or not value.strip():
            raise ValueError(f'{name} must be a nonempty native string')
    for name in _piping_reference('b3112.ip35_closure:94:16'):
        value = getattr(design, name)
        if value is None and (inactive or name == 'selected_minimum_wall' or (name == 'material_factor' and pending_material)):
            continue
        zero_allowed = name in ('design_gauge_pressure', 'allowance')
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and (not zero_allowed)):
            raise ValueError(f'Invalid {name}')
    return shape

def _prepare_closure_request(design):
    shape = _validate_closure_input(design)
    if design.listed_per_ip31:
        return (None, 'ip31_listed_route')
    if not design.covered_by_bpvc_rules:
        return (None, 'ip382_qualification_path')
    effective = decimal_exact(Fraction(design.allowable_stress) * Fraction(design.weld_strength_factor) * Fraction(design.material_factor))
    return (ClosureRequest(design, RULES[shape][design.pressure_side == 'convex'], effective), None)

def _validate_closure_request(request):
    if type(request) is not ClosureRequest:
        raise ValueError('request must be native ClosureRequest')
    expected, route = _prepare_closure_request(request.design)
    if route is not None:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip35_closure:122:25'))
    if type(request.bpvc_rule) is not str or request.bpvc_rule != expected.bpvc_rule or type(request.reference) is not str or (request.reference != expected.reference):
        raise ValueError('Closure request rule/reference differs from its shape/pressure side')
    if not isinstance(request.effective_stress, Decimal) or not request.effective_stress.is_finite() or request.effective_stress != expected.effective_stress:
        raise ValueError('Closure request effective stress differs from exact S*W*M')

def review_closure(design: ClosureInput, engine: ClosureEngine | None=None) -> ClosureReview:
    request, route = _prepare_closure_request(design)
    if engine is not None and (not callable(getattr(engine, 'pressure_design_thickness', None))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip35_closure:134:25'))
    if route is not None:
        return ClosureReview(route)
    if engine is None:
        return ClosureReview('external_calculation_required', request)
    pressure_wall = engine.pressure_design_thickness(request)
    if not isinstance(pressure_wall, Decimal) or not pressure_wall.is_finite() or pressure_wall < 0:
        raise ValueError('Engine must return a finite nonnegative pressure wall')
    required = decimal_exact(Fraction(pressure_wall) + Fraction(design.allowance))
    margin = None if design.selected_minimum_wall is None else decimal_exact(Fraction(design.selected_minimum_wall) - Fraction(required))
    status = 'calculated' if margin is None else 'wall_meets' if margin >= 0 else 'wall_below'
    return ClosureReview(status, request, pressure_wall, required, margin)
