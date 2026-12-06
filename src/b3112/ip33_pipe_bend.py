"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from .exact import decimal_display
from .ip32_straight_pipe import _validate_straight_pipe_input
from .ip32_straight_pipe import StraightPipeInput, StraightPipeResult, calculate_straight_pipe

@owned_record
@dataclass(frozen=True)
class BendWalls:
    intrados: Decimal | None = None
    extrados: Decimal | None = None
    sidewall: Decimal | None = None

@owned_record
@dataclass(frozen=True)
class BendWallCheck:
    location: str
    geometry_factor: Decimal
    pressure_wall: Decimal | None
    required_wall: Decimal | None
    measured_wall: Decimal | None
    status: str

@owned_record
@dataclass(frozen=True)
class BendResult:
    midspan: tuple[BendWallCheck, ...]
    end_tangents: StraightPipeResult
    gradual_thickness_variation: bool | None
    clause: str = 'IP-3.3.1'
    equations: tuple[str, ...] = (_piping_reference_rc3('rc3:b3112.ip33_pipe_bend:40:34'), '3c', '3d', '3e')
    pdf_page: int = _piping_reference_rc3('rc3:b3112.ip33_pipe_bend:41:20')
    printed_page: str = '82'
    figure: str = 'IP-3.3.1-1'
    design_input: StraightPipeInput | None = None
    centerline_radius: Decimal | None = None
    finished_walls: BendWalls | None = None
    tangent_equation: str | None = None

