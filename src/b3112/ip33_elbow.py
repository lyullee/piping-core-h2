"""Manufactured elbow design routes and curved-pipe external pressure."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from .ip32_external_pressure import BpvcEngine, ExternalPressureInput, ExternalPressureReview, review_external_pressure
from .ip33_pipe_bend import BendResult

@owned_record
@dataclass(frozen=True)
class ElbowEvidence:
    meets_ip31: bool | None = None
    b16_9_buttweld_trim: bool | None = None
    total_joint_offset_degrees: Decimal | None = None
    ip382_qualified: bool | None = None
    bend_design: BendResult | None = None

@owned_record
@dataclass(frozen=True)
class ElbowReview:
    status: str
    routes: tuple[str, ...]
    missing: tuple[str, ...] = ()
    clause: str = 'IP-3.3.2'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip33_elbow:32:20')

def _validate_elbow_bend(bend):
    """Check native structure and replay its original declared calculation."""
    from fractions import Fraction
    from .exact import decimal_display
    from .ip32_coefficient import CoefficientY
    from .ip32_straight_pipe import StraightPipeResult
    from .ip33_pipe_bend import BendWallCheck
    if type(bend) is not BendResult:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_elbow:44:25'))
    if type(bend.gradual_thickness_variation) not in (bool, type(None)) or type(bend.pdf_page) is not int or bend.pdf_page != _piping_reference_rc3('rc3:b3112.ip33_elbow:46:66') or (type(bend.clause) is not str) or (bend.clause != 'IP-3.3.1') or (type(bend.printed_page) is not str) or (bend.printed_page != '82') or (type(bend.figure) is not str) or (bend.figure != 'IP-3.3.1-1') or (type(bend.equations) is not tuple) or (bend.equations != (_piping_reference_rc3('rc3:b3112.ip33_elbow:50:71'), '3c', '3d', '3e')):
        raise ValueError('bend_design has invalid gradualness or source roles')
    tangent = bend.end_tangents
    if type(tangent) is not StraightPipeResult or type(tangent.pdf_page) is not int or tangent.pdf_page != _piping_reference_rc3('rc3:b3112.ip33_elbow:54:35') or (tangent.edition != 'B31.12-2014') or (type(tangent.clauses) is not tuple) or (tangent.clauses != ('IP-3.2(a)', 'IP-3.2.1')) or (type(tangent.equations) is not tuple) or (tangent.equations not in _piping_reference('b3112.ip33_elbow:54:80')) or (type(tangent.coefficient) is not CoefficientY):
        raise ValueError('bend tangents require the native straight-pipe result and source roles')
    tangent.coefficient.exact_value
    for name in ('pressure_ratio', 'allowance'):
        value = getattr(tangent, name)
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError('bend tangents require finite nonnegative Decimal quantities')
    for display, exact in _piping_reference('b3112.ip33_elbow:62:26'):
        value, authority = (getattr(tangent, display), getattr(tangent, exact))
        if (value is None) != (authority is None):
            raise ValueError('bend tangent exact and display quantities must be paired')
        if value is not None and (not isinstance(value, Decimal) or not value.is_finite() or type(authority) is not Fraction or (value != decimal_display(authority)) or (display != 'margin' and authority < 0)):
            raise ValueError('bend tangent display contradicts its exact quantity')
    if type(tangent.special_considerations) is not tuple or any((type(v) is not str or v not in ('pressure_ratio_above_0.385', 'design_wall_at_least_diameter_over_6') for v in tangent.special_considerations)):
        raise ValueError('bend tangent special considerations have invalid roles')
    if tangent.status == 'special_design_required':
        if not tangent.special_considerations or any((getattr(tangent, name) is not None for name in ('exact_pressure_design_wall', 'exact_required_minimum_wall', 'exact_margin'))):
            raise ValueError('special bend tangent cannot declare a completed wall calculation')
    else:
        required, pressure = (tangent.exact_required_minimum_wall, tangent.exact_pressure_design_wall)
        selected, margin = (tangent.exact_selected_minimum_wall, tangent.exact_margin)
        if required is None or pressure is None:
            raise ValueError('calculated bend tangents require their exact wall quantities')
        expected = 'calculated' if selected is None else 'wall_meets' if selected >= required else 'wall_below'
        if required < pressure or decimal_display(required - pressure) != tangent.allowance or tangent.special_considerations or (tangent.status != expected) or (margin != (None if selected is None else selected - required)):
            raise ValueError('bend tangent status or margin contradicts its exact quantities')
    if type(tangent.status) is not str:
        raise ValueError('bend tangent status must be a native string')
    checks = bend.midspan
    if type(checks) is not tuple or len(checks) != 3 or any((type(check) is not BendWallCheck or type(check.location) is not str for check in checks)) or ({check.location for check in checks} != {'intrados', 'extrados', 'sidewall'}):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_elbow:96:25'))
    for check in checks:
        if not isinstance(check.geometry_factor, Decimal) or not check.geometry_factor.is_finite() or check.geometry_factor <= _piping_reference_rc3('rc3:b3112.ip33_elbow:99:44') or (type(check.status) is not str):
            raise ValueError('bend check requires a positive finite geometry factor and native status')
        if check.location == 'sidewall' and check.geometry_factor != _piping_reference_rc3('rc3:b3112.ip33_elbow:101:69'):
            raise ValueError('bend sidewall geometry factor must be one')
        measured = check.measured_wall
        if measured is not None and (not isinstance(measured, Decimal) or not measured.is_finite() or measured <= 0):
            raise ValueError('bend measured wall must be a finite positive Decimal')
        if check.status == 'y_requires_review':
            if check.pressure_wall is not None or check.required_wall is not None:
                raise ValueError('pending bend Y must not declare calculated walls')
            continue
        if any((not isinstance(v, Decimal) or not v.is_finite() or v < 0 for v in (check.pressure_wall, check.required_wall))):
            raise ValueError('calculated bend checks require finite nonnegative wall displays')
        if check.required_wall < check.pressure_wall:
            raise ValueError('bend required wall cannot be below pressure wall')
        if measured is None:
            if check.status != 'calculated':
                raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_elbow:116:33'))
        elif check.status not in ('wall_meets', 'wall_below') or (check.status == 'wall_meets' and decimal_display(Fraction(measured)) < check.required_wall) or (check.status == 'wall_below' and decimal_display(Fraction(measured)) > check.required_wall):
            raise ValueError('bend wall status contradicts its supplied measurement')
    from .ip33_pipe_bend import validate_bend_calculation
    validate_bend_calculation(bend)

def review_manufactured_elbow(evidence: ElbowEvidence) -> ElbowReview:
    """Identify supported routes and retain unknown evidence explicitly."""
    if type(evidence) is not ElbowEvidence:
        raise ValueError('evidence must be a native ElbowEvidence')
    for name in ('meets_ip31', 'b16_9_buttweld_trim', 'ip382_qualified'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    offset = evidence.total_joint_offset_degrees
    if offset is not None and (not isinstance(offset, Decimal) or not offset.is_finite() or (not 0 <= offset < 180)):
        raise ValueError('total_joint_offset_degrees must be a Decimal in [0, 180)')
    if evidence.bend_design is not None:
        _validate_elbow_bend(evidence.bend_design)
    if evidence.meets_ip31:
        return ElbowReview('listed_route', ('IP-3.1',))
    if evidence.ip382_qualified:
        return ElbowReview('qualified_route', ('IP-3.8.2',))
    bend = evidence.bend_design
    if bend is not None and (bend.gradual_thickness_variation is True and bend.end_tangents.status == 'wall_meets' and ({check.location for check in bend.midspan} == {'intrados', 'extrados', 'sidewall'}) and all((check.status == 'wall_meets' for check in bend.midspan))):
        return ElbowReview('bend_design_route', ('IP-3.3.1',))
    if evidence.b16_9_buttweld_trim and offset is not None and (offset <= 3):
        return ElbowReview('trim_qualification_exception', ('GR-3.4.3(d)(6)',))
    missing = tuple((name for name in ('meets_ip31', 'ip382_qualified', 'bend_design', 'b16_9_buttweld_trim') if getattr(evidence, name) is None))
    if evidence.b16_9_buttweld_trim and offset is None:
        missing += ('total_joint_offset_degrees',)
    return ElbowReview('needs_evidence' if missing else 'route_unconfirmed', ('IP-3.8.2', 'IP-3.3.1', 'GR-3.4.3(d)(6)'), missing)

@owned_record
@dataclass(frozen=True)
class CurvedExternalPressureReview:
    calculation: ExternalPressureReview
    clause: str = 'IP-3.3.4'
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip33_elbow:167:20')

def review_curved_external_pressure(design: ExternalPressureInput, engine: BpvcEngine | None=None) -> CurvedExternalPressureReview:
    """See the public API and extraction documentation."""
    return CurvedExternalPressureReview(review_external_pressure(design, engine))

def validate_elbow_stored_case(case):
    """Replay the native elbow decision and its existing two linked source roles."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_manufactured_elbow':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), ElbowReview):
            raise ValueError('Elbow review is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') not in ('IP-3.3.2', 'GR-3.4.3') or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored elbow has invalid clause, provider, input or result roles')
    try:
        bound = signature(review_manufactured_elbow).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored elbow inputs do not match its callable') from exc
    evidence = bound.arguments['evidence']
    expected = review_manufactured_elbow(evidence)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored elbow review contradicts its declared inputs')

    def source_pages(lines, page):
        return isinstance(lines, (tuple, list)) and bool(lines) and all((isinstance(line, Mapping) and type(line.get('pdf_page')) is int and (line['pdf_page'] == page) for line in lines))
    if not source_pages(payload.get('source_lines'), 98):
        raise ValueError('Stored elbow lacks its IP-3.3.2 source page')
    groups = {_piping_reference_rc3('rc3:b3112.ip33_elbow:206:14'): ('IP-3.3.2', _piping_reference_rc3('rc3:b3112.ip33_elbow:206:55'))}
    if evidence.b16_9_buttweld_trim:
        groups['0bec1478b3595ba6c9b04ca1'] = ('GR-3.4.3', _piping_reference_rc3('rc3:b3112.ip33_elbow:208:58'))
    rows = payload.get('rule_evidence')
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored elbow has an incomplete linked rule set')
    seen = set()
    calculated = {name: getattr(expected, name) for name in ('status', 'routes', 'missing')}
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored elbow has the wrong linked rule identity')
        seen.add(key)
        clause, page = groups[key]
        if requirement.get('clause_id') != clause or not source_pages(requirement.get('sources'), page) or codec.dumps(row.get('calculated_values')) != codec.dumps(calculated):
            raise ValueError('Stored elbow linked source or values contradict its native review')
