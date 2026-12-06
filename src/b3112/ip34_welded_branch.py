"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, fields
from decimal import Decimal
from fractions import Fraction
from collections.abc import Mapping
from .ip34_branch_route import BranchInput, review_branch_route
from .evaluation import Evaluation, CheckResult, boolean_status
from .exact import decimal_display, decimal_exact
from .interval import Interval, sin_degrees

@owned_record
@dataclass(frozen=True)
class AddedMetal:
    """See the public API and extraction documentation."""
    area: Decimal
    allowable_stress: Decimal

@owned_record
@dataclass(frozen=True)
class ReinforcementInput:
    branch: BranchInput
    branch_wall: Decimal
    run_pressure_wall: Decimal
    branch_pressure_wall: Decimal
    allowance: Decimal
    run_allowable_stress: Decimal
    branch_allowable_stress: Decimal
    added_metal: tuple[AddedMetal, ...] = ()
    ring_thickness: Decimal = Decimal(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:37:38'))
    effective_opening: Decimal | None = None
    external_pressure: bool = False

@owned_record
@dataclass(frozen=True)
class ReinforcementResult:
    opening: Decimal
    zone_half_width: Decimal
    zone_height: Decimal
    required_area: Decimal
    run_area: Decimal
    branch_area: Decimal
    added_area: Decimal
    margin: Decimal
    wall_deficiencies: tuple[str, ...]
    clause: str = 'IP-3.4.2'
    pdf_pages: tuple[int, ...] = _piping_reference('b3112.ip34_welded_branch:53:33')
    opening_basis: str | None = None
    run_pressure_wall: Decimal | None = None
    branch_pressure_wall: Decimal | None = None
    area_comparison: bool | None = None
    numeric_method: str | None = None
    numeric_precision: int | None = None
    numeric_bounds: tuple[tuple[str, Decimal, Decimal], ...] = ()
    numeric_pending: tuple[str, ...] = ()

    def __post_init__(self):
        values = _piping_reference('b3112.ip34_welded_branch:64:15')
        if any((not isinstance(getattr(self, name), Decimal) or not getattr(self, name).is_finite() for name in values)):
            raise ValueError('Reinforcement result requires finite Decimal display values')
        deficiencies = tuple(self.wall_deficiencies)
        if len(set(deficiencies)) != len(deficiencies) or any((name not in ('run', 'branch') for name in deficiencies)):
            raise ValueError('Invalid wall deficiency inventory')
        object.__setattr__(self, 'wall_deficiencies', deficiencies)
        bounds = tuple((tuple(row) for row in self.numeric_bounds))
        pending = tuple(self.numeric_pending)
        object.__setattr__(self, 'numeric_bounds', bounds)
        object.__setattr__(self, 'numeric_pending', pending)
        if any((not isinstance(item, str) or not item.strip() for item in pending)):
            raise ValueError('Invalid numeric pending reason')
        if self.area_comparison is not None and type(self.area_comparison) is not bool:
            raise ValueError('area_comparison requires bool or None')
        if self.numeric_method is None:
            if self.area_comparison is not None or self.numeric_precision is not None or bounds or pending:
                raise ValueError('Numeric evidence requires a named method')
        elif self.numeric_method == 'exact_rational':
            if self.area_comparison is None or self.numeric_precision is not None or bounds or pending:
                raise ValueError('Exact rational comparison must be resolved')
        elif self.numeric_method == 'outward_decimal_intervals':
            if type(self.numeric_precision) is not int or self.numeric_precision < 1:
                raise ValueError('Interval comparison requires positive precision')
            if len(bounds) != len(values) or any((len(row) != 3 for row in bounds)) or {row[0] for row in bounds} != set(values):
                raise ValueError('Interval evidence must cover all calculated values')
            if any((not isinstance(v, Decimal) or not v.is_finite() for row in bounds for v in row[1:])) or any((row[1] > row[2] for row in bounds)):
                raise ValueError('Invalid outward numeric bounds')
            low, high = next((row[1:] for row in bounds if row[0] == 'margin'))
            if self.area_comparison is True and low < 0 or (self.area_comparison is False and high >= 0) or (self.area_comparison is None and (not pending)):
                raise ValueError('Area comparison contradicts its interval evidence')
        else:
            raise ValueError('Unknown reinforcement numeric method')

    @property
    def area_meets(self) -> bool | None:
        if self.wall_deficiencies:
            return False
        return self.area_comparison if self.numeric_method is not None else self.margin >= 0

    def evaluate_area(self, target_id):
        """Scope this numeric check; supplied metal eligibility remains a separate obligation."""
        valid = all((isinstance(v, Decimal) and v.is_finite() for v in (self.required_area, self.run_area, self.branch_area, self.added_area, self.margin)))
        if not valid:
            check = CheckResult(target_id, 'area_balance', 'error', 'Area result requires finite Decimal values.')
        else:
            comparison = self.area_meets
            if self.numeric_method is None and comparison is True:
                comparison = None
            reason = 'A legacy display result has no exact numerical comparison evidence.' if self.numeric_method is None else 'Numerical bounds do not yet establish the area/geometry comparison.'
            check = CheckResult(target_id, 'area_balance', boolean_status(comparison), reason if comparison is None else '', evidence={'margin': self.margin, 'wall_deficiencies': tuple(self.wall_deficiencies), 'opening_basis': self.opening_basis, 'added_metal_eligibility': 'not_evaluated', 'numeric_method': self.numeric_method, 'numeric_precision': self.numeric_precision, 'numeric_bounds': self.numeric_bounds, 'numeric_pending': self.numeric_pending})
        return Evaluation('IP-3.4.2_supplied_reinforcement_area', (target_id,), (check,))

def _validate_reinforcement_request(request):
    """Retain constructor/wire compatibility while guarding native input roles."""
    if type(request) is not ReinforcementInput:
        raise ValueError('request must be a native ReinforcementInput')
    if type(request.branch) is not BranchInput:
        raise ValueError('branch must be a native BranchInput')
    if not isinstance(request.added_metal, (tuple, list, set, frozenset)):
        raise ValueError('added_metal requires an explicit native metal inventory')
    if any((type(metal) is not AddedMetal for metal in request.added_metal)):
        raise ValueError('added_metal requires native AddedMetal records')
    for field in fields(request):
        if field.name in {'branch', 'added_metal', 'external_pressure'}:
            continue
        value = getattr(request, field.name)
        if value is None and field.name == 'effective_opening':
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{field.name} must be a finite nonnegative Decimal')
    if min(request.run_allowable_stress, request.branch_allowable_stress) <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:142:25'))
    if type(request.external_pressure) is not bool:
        raise ValueError('external_pressure must be bool')
    for metal in request.added_metal:
        if not isinstance(metal.area, Decimal) or not metal.area.is_finite() or metal.area < 0 or (not isinstance(metal.allowable_stress, Decimal)) or (not metal.allowable_stress.is_finite()) or (metal.allowable_stress <= 0):
            raise ValueError('Added metal requires nonnegative area and positive allowable stress')

def _reinforcement_display(interval):
    """Round the exact midpoint once; decisions continue to use outward bounds."""
    return decimal_display((Fraction(interval.lower) + Fraction(interval.upper)) / 2)

def calculate_reinforcement(request: ReinforcementInput) -> ReinforcementResult:
    """See the public API and extraction documentation."""
    return _calculate_reinforcement(request)

def _zone_half_width(opening, branch_net, run_net, run_od, number, minimum, maximum):
    return minimum(number(run_od), maximum(opening, number(branch_net + run_net) + opening / 2))

def reinforcement_zone_limits(request):
    """Exact/bounded zone lengths for consumers; Decimal displays are not limits."""
    result = calculate_reinforcement(request)
    branch_net = Fraction(request.branch_wall) - Fraction(request.allowance)
    run_net = Fraction(request.branch.run_wall) - Fraction(request.allowance)
    height = min(Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:177:24'), _piping_reference_rc3('rc3:b3112.ip34_welded_branch:177:26')) * run_net, Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:177:46'), _piping_reference_rc3('rc3:b3112.ip34_welded_branch:177:48')) * branch_net + Fraction(request.ring_thickness))
    if request.branch.angle_degrees == 90:
        opening = Fraction(request.effective_opening) if request.effective_opening is not None else Fraction(request.branch.branch_od) - 2 * branch_net
        width = _zone_half_width(opening, branch_net, run_net, Fraction(request.branch.run_od), Fraction, min, max)
        bounds = (width, width)
    else:
        bounds = next(((Fraction(lo), Fraction(hi)) for name, lo, hi in result.numeric_bounds if name == 'zone_half_width'))
    return dict(half_width=bounds, height=(height, height), depth=(run_net, run_net))

