"""Pressure-design routing for flanges and blind flanges under IP-3.6."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol
from fractions import Fraction
from .exact import decimal_exact

@owned_record
@dataclass(frozen=True)
class FlangeRoute:
    status: str
    reference: str
    clause: str = 'IP-3.6.1'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip36_flange:19:20')

def flange_route(*, listed_per_ip31: bool, gasket_outside_bolts: bool | None=None, solid_contact_outside_bolts: bool | None=None) -> FlangeRoute:
    """See the public API and extraction documentation."""
    if type(listed_per_ip31) is not bool or any((value is not None and type(value) is not bool for value in (gasket_outside_bolts, solid_contact_outside_bolts))):
        raise ValueError('Flange configuration flags must be boolean or unknown')
    if listed_per_ip31:
        return FlangeRoute('listed', 'IP-3.1')
    if solid_contact_outside_bolts is True:
        return FlangeRoute('external_design_recommended', 'BPVC VIII-1 Appendix Y', 'IP-3.6.1(c)')
    if solid_contact_outside_bolts is False:
        return FlangeRoute('external_design_available', 'BPVC VIII-1 Appendix 2', 'IP-3.6.1(b)')
    return FlangeRoute('needs_configuration', _piping_reference_rc3('rc3:b3112.ip36_flange:36:46'))

@owned_record
@dataclass(frozen=True)
class BlindFlangeInput:
    pressure: Decimal
    pressure_side: str
    allowable_stress: Decimal
    quality_factor: Decimal
    material_factor: Decimal
    allowance: Decimal
    bpvc_edition: str
    geometry_id: str
    selected_minimum_wall: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class BlindFlangeRequest:
    design: BlindFlangeInput
    effective_flange_stress: Decimal
    reference: str = _piping_reference_rc3('rc3:b3112.ip36_flange:58:21')

class BlindFlangeEngine(Protocol):

    def pressure_design_thickness(self, request: BlindFlangeRequest) -> Decimal:
        ...

@owned_record
@dataclass(frozen=True)
class BlindFlangeReview:
    status: str
    request: BlindFlangeRequest | None = None
    pressure_wall: Decimal | None = None
    required_wall: Decimal | None = None
    margin: Decimal | None = None
    clause: str = 'IP-3.6.2'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip36_flange:74:20')

def _validate_blind_flange_input(design=None, *, listed_per_ip31=False, ug34_applicable=True, pending_material=False):
    if type(listed_per_ip31) is not bool or type(ug34_applicable) is not bool:
        raise ValueError('Flange route flags must be boolean')
    if design is None:
        return
    if type(design) is not BlindFlangeInput:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip36_flange:83:25'))
    inactive = listed_per_ip31 or not ug34_applicable
    if not (inactive and design.pressure_side is None) and (type(design.pressure_side) is not str or design.pressure_side not in ('internal', 'external')):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip36_flange:87:25'))
    for name in ('geometry_id', 'bpvc_edition'):
        value = getattr(design, name)
        if inactive and value is None:
            continue
        if type(value) is not str or not value.strip():
            raise ValueError(f'{name} must be a nonempty native string')
    for name in _piping_reference('b3112.ip36_flange:92:16'):
        value = getattr(design, name)
        if value is None and (inactive or name == 'selected_minimum_wall' or (name == 'material_factor' and pending_material)):
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (value == 0 and name not in ('pressure', 'allowance')):
            raise ValueError(f'Invalid {name}')

def _prepare_blind_flange_request(design=None, *, listed_per_ip31=False, ug34_applicable=True):
    _validate_blind_flange_input(design, listed_per_ip31=listed_per_ip31, ug34_applicable=ug34_applicable)
    if listed_per_ip31:
        return (None, 'ip31_listed_route')
    if not ug34_applicable:
        return (None, 'ip382_qualification_path')
    if design is None:
        return (None, 'needs_design_inputs')
    stress = decimal_exact(Fraction(design.allowable_stress) * Fraction(design.quality_factor) * Fraction(design.material_factor))
    return (BlindFlangeRequest(design, stress), None)

def _validate_blind_flange_request(request):
    if type(request) is not BlindFlangeRequest:
        raise ValueError('request must be native BlindFlangeRequest')
    expected, _ = _prepare_blind_flange_request(request.design)
    if expected is None or type(request.reference) is not str or request.reference != expected.reference:
        raise ValueError('Blind flange request requires its design and UG-34 reference')
    if not isinstance(request.effective_flange_stress, Decimal) or not request.effective_flange_stress.is_finite() or request.effective_flange_stress != expected.effective_flange_stress:
        raise ValueError('Blind flange request effective stress differs from exact S*E*M')

def review_blind_flange(design: BlindFlangeInput | None=None, engine: BlindFlangeEngine | None=None, *, listed_per_ip31: bool=False, ug34_applicable: bool=True) -> BlindFlangeReview:
    """See the public API and extraction documentation."""
    request, route = _prepare_blind_flange_request(design, listed_per_ip31=listed_per_ip31, ug34_applicable=ug34_applicable)
    if engine is not None and (not callable(getattr(engine, 'pressure_design_thickness', None))):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip36_flange:133:25'))
    if route is not None:
        return BlindFlangeReview(route)
    if engine is None:
        return BlindFlangeReview('external_calculation_required', request)
    wall = engine.pressure_design_thickness(request)
    if not isinstance(wall, Decimal) or not wall.is_finite() or wall < 0:
        raise ValueError('Engine must return a finite nonnegative pressure wall')
    required = decimal_exact(Fraction(wall) + Fraction(design.allowance))
    margin = None if design.selected_minimum_wall is None else decimal_exact(Fraction(design.selected_minimum_wall) - Fraction(required))
    status = 'calculated' if margin is None else 'wall_meets' if margin >= 0 else 'wall_below'
    return BlindFlangeReview(status, request, wall, required, margin)
