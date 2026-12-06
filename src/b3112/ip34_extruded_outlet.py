"""Pressure reinforcement checks for B31.12-2014 IP-3.4.3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .ip34_branch_route import BranchInput, review_branch_route
from .evaluation import owned_area_tuple, Evaluation, CheckResult
from .exact import RadicalBalance, decimal_display

@owned_record
@dataclass(frozen=True)
class ExtrudedOutlet:
    branch: BranchInput
    opening_id: Decimal
    outlet_wall_corroded: Decimal
    outlet_height: Decimal
    contour_radius: Decimal
    branch_wall: Decimal
    run_pressure_wall: Decimal
    branch_pressure_wall: Decimal
    allowance: Decimal
    length_unit: str
    branch_nominal_dn: Decimal
    figure_geometry_confirmed: bool | None = None
    nonintegral_reinforcement: bool | None = None
    machined_to_meet_radius: bool | None = None
    sketch_b_height_exception: bool | None = None
    multiple_contour_radii: bool | None = None
    best_fit_radius_45: Decimal | None = None
    branch_butt_welded: bool | None = None

@owned_record
@dataclass(frozen=True)
class OutletReview:
    status: str
    issues: tuple[str, ...] = ()
    k: Decimal | None = None
    zone_height: Decimal | None = None
    areas: tuple[Decimal, Decimal, Decimal, Decimal] | None = None
    margin: Decimal | None = None
    clause: str = 'IP-3.4.3'
    pdf_pages: tuple[int, ...] = _piping_reference('b3112.ip34_extruded_outlet:46:33')
    k_rule_item: int | None = None
    geometry_checked: bool = False
    branch_butt_welded: bool | None = None
    radius_not_machined: bool | None = None
    maximum_radius: bool | None = None
    outlet_height: bool | None = None
    exact_area_balance: RadicalBalance | None = None

    def __post_init__(self):
        object.__setattr__(self, 'areas', owned_area_tuple(self.areas, 4, 'OutletReview.areas'))
        object.__setattr__(self, 'issues', tuple(self.issues))
        if self.status in ('area_meets', 'area_below') and (self.areas is None or self.margin is None):
            raise ValueError('Resolved outlet area status requires all areas and margin')
        if self.areas is not None:
            if self.status not in ('area_meets', 'area_below'):
                raise ValueError('Calculated outlet areas require a resolved area status')
            if not isinstance(self.margin, Decimal) or not self.margin.is_finite():
                raise ValueError('Outlet margin must be a finite Decimal')
            if self.exact_area_balance is not None and (not isinstance(self.exact_area_balance, RadicalBalance)):
                raise ValueError('exact_area_balance requires a RadicalBalance DTO')
            area_met = self.margin >= 0 if self.exact_area_balance is None else self.exact_area_balance.met
            if self.status == 'area_meets' and (not area_met or self.issues):
                raise ValueError('area_meets contradicts the declared margin/issues')

    def evaluate_area(self, target_id):
        if self.areas is None or (self.status == 'area_meets' and self.exact_area_balance is None):
            check = CheckResult(target_id, 'area', 'needs_evidence', f'Exact area evidence is missing or unresolved under route {self.status}.', {'issues': self.issues})
        else:
            check = CheckResult(target_id, 'area', 'met' if self.status == 'area_meets' else 'not_met', evidence={'areas': self.areas, 'margin': self.margin, 'issues': self.issues, 'exact_area_balance': self.exact_area_balance})
        return Evaluation('IP-3.4.3_area', (target_id,), (check,))

    @property
    def required_area(self) -> Decimal | None:
        return None if self.areas is None else self.areas[0]

    @property
    def run_area(self) -> Decimal | None:
        return None if self.areas is None else self.areas[1]

    @property
    def branch_area(self) -> Decimal | None:
        return None if self.areas is None else self.areas[2]

    @property
    def lip_area(self) -> Decimal | None:
        return None if self.areas is None else self.areas[3]

def review_extruded_outlet(design: ExtrudedOutlet) -> OutletReview:
    """Calculate A1–A4 for an integral, single-opening outlet within the figure limits."""
    route = _validate_extruded_inputs(design)
    if route.status == 'ip382_qualification_path':
        return OutletReview('ip382_qualification_path', route.fields, branch_butt_welded=design.branch_butt_welded)
    if route.status == 'needs_evidence':
        return OutletReview('needs_evidence', route.fields, branch_butt_welded=design.branch_butt_welded)
    with localcontext(Context(prec=34)):
        branch = design.branch
        mm = design.length_unit == 'mm'
        minimum = min(Fraction(branch.branch_od) / 20, Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:110:62')) if mm else Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:110:86'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:110:88')))
        maximum = (Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:111:29')) if mm else Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:111:53'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:111:55'))) if design.branch_nominal_dn < 200 else Fraction(branch.branch_od) / 10 + (13 if mm else Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:112:80'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:112:82')))
        max_radius = design.best_fit_radius_45 if design.multiple_contour_radii else design.contour_radius if design.multiple_contour_radii is False else None
        checks = {'perpendicular': branch.angle_degrees == _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:116:53'), 'figure_geometry': design.figure_geometry_confirmed, 'integral': None if design.nonintegral_reinforcement is None else not design.nonintegral_reinforcement, 'radius_not_machined': None if design.machined_to_meet_radius is None else not design.machined_to_meet_radius, 'minimum_radius': design.contour_radius >= minimum, 'maximum_radius': None if max_radius is None else max_radius <= maximum, 'outlet_height': True if design.outlet_height >= design.contour_radius else design.sketch_b_height_exception}
        geometry = {name: checks[name] for name in ('radius_not_machined', 'maximum_radius', 'outlet_height')}
        failed = tuple((name for name, met in checks.items() if met is False))
        missing = tuple((name for name, met in checks.items() if met is None))
        if failed or missing:
            return OutletReview('ip382_qualification_path' if failed else 'needs_evidence', failed + missing, geometry_checked=True, branch_butt_welded=design.branch_butt_welded, **geometry)
        run_net = Fraction(branch.run_wall) - Fraction(design.allowance)
        branch_net = Fraction(design.branch_wall) - Fraction(design.allowance)
        if min(run_net, branch_net) <= 0:
            raise ValueError('Pipe walls must exceed the allowance')
        ratio = Fraction(branch.branch_od) / Fraction(branch.run_od)
        if ratio > Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:135:28'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:135:31')):
            coefficient = Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:136:35'))
            k_rule_item = 1
        elif ratio > Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:138:30'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:138:33')):
            coefficient = Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:139:35'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:139:38')) + 2 * ratio / 3
            k_rule_item = 2
        else:
            coefficient = Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:142:35'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:142:37'))
            k_rule_item = 3
        radicand = Fraction(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:144:26'), _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:144:29')) * Fraction(branch.branch_od) * Fraction(design.outlet_wall_corroded)
        a1_exact = coefficient * Fraction(design.run_pressure_wall) * Fraction(design.opening_id)
        a2_exact = Fraction(design.opening_id) * (run_net - Fraction(design.run_pressure_wall))
        multiplier = 2 * (branch_net - Fraction(design.branch_pressure_wall))
        a4_exact = 2 * Fraction(design.contour_radius) * (Fraction(design.outlet_wall_corroded) - branch_net)
        balance = RadicalBalance(a1_exact, a2_exact + a4_exact, multiplier, radicand)
        issues = tuple((name for name, met in (('run_wall', a2_exact >= _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:150:65')), ('branch_wall', multiplier >= _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:150:95')), ('outlet_lip', a4_exact >= _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:151:67')), ('area_balance', balance.met)) if not met))
        k = decimal_display(coefficient)
        height = decimal_display(radicand, precision=80).sqrt()
        a1, a2, a4 = map(decimal_display, (a1_exact, a2_exact, a4_exact))
        a3 = decimal_display(multiplier) * height
        margin = a2 + a3 + a4 - a1
        return OutletReview('area_below' if issues else 'area_meets', issues, k, height, (a1, a2, a3, a4), margin, k_rule_item=k_rule_item, geometry_checked=True, branch_butt_welded=design.branch_butt_welded, exact_area_balance=balance, **geometry)

def _validate_extruded_inputs(design):
    """Validate every supplied role before a route can return without calculation."""
    if type(design) is not ExtrudedOutlet:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:167:25'))
    route = review_branch_route(design.branch)
    if type(design.length_unit) is not str or design.length_unit not in ('mm', 'in'):
        raise ValueError('length_unit must be mm or in')
    for name in _piping_reference('b3112.ip34_extruded_outlet:169:16'):
        value = getattr(design, name)
        if value is None and name == 'best_fit_radius_45':
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{name} must be a finite nonnegative Decimal')
    for name in _piping_reference('b3112.ip34_extruded_outlet:177:16'):
        value = getattr(design, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    if min(design.opening_id, design.outlet_wall_corroded, design.contour_radius, design.branch_nominal_dn) <= 0:
        raise ValueError('Opening, outlet wall, contour radius and nominal size must be positive')
    if design.branch_wall <= 0 or 2 * Fraction(design.branch_wall) >= Fraction(design.branch.branch_od):
        raise ValueError('Branch wall must leave a positive physical bore')
    if design.best_fit_radius_45 is not None and design.best_fit_radius_45 <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:186:25'))
    if min(Fraction(design.branch.run_wall), Fraction(design.branch_wall)) <= Fraction(design.allowance):
        raise ValueError('Pipe walls must exceed the allowance')
    return route

def validate_extruded_context(wrapper, inputs, args, unit_system, unit_basis):
    if wrapper != 'review_ip_extruded_outlet':
        return
    from inspect import signature
    try:
        design = signature(review_extruded_outlet).bind(*args, **inputs).arguments['design']
    except TypeError as exc:
        raise ValueError('Extruded outlet inputs do not match the callable') from exc
    if type(design) is not ExtrudedOutlet or type(design.length_unit) is not str or design.length_unit not in ('mm', 'in'):
        raise ValueError('Extruded outlet context requires its native design and printed length axis')
    if unit_system != ('SI' if design.length_unit == 'mm' else 'US') or unit_basis.get('length') not in (None, design.length_unit):
        raise ValueError('Extruded outlet length axis conflicts with the evaluation context')

def _extruded_link_groups(review):
    groups = {'df853fca314ba913a6be138a': ('status', 'issues')}
    if review.geometry_checked:
        groups.update(_piping_reference('b3112.ip34_extruded_outlet:211:22'))
    if review.areas is not None:
        groups.update(_piping_reference('b3112.ip34_extruded_outlet:216:22'))
        key = _piping_reference('b3112.ip34_extruded_outlet:221:14')[review.k_rule_item]
        groups[key] = ('k',)
    return groups

def _validate_extruded_sources(payload, expected):
    from collections.abc import Mapping

    def page_set(rows, pages):
        return isinstance(rows, (tuple, list)) and bool(rows) and all((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] in pages) for row in rows)) and ({row['pdf_page'] for row in rows} == pages)
    if not page_set(payload.get('source_lines'), _piping_reference('b3112.ip34_extruded_outlet:232:49')):
        raise ValueError('Stored outlet lacks its applicable clause sources')
    equations = _piping_reference('b3112.ip34_extruded_outlet:234:16')
    rows = payload.get('source_equation_candidates')
    if not isinstance(rows, (tuple, list)) or len(rows) != 5:
        raise ValueError('Stored outlet lacks its five equation candidates')
    seen = set()
    for row in rows:
        key = row.get('equation_label') if isinstance(row, Mapping) else None
        if not isinstance(key, str) or key not in equations or key in seen:
            raise ValueError('Stored outlet has the wrong equation candidate identity')
        seen.add(key)
        if type(row.get('pdf_page')) is not int or row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:236:71') or row.get('clause_id') != 'IP-3.4.3' or (row.get('region_ids') != [equations[key]]):
            raise ValueError('Stored outlet equation candidate has the wrong source roles')
    figure = payload.get('source_figure')
    if not isinstance(figure, Mapping) or figure.get('figure_id') != 'IP-3.4.3-1' or type(figure.get('pdf_page')) is not int or (figure['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:241:80')) or (not page_set(figure.get('occurrences'), _piping_reference('b3112.ip34_extruded_outlet:250:55'))) or (not page_set(figure.get('regions'), _piping_reference('b3112.ip34_extruded_outlet:250:106'))):
        raise ValueError('Stored outlet lacks its figure occurrences and regions')
    zones = payload.get('source_zone_height_regions')
    zone_ids = {'math:102:1:2284', 'math:102:1:2314'} if expected.zone_height is not None else set()
    if not isinstance(zones, (tuple, list)) or len(zones) != len(zone_ids) or any((not isinstance(row, Mapping) or type(row.get('pdf_page')) is not int or row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:247:110') for row in zones)) or ({row.get('id') for row in zones} != zone_ids):
        raise ValueError('Stored outlet has invalid reinforcement-height source regions')
    lines = payload.get('source_k_rule_lines')
    if not page_set(lines, {_piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:251:29')}) or len(lines) != 10 or any((type(row.get('column')) is not int or row['column'] != 1 or (not isinstance(row.get('bbox'), (tuple, list))) or (len(row['bbox']) != 4) or (row['bbox'][0] < 306) or (not 391 <= row['bbox'][1] < 439) for row in lines)):
        raise ValueError('Stored outlet lacks the positioned K rule lines')

def validate_extruded_stored_case(case):
    """Replay all fifteen output fields and existing source roles from declared inputs."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_extruded_outlet':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), OutletReview):
            raise ValueError('Outlet review is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-3.4.3' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored outlet has invalid clause, provider, input or result roles')
    try:
        signature(review_extruded_outlet).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored outlet inputs do not match the callable') from exc
    expected = review_extruded_outlet(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored outlet review contradicts its declared inputs')
    rows, groups = (payload.get('rule_evidence'), _extruded_link_groups(expected))
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored outlet has an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored outlet has the wrong linked requirement identity')
        seen.add(key)
        sources = requirement.get('sources')
        if requirement.get('clause_id') != 'IP-3.4.3' or not isinstance(sources, (tuple, list)) or (not sources) or any((not isinstance(v, Mapping) or type(v.get('pdf_page')) is not int or v['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip34_extruded_outlet:290:108') for v in sources)) or (codec.dumps(row.get('calculated_values')) != codec.dumps({name: getattr(expected, name) for name in groups[key]})):
            raise ValueError('Stored outlet linked sources or values contradict its native review')
    _validate_extruded_sources(payload, expected)