def _validate_pipe_bend_inputs(design: StraightPipeInput, *, centerline_radius: Decimal, finished_walls: BendWalls=BendWalls(), gradual_thickness_variation: bool | None=None, tangent_equation: str='3a', pending_fields=()):
    """Validate supplied geometry even when a selected source lookup is pending."""
    _validate_straight_pipe_input(design, pending_fields=pending_fields)
    if tangent_equation not in ('3a', '3b'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_pipe_bend:58:25'))
    if type(finished_walls) is not BendWalls:
        raise ValueError('finished_walls must be native BendWalls')
    if not isinstance(centerline_radius, Decimal) or not centerline_radius.is_finite():
        raise ValueError('centerline_radius must be a finite Decimal')
    if gradual_thickness_variation is not None and type(gradual_thickness_variation) is not bool:
        raise ValueError('gradual_thickness_variation must be bool or None')
    if 2 * Fraction(centerline_radius) <= Fraction(design.outside_diameter):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_pipe_bend:66:25'))
    for location in ('intrados', 'extrados', 'sidewall'):
        actual = getattr(finished_walls, location)
        if actual is not None and (not isinstance(actual, Decimal) or not actual.is_finite() or actual <= 0):
            raise ValueError(f'{location} wall must be a finite positive Decimal')

def calculate_pipe_bend(design: StraightPipeInput, *, centerline_radius: Decimal, finished_walls: BendWalls=BendWalls(), gradual_thickness_variation: bool | None=None, tangent_equation: str='3a') -> BendResult:
    """See the public API and extraction documentation."""
    _validate_pipe_bend_inputs(design, centerline_radius=centerline_radius, finished_walls=finished_walls, gradual_thickness_variation=gradual_thickness_variation, tangent_equation=tangent_equation)
    tangent = calculate_straight_pipe(design, equation=tangent_equation)
    diameter = Fraction(design.outside_diameter)
    k = 4 * Fraction(centerline_radius) / diameter
    stress = Fraction(design.allowable_stress) * Fraction(design.quality_factor) * Fraction(design.material_factor)
    pressure = Fraction(design.internal_gauge_pressure)
    allowance = sum((Fraction(v) for v in (design.mechanical_allowance, design.corrosion_allowance, design.erosion_allowance)))
    y = tangent.coefficient.exact_value
    checks = []
    for location, factor in (('intrados', (k - _piping_reference_rc3('rc3:b3112.ip33_pipe_bend:98:26')) / (k - _piping_reference_rc3('rc3:b3112.ip33_pipe_bend:98:36'))), ('extrados', (k + _piping_reference_rc3('rc3:b3112.ip33_pipe_bend:99:26')) / (k + _piping_reference_rc3('rc3:b3112.ip33_pipe_bend:99:36'))), ('sidewall', Fraction(_piping_reference_rc3('rc3:b3112.ip33_pipe_bend:100:30')))):
        actual = getattr(finished_walls, location)
        denominator = 2 * (stress / factor + pressure * y)
        if 6 * pressure >= denominator:
            checks.append(BendWallCheck(location, decimal_display(factor), None, None, actual, 'y_requires_review'))
            continue
        thickness = pressure * diameter / denominator
        required = thickness + allowance
        status = 'calculated' if actual is None else 'wall_meets' if Fraction(actual) >= required else 'wall_below'
        checks.append(BendWallCheck(location, decimal_display(factor), decimal_display(thickness), decimal_display(required), actual, status))
    return BendResult(tuple(checks), tangent, gradual_thickness_variation, design_input=design, centerline_radius=centerline_radius, finished_walls=finished_walls, tangent_equation=tangent_equation)

def validate_bend_calculation(result):
    """Replay a supplied bend from its original declared design and geometry.

    Legacy records without these inputs remain inspectable but cannot qualify
    a new elbow calculation. This proves software consistency, not material or
    measurement authority.
    """
    if type(result) is not BendResult:
        raise ValueError('Bend calculation requires a native BendResult')
    if any((getattr(result, name) is None for name in ('design_input', 'centerline_radius', 'finished_walls', 'tangent_equation'))):
        raise ValueError('Legacy/unbound bend lacks original calculation inputs; replay the producer inputs')
    expected = calculate_pipe_bend(result.design_input, centerline_radius=result.centerline_radius, finished_walls=result.finished_walls, gradual_thickness_variation=result.gradual_thickness_variation, tangent_equation=result.tangent_equation)
    from .codec import native_codec
    codec = native_codec()
    if codec.dumps(result) != codec.dumps(expected):
        raise ValueError('Bend result contradicts original pressure/geometry/material/wall/tangent inputs')

def validate_bend_stored_case(case, release, project_id):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    from dataclasses import replace
    from inspect import signature
    from .codec import native_codec
    from .exact import decimal_exact
    from .snapshot import Snapshot
    if case.get('wrapper') != 'review_ip_pipe_bend':
        return
    values = case.get('inputs')
    args = case.get('args', ())
    payload = case.get('result')
    if case.get('clause_id') != 'IP-3.3.1' or case.get('provider_bindings') or (not isinstance(values, Mapping)) or (not isinstance(args, (list, tuple))) or (not isinstance(payload, Mapping)) or ('review' not in payload):
        raise ValueError('Stored bend producer has invalid operation/input/result roles')
    try:
        bound = signature(Snapshot.review_ip_pipe_bend).bind(None, *args, **values)
        bound.apply_defaults()
        call = bound.arguments
        design = call['design']
        options = call['inputs']
        table = call['performance_table']
        evidence = call['performance_inputs']
        signature(calculate_pipe_bend).bind(design, **options)
    except TypeError as exc:
        raise ValueError('Stored bend inputs do not bind the producer') from exc
    if (table is None) != (evidence is None):
        raise ValueError('Stored bend performance input roles are incomplete')
    _validate_pipe_bend_inputs(design, **options, pending_fields=('material_factor',) if table is not None else ())
    if table is not None:
        if call['pressure_unit'] != 'psig' or not isinstance(evidence, Mapping):
            raise ValueError('Stored bend performance lookup requires psig and native inputs')
        performance = payload.get('performance_review')
        if not isinstance(performance, Mapping):
            raise ValueError('Stored bend lacks its performance review')
        from .performance_binding import validate_stored_case as validate_performance
        performance_inputs = dict(table_label=table, part='IP', design_temperature=design.temperature, design_pressure_psig=design.internal_gauge_pressure, **evidence)
        validate_performance(dict(wrapper='review_material_performance', inputs=performance_inputs, args=(), result=performance), release, project_id)
        basis = performance.get('basis')
        if basis is None:
            if payload['review'] is not None or payload.get('status') != performance.get('status'):
                raise ValueError('Pending bend performance cannot supply a completed bend')
            return
        from .pl371_pressure import PipelinePerformanceBasis
        if type(basis) is not PipelinePerformanceBasis or basis.table_label != table or payload['performance_review'].get('status') != 'table_conditions_met':
            raise ValueError('Stored bend performance basis has the wrong native table/result role')
        design = replace(design, material_factor=decimal_exact(basis.value))
    elif 'performance_review' in payload:
        raise ValueError('Stored bend has an unrequested performance review')
    expected = calculate_pipe_bend(design, **options)
    actual = payload['review']
    if type(actual) is not BendResult:
        raise ValueError('Stored bend lacks its native result')
    basis_names = ('design_input', 'centerline_radius', 'finished_walls', 'tangent_equation')
    if all((getattr(actual, name) is None for name in basis_names)):
        expected = replace(expected, **dict.fromkeys(basis_names))
    codec = native_codec()
    if codec.dumps(actual) != codec.dumps(expected):
        raise ValueError('Stored bend result disagrees with its original producer request')