def _calculate_reinforcement(request, *, exact_pressure_walls=None):
    """Use exact calculated walls while retaining legacy Decimal display fields."""
    _validate_reinforcement_request(request)
    branch = request.branch
    route = review_branch_route(branch)
    if route.status not in {'reinforcement_review', 'inherent_strength'}:
        raise ValueError(f"{_piping_reference_rc3('rc3:b3112.ip34_welded_branch:194:27:f0')}{route.fields}")
    for field in fields(request):
        if field.name in {'branch', 'added_metal', 'external_pressure'}:
            continue
        value = getattr(request, field.name)
        if value is None and field.name == 'effective_opening':
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{field.name} must be a finite nonnegative Decimal')
    if type(request.external_pressure) is not bool:
        raise ValueError('external_pressure must be bool')
    if min(request.run_allowable_stress, request.branch_allowable_stress) <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:206:25'))
    for metal in request.added_metal:
        if not isinstance(metal.area, Decimal) or not metal.area.is_finite() or metal.area < 0 or (not isinstance(metal.allowable_stress, Decimal)) or (not metal.allowable_stress.is_finite()) or (metal.allowable_stress <= 0):
            raise ValueError('Added metal requires nonnegative area and positive allowable stress')
    branch_net = Fraction(request.branch_wall) - Fraction(request.allowance)
    run_net = Fraction(branch.run_wall) - Fraction(request.allowance)
    if min(branch_net, run_net) <= 0:
        raise ValueError('Wall thicknesses must exceed the allowance')
    if 2 * Fraction(request.branch_wall) >= Fraction(branch.branch_od) or 2 * Fraction(branch.run_wall) >= Fraction(branch.run_od):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:217:25'))
    pressure_walls = {name: Fraction(getattr(request, name)) for name in ('run_pressure_wall', 'branch_pressure_wall')}
    overrides = {} if exact_pressure_walls is None else exact_pressure_walls
    if not isinstance(overrides, Mapping) or set(overrides) - set(pressure_walls):
        raise ValueError('Unknown exact pressure-wall role')
    for name, value in overrides.items():
        if type(value) is not Fraction or value < 0 or decimal_display(value) != getattr(request, name):
            raise ValueError('Exact pressure wall must match its declared display and role')
        pressure_walls[name] = value
    run_excess = run_net - pressure_walls['run_pressure_wall']
    branch_excess = branch_net - pressure_walls['branch_pressure_wall']
    deficiencies = tuple((name for name, value in (('run', run_excess), ('branch', branch_excess)) if value < 0))
    height = min(Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:228:24'), _piping_reference_rc3('rc3:b3112.ip34_welded_branch:228:26')) * run_net, Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:228:46'), _piping_reference_rc3('rc3:b3112.ip34_welded_branch:228:48')) * branch_net + Fraction(request.ring_thickness))
    stress_ratio = min(Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:229:30')), Fraction(request.branch_allowable_stress) / Fraction(request.run_allowable_stress))
    added = sum((Fraction(m.area) * min(Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:230:45')), Fraction(m.allowable_stress) / Fraction(request.run_allowable_stress)) for m in request.added_metal), Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:231:54')))
    opening_basis = 'supplied' if request.effective_opening is not None else 'projected_branch_inside_diameter'

    def compute(sine, number, minimum, maximum):
        opening = number(request.effective_opening) if request.effective_opening is not None else number(Fraction(branch.branch_od) - 2 * branch_net) / sine
        width = _zone_half_width(opening, branch_net, run_net, Fraction(branch.run_od), number, minimum, maximum)
        required = number(pressure_walls['run_pressure_wall']) * opening * (2 - sine) / (2 if request.external_pressure else 1)
        run_area = (2 * width - opening) * run_excess
        branch_area = number(2 * height * branch_excess * stress_ratio) / sine
        added_area = number(added)
        return dict(opening=opening, zone_half_width=width, zone_height=number(height), required_area=required, run_area=run_area, branch_area=branch_area, added_area=added_area, margin=run_area + branch_area + added_area - required)
    if branch.angle_degrees == 90:
        values = compute(Fraction(_piping_reference_rc3('rc3:b3112.ip34_welded_branch:245:32')), Fraction, min, max)
        if not 0 < values['opening'] <= Fraction(branch.run_od):
            raise ValueError('Effective opening is outside the reinforcement geometry')
        comparison = values['margin'] >= 0
        display = {name: decimal_display(value) for name, value in values.items()}
        return ReinforcementResult(**display, wall_deficiencies=deficiencies, opening_basis=opening_basis, run_pressure_wall=request.run_pressure_wall, branch_pressure_wall=request.branch_pressure_wall, area_comparison=comparison, numeric_method='exact_rational')
    digits = max((len(value.as_tuple().digits) for value in (branch.angle_degrees, branch.run_od, branch.run_wall, branch.branch_od, request.branch_wall, request.run_pressure_wall, request.branch_pressure_wall, request.allowance, request.run_allowable_stress, request.branch_allowable_stress, request.ring_thickness, *(v for m in request.added_metal for v in (m.area, m.allowable_stress)), *((request.effective_opening,) if request.effective_opening is not None else ()))))
    initial = max(60, digits + 20)
    if overrides:
        exact_digits = max((max(value.numerator.bit_length(), value.denominator.bit_length()) * 30103 // 100000 + 1 for value in overrides.values()))
        initial = max(initial, exact_digits + 20)
    for precision in (initial, initial * _piping_reference_rc3('rc3:b3112.ip34_welded_branch:263:38'), initial * _piping_reference_rc3('rc3:b3112.ip34_welded_branch:263:48')):

        def number(value):
            return Interval.rational(value, precision=precision)

        def minimum(a, b):
            return Interval(min(a.lower, b.lower), min(a.upper, b.upper), precision=precision)

        def maximum(a, b):
            return Interval(max(a.lower, b.lower), max(a.upper, b.upper), precision=precision)
        values = compute(sin_degrees(branch.angle_degrees, precision=precision), number, minimum, maximum)
        opening = values['opening']
        if opening.upper <= 0 or opening.lower > branch.run_od:
            raise ValueError('Effective opening is outside the reinforcement geometry')
        geometry = opening.lower > _piping_reference_rc3('rc3:b3112.ip34_welded_branch:271:31') and opening.upper <= branch.run_od
        comparison = number(0).le(values['margin']) if geometry else None
        if comparison is not None:
            break
    pending = (() if geometry else ('opening_geometry_boundary',)) + (() if comparison is not None else ('area_numeric_boundary',))
    return ReinforcementResult(**{name: _reinforcement_display(value) for name, value in values.items()}, wall_deficiencies=deficiencies, opening_basis=opening_basis, run_pressure_wall=request.run_pressure_wall, branch_pressure_wall=request.branch_pressure_wall, area_comparison=comparison, numeric_method='outward_decimal_intervals', numeric_precision=precision, numeric_bounds=tuple(((name, value.lower, value.upper) for name, value in values.items())), numeric_pending=pending)

def _prepare_pressure_walls(request, *, run_pressure_wall_calculation=None, branch_pressure_wall_calculation=None, run_weld_strength_reduction_factor=None, branch_weld_strength_reduction_factor=None, run_joint_factor_inputs=None, branch_joint_factor_inputs=None, joint_factor_lookup):
    """Apply the existing member wall calculations to a validated native request."""
    from dataclasses import replace
    from .ip32_straight_pipe import calculate_straight_pipe, StraightPipeInput
    _validate_reinforcement_request(request)
    calculated_walls = {}
    straight_pipe_reviews = {}
    base_quality_factors = {}
    applied_quality_factors = {}
    joint_factor_reviews = {}
    for member, calculation, diameter, reduction, joint_inputs in (('run', run_pressure_wall_calculation, request.branch.run_od, run_weld_strength_reduction_factor, run_joint_factor_inputs), ('branch', branch_pressure_wall_calculation, request.branch.branch_od, branch_weld_strength_reduction_factor, branch_joint_factor_inputs)):
        if calculation is None:
            if reduction is not None:
                raise ValueError(f'{member} weld strength factor requires straight pipe inputs')
            if joint_inputs is not None:
                raise ValueError(f'{member} joint factor lookup requires straight pipe inputs')
            continue
        if type(calculation) is not StraightPipeInput:
            raise ValueError(f'{member} calculation requires native StraightPipeInput')
        raw_quality = calculation.quality_factor
        if not isinstance(raw_quality, Decimal) or not raw_quality.is_finite() or (not 0 < raw_quality <= 1):
            raise ValueError(f"{member}{_piping_reference_rc3('rc3:b3112.ip34_welded_branch:310:39:f1')}")
        if request.external_pressure:
            raise ValueError('Straight pipe internal pressure calculations cannot supply external pressure walls')
        if calculation.outside_diameter != diameter:
            raise ValueError(f'{member} straight pipe diameter must match the reinforcement geometry')
        from decimal import Context, localcontext
        if joint_inputs is not None:
            joint = joint_factor_lookup(**joint_inputs)
            factor = joint['factor']
            if factor is None:
                raise ValueError(f"{member} IX-3A joint factor could not be established: {joint['status']}")
            calculation = replace(calculation, quality_factor=decimal_exact(Fraction(factor)))
            joint_factor_reviews[member] = joint
        quality = calculation.quality_factor
        if not isinstance(quality, Decimal) or not quality.is_finite() or (not 0 < quality <= 1):
            raise ValueError(f"{member}{_piping_reference_rc3('rc3:b3112.ip34_welded_branch:325:39:f1')}")
        base_quality_factors[member] = quality
        if reduction is not None:
            if not isinstance(reduction, Decimal) or not reduction.is_finite() or (not 0 < reduction <= 1):
                raise ValueError(f'{member} weld strength factor must be a Decimal in (0, 1]')
            calculation = replace(calculation, quality_factor=decimal_exact(Fraction(calculation.quality_factor) * Fraction(reduction)))
        wall = calculate_straight_pipe(calculation)
        if wall.pressure_design_wall is None:
            raise ValueError(f'{member} requires a separately established pressure design wall')
        calculated_walls[f'{member}_pressure_wall'] = wall.pressure_design_wall
        straight_pipe_reviews[member] = wall
        applied_quality_factors[member] = calculation.quality_factor
    applied_request = replace(request, **calculated_walls) if calculated_walls else request
    return (applied_request, calculated_walls, straight_pipe_reviews, base_quality_factors, applied_quality_factors, joint_factor_reviews)

def _exact_calculated_pressure_walls(reviews):
    result = {}
    for member, review in reviews.items():
        value = review.exact_pressure_design_wall
        if type(value) is not Fraction or value < 0:
            raise ValueError('Calculated pressure wall lacks its exact native value')
        result[member + '_pressure_wall'] = value
    return result

def validate_welded_branch_stored_case(case, release=None, project_id=None):
    """Replay the declared native branch, wall calculations, findings and sources.

    Embedded IX-3A candidates are checked for internal consistency. Their source
    authority and complete catalog selection still require trusted G1 evidence.
    """
    from collections.abc import Mapping
    from dataclasses import replace
    from inspect import signature
    from .codec import native_codec
    from .snapshot import Snapshot
    from .gr52_operations import _work_control_finding
    from .ip229_basic_quality import review_basic_factor
    wrapper = case.get('wrapper')
    if wrapper not in ('review_ip_branch_reinforcement', 'review_ip_branch_external_pressure'):
        return
    external = wrapper == 'review_ip_branch_external_pressure'
    payload, values, args = (case.get('result'), case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != ('IP-3.4.5' if external else 'IP-3.4.2') or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored reinforcement has invalid operation, input or result roles')
    try:
        bound = signature(Snapshot.review_ip_branch_reinforcement).bind(None, *args, **values)
    except TypeError as exc:
        raise ValueError('Stored reinforcement does not match the callable') from exc
    bound.apply_defaults()
    inputs = bound.arguments
    request = inputs['request']
    _validate_reinforcement_request(request)
    if external:
        request = replace(request, external_pressure=True)
    basis = payload.get('pressure_wall_basis')
    if not external and (not isinstance(basis, Mapping)):
        raise ValueError('Stored reinforcement has no pressure-wall basis')
    codec = native_codec()
    equal = lambda left, right: codec.dumps(left) == codec.dumps(right)
    expected_lookups = iter(((member, inputs[member + '_joint_factor_inputs']) for member in ('run', 'branch') if inputs[member + '_joint_factor_inputs'] is not None))

    def joint_lookup(**lookup):
        member, declared = next(expected_lookups)
        if not equal(lookup, declared):
            raise ValueError('Stored joint lookup differs from its declared request')
        reviews = basis.get('joint_factor_reviews') if isinstance(basis, Mapping) else None
        result = reviews.get(member) if isinstance(reviews, Mapping) else None
        candidates = result.get('candidates') if isinstance(result, Mapping) else None
        if not isinstance(candidates, (tuple, list)) or len(candidates) != 1:
            raise ValueError('Stored reinforcement requires one declared IX-3A candidate')
        row = candidates[0]
        if not isinstance(row, Mapping) or row.get('table_label') != 'IX-3A' or type(row.get('pdf_page')) is not int or (row['pdf_page'] not in _piping_reference('b3112.ip34_welded_branch:397:82')) or any((row.get(key) != lookup.get(key) for key in ('organization', 'specification'))) or (lookup.get('material_family') is not None and row.get('material_family') != lookup['material_family']):
            raise ValueError('Stored joint candidate has the wrong declared identity')
        recalculated = review_basic_factor(candidates, **{key: lookup[key] for key in ('description', 'designation', 'evidence', 'full_interval_records') if key in lookup})
        if any((not equal(result.get(key), value) for key, value in recalculated.items())):
            raise ValueError('Stored joint factor contradicts its candidate and evidence')
        return result
    wall_keys = _piping_reference('b3112.ip34_welded_branch:407:16')
    applied_request, calculated, straight, base_quality, applied_quality, joints = _prepare_pressure_walls(request, **{key: inputs[key] for key in wall_keys}, joint_factor_lookup=joint_lookup)
    exact_walls = _exact_calculated_pressure_walls(straight)
    expected = _calculate_reinforcement(applied_request, exact_pressure_walls=exact_walls)
    if not equal(payload.get('review'), expected):
        raise ValueError('Stored reinforcement review contradicts its declared inputs')
    findings = tuple((_work_control_finding(field, 'IP-3.4.2', request.ring_thickness > 0, inputs[field], page=102) for field in ('ring_width_constant', 'vent_hole_per_gr349g')))
    findings += (_work_control_finding('reinforcement_material_compatible', 'IP-3.4.2', inputs['reinforcement_material_differs'], inputs['reinforcement_material_compatible'], page=_piping_reference_rc3('rc3:b3112.ip34_welded_branch:419:112')),)
    if not equal(payload.get('findings'), findings):
        raise ValueError('Stored reinforcement findings contradict their declared evidence')
    intersects, seamless = (inputs['branch_intersects_run_longitudinal_weld'], inputs['run_is_seamless'])
    if any((value is not None and type(value) is not bool for value in (intersects, seamless))):
        raise ValueError('Stored weld intersection and seamless roles require bool or None')
    if intersects and seamless:
        raise ValueError('A seamless run cannot have an intersecting longitudinal weld')
    stress_basis = 'S_permitted' if seamless else {True: 'SEW_required', False: 'S_permitted', None: 'intersection_evidence_required'}[intersects]

    def source_pages(rows, pages):
        return isinstance(rows, (tuple, list)) and bool(rows) and all((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] in pages) for row in rows)) and ({row['pdf_page'] for row in rows} == pages)
    if external:
        lines = payload.get('source_lines')
        if not isinstance(lines, Mapping) or set(lines) != {'IP-3.4.2', 'IP-3.4.5'} or (not source_pages(lines['IP-3.4.5'], {_piping_reference_rc3('rc3:b3112.ip34_welded_branch:437:56')})):
            raise ValueError('Stored external branch lacks its applicable source')
        lines = lines['IP-3.4.2']
        if not equal(payload.get('applied_pressure_walls'), {'run': request.run_pressure_wall, 'branch': request.branch_pressure_wall}):
            raise ValueError('Stored external branch pressure walls contradict the request')
    if not external or isinstance(basis, Mapping):
        if not external:
            lines = payload.get('source_lines')
        requirement = basis.get('requirement')
        if not isinstance(requirement, Mapping) or requirement.get('id') != 'ab757c366f0ccc1d2e15aafa' or requirement.get('clause_id') != 'IP-3.4.2' or (not source_pages(requirement.get('sources'), {_piping_reference_rc3('rc3:b3112.ip34_welded_branch:446:111')})):
            raise ValueError('Stored pressure-wall basis has the wrong source identity')
        expected_basis = dict(requirement=requirement, run_stress_basis=stress_basis, weld_joint_quality_reference='IX-3A', weld_strength_reduction_reference='IP-2.2.10(a)', branch_stress_basis='SEW_required', calculated_pressure_walls=calculated, straight_pipe_reviews=straight, base_quality_factors=base_quality, applied_quality_factors=applied_quality, joint_factor_reviews=joints, weld_strength_reduction_factors={member: inputs[member + '_weld_strength_reduction_factor'] for member in ('run', 'branch') if inputs[member + '_weld_strength_reduction_factor'] is not None}, straight_pipe_inputs={member: inputs[member + '_pressure_wall_calculation'] for member in ('run', 'branch') if inputs[member + '_pressure_wall_calculation'] is not None}, supplied_run_pressure_wall=request.run_pressure_wall, supplied_branch_pressure_wall=request.branch_pressure_wall, applied_run_pressure_wall=applied_request.run_pressure_wall, applied_branch_pressure_wall=applied_request.branch_pressure_wall)
        if 'exact_calculated_pressure_walls' in basis or 'pressure_wall_transport' in basis:
            expected_basis.update(exact_calculated_pressure_walls=exact_walls, pressure_wall_transport='exact_fraction/1')
        if not equal(basis, expected_basis):
            raise ValueError('Stored pressure-wall basis contradicts its original calculations')
    from .branch_binding import assess_branch, request_binding
    request_binding(wrapper, values, args, project_id=project_id, source_release=release, resolved=True)
    declared_basis = inputs.get('reinforcement_basis')
    if 'branch_assessment' in payload:
        if declared_basis is not None and (not isinstance(basis, Mapping)):
            raise ValueError('Stored identified reinforcement has no pressure-wall basis')
        expected_assessment = assess_branch(request, expected, basis, declared_basis, release=release, work_controls={name: inputs[name] for name in ('ring_width_constant', 'vent_hole_per_gr349g', 'reinforcement_material_differs', 'reinforcement_material_compatible')})
        if not equal(payload['branch_assessment'], expected_assessment):
            raise ValueError('Stored branch assessment contradicts its declared evidence')
    elif declared_basis is not None:
        raise ValueError('Stored branch basis has no assessment')
    if not source_pages(lines, _piping_reference('b3112.ip34_welded_branch:479:31')):
        raise ValueError('Stored reinforcement lacks its applicable source pages')
    geometry = {}
    for name, start, end in _piping_reference('b3112.ip34_welded_branch:482:28'):
        geometry[name] = [row for row in lines if row['pdf_page'] == _piping_reference_rc3('rc3:b3112.ip34_welded_branch:483:67') and row['bbox'][0] < 200 and (start <= row['bbox'][1] < end)]
        if not geometry[name]:
            raise ValueError('Stored reinforcement lacks positioned geometry definitions')
    if not equal(payload.get('source_geometry_lines'), geometry):
        raise ValueError('Stored reinforcement geometry sources contradict the clause')
    equations = payload.get('source_equation_candidates')
    regions = _piping_reference('b3112.ip34_welded_branch:489:14')
    if not isinstance(equations, (tuple, list)) or len(equations) != 4:
        raise ValueError('Stored reinforcement lacks its four source equations')
    seen = set()
    for equation in equations:
        label = equation.get('equation_label') if isinstance(equation, Mapping) else None
        if type(label) is not str or label not in regions or label in seen or (type(equation.get('pdf_page')) is not int) or (equation['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_welded_branch:496:86')) or (equation.get('clause_id') != 'IP-3.4.2') or (equation.get('region_ids') != [regions[label]]):
            raise ValueError('Stored reinforcement has the wrong equation identity')
        seen.add(label)
        actual = equation.get('regions')
        if not isinstance(actual, (tuple, list)) or len(actual) != 1 or (not isinstance(actual[0], Mapping)) or (actual[0].get('id') != regions[label]) or (type(actual[0].get('pdf_page')) is not int) or (actual[0]['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_welded_branch:503:42')) or (not actual[0].get('bbox')):
            raise ValueError('Stored reinforcement lacks its equation region')
    groups = _piping_reference('b3112.ip34_welded_branch:505:13')
    linked = {key: (page, 'IP-3.4.2', {'calculated_values': {name: getattr(expected, name) for name in names}}) for key, (page, names) in groups.items()}
    linked['baaa6ac9c2742640a0569e0b'] = (_piping_reference_rc3('rc3:b3112.ip34_welded_branch:508:42'), 'IP-3.4.2', {'findings': findings[:_piping_reference_rc3('rc3:b3112.ip34_welded_branch:508:79')]})
    linked['d4dd0abb0af710f2c76bc7af'] = (_piping_reference_rc3('rc3:b3112.ip34_welded_branch:509:42'), 'IP-3.4.2', {'findings': findings[_piping_reference_rc3('rc3:b3112.ip34_welded_branch:509:78'):]})
    if not request.external_pressure:
        linked['ab757c366f0ccc1d2e15aafa'] = (_piping_reference_rc3('rc3:b3112.ip34_welded_branch:511:46'), 'IP-3.4.2', {'calculated_values': {name: expected_basis[name] for name in ('run_stress_basis', 'branch_stress_basis', 'applied_run_pressure_wall', 'applied_branch_pressure_wall')}})
    if external:
        linked['cd8c7af41b268264ef1f9d44'] = (_piping_reference_rc3('rc3:b3112.ip34_welded_branch:514:46'), 'IP-3.4.5', {'calculated_values': {**{name: getattr(expected, name) for name in ('required_area', 'margin', 'area_meets')}, 'run': request.run_pressure_wall, 'branch': request.branch_pressure_wall}})
    rows = payload.get('rule_evidence')
    if not isinstance(rows, (tuple, list)) or len(rows) != len(linked):
        raise ValueError('Stored reinforcement has an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if type(key) is not str or key not in linked or key in seen:
            raise ValueError('Stored reinforcement has the wrong linked requirement identity')
        seen.add(key)
        page, clause, expected_values = linked[key]
        if requirement.get('clause_id') != clause or not source_pages(requirement.get('sources'), {page}) or (not equal({k: v for k, v in row.items() if k != 'requirement'}, expected_values)):
            raise ValueError('Stored reinforcement links contradict the native calculation or evidence')
