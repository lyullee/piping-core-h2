"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from .enum_contracts import coerce_enum
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from enum import Enum
from fractions import Fraction

class ConnectionKind(str, Enum):
    LISTED_FITTING = 'listed_fitting'
    UNLISTED_CAST_OR_FORGED = 'unlisted_cast_or_forged'
    COUPLING = 'coupling'
    DIRECT_WELD = 'direct_weld'
    OTHER = 'other'

@owned_record
@dataclass(frozen=True)
class BranchInput:
    kind: ConnectionKind
    run_od: Decimal
    run_wall: Decimal
    branch_od: Decimal
    angle_degrees: Decimal
    axes_intersect: bool
    branch_dn: Decimal | None = None
    welded_to_run: bool | None = None
    meets_gr349: bool | None = None
    listed_per_ip3: bool | None = None
    threaded_or_socket_coupling: bool | None = None
    run_dn: Decimal | None = None
    coupling_minimum_wall_in_zone: Decimal | None = None
    unthreaded_branch_wall: Decimal | None = None
    coupling_rating_class: int | None = None
    ix1a_material_listed: bool | None = None
    ip382_qualified: bool | None = None

@owned_record
@dataclass(frozen=True)
class BranchRoute:
    status: str
    clauses: tuple[str, ...]
    fields: tuple[str, ...] = ()
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip34_branch_route:47:33')

def review_branch_route(request: BranchInput) -> BranchRoute:
    """Route a branch to inherent strength, reinforcement or IP-3.8.2."""
    if type(request) is not BranchInput:
        raise ValueError('request must be a native BranchInput')
    kind = coerce_enum(ConnectionKind, request.kind, field='kind')
    for field in _piping_reference('b3112.ip34_branch_route:55:17'):
        value = getattr(request, field)
        if type(value) is not bool and (value is not None or field == 'axes_intersect'):
            raise ValueError(f'Invalid {field}')
    for field in _piping_reference('b3112.ip34_branch_route:60:17'):
        value = getattr(request, field)
        if value is None and field not in ('run_od', 'run_wall', 'branch_od', 'angle_degrees'):
            continue
        if not isinstance(value, Decimal) or not value.is_finite() or value <= 0:
            raise ValueError(f'{field} must be a positive finite Decimal')
    if request.angle_degrees > 90:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_branch_route:68:25'))
    if request.coupling_rating_class is not None and (type(request.coupling_rating_class) is not int or request.coupling_rating_class <= 0):
        raise ValueError('coupling_rating_class must be a positive integer')
    if 2 * Fraction(request.run_wall) >= Fraction(request.run_od):
        raise ValueError('Run wall must leave a positive physical bore')
    if request.unthreaded_branch_wall is not None and 2 * Fraction(request.unthreaded_branch_wall) >= Fraction(request.branch_od):
        raise ValueError('Unthreaded branch wall must leave a positive physical bore')
    run_od, run_wall, branch_od = map(Fraction, (request.run_od, request.run_wall, request.branch_od))
    ratio_ok = branch_od <= run_od if run_od < 100 * run_wall else 2 * branch_od < run_od
    scope = {'diameter_ratio': ratio_ok, 'angle_degrees': request.angle_degrees >= _piping_reference_rc3('rc3:b3112.ip34_branch_route:80:83'), 'axes_intersect': request.axes_intersect}
    if kind in (ConnectionKind.COUPLING, ConnectionKind.UNLISTED_CAST_OR_FORGED):
        scope['welded_to_run'] = request.welded_to_run
    if kind is ConnectionKind.COUPLING:
        scope['branch_dn'] = None if request.branch_dn is None else request.branch_dn <= 80
    if kind is ConnectionKind.DIRECT_WELD:
        scope['meets_gr349'] = request.meets_gr349
    if kind is ConnectionKind.OTHER:
        scope['connection_kind'] = False
    failed = tuple((key for key, value in scope.items() if value is False))
    missing = tuple((key for key, value in scope.items() if value is None))
    if failed:
        return BranchRoute('ip382_qualification_path', ('IP-3.4(c)', 'IP-3.8.2'), failed)
    if missing:
        return BranchRoute('needs_evidence', ('IP-3.4(a)', 'IP-3.4(b)'), missing)
    if kind is ConnectionKind.LISTED_FITTING and request.listed_per_ip3:
        return BranchRoute('inherent_strength', ('IP-3.4.1(a)',))
    if kind is ConnectionKind.UNLISTED_CAST_OR_FORGED and request.ix1a_material_listed and request.ip382_qualified:
        return BranchRoute('inherent_strength', ('IP-3.4.1(c)',))
    if kind is ConnectionKind.COUPLING:
        size_ok = request.run_dn is not None and request.branch_dn <= 50 and (4 * Fraction(request.branch_dn) <= Fraction(request.run_dn))
        walls = (request.coupling_minimum_wall_in_zone, request.unthreaded_branch_wall)
        if request.threaded_or_socket_coupling and request.meets_gr349 and size_ok and (None not in walls) and (walls[0] >= walls[1]) and ((request.coupling_rating_class or 0) >= 2000):
            return BranchRoute('inherent_strength', ('IP-3.4.1(b)',))
    return BranchRoute('reinforcement_review', ('IP-3.4.1', 'IP-3.4.2', 'IP-3.4.3'))

def _branch_route_link_groups(request, review):
    """Existing rule identities selected by declared scope and inherent route."""
    ratio = '90646982cab44f10469fefdf' if Fraction(request.run_od) < 100 * Fraction(request.run_wall) else '2990fdb59de9a61ceeea49c6'
    groups = {ratio: ('IP-3.4', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:114:33')}), 'c1b44aecf4996e37ebf0d9a1': ('IP-3.4', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:114:79')}), '163cf5a3235c842953ea5bde': ('IP-3.4', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:114:125')})}
    if review.status == 'inherent_strength':
        groups['f09dece78cf206973de0d584'] = ('IP-3.4.1', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:116:59')})
        key, pages = _piping_reference('b3112.ip34_branch_route:117:21')[review.clauses[0]]
        groups[key] = ('IP-3.4.1', pages)
    elif review.status == 'reinforcement_review':
        groups['a5e877c8412d8c011d604ea1'] = ('IP-3.4.1', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:120:59')})
    elif review.status == 'ip382_qualification_path':
        groups['6c77a9322297211cbae4ee58'] = ('IP-3.4', {_piping_reference_rc3('rc3:b3112.ip34_branch_route:122:57')})
    return groups

def validate_branch_route_stored_case(case):
    """Replay the complete native route and its source/linked requirement roles."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_branch_route':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), BranchRoute):
            raise ValueError('Branch route is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') not in ('IP-3.4', 'IP-3.4.1') or case.get('provider_bindings') or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))) or (not isinstance(payload, Mapping)):
        raise ValueError('Stored branch route has invalid clause, provider, input or result roles')
    try:
        request = signature(review_branch_route).bind(*args, **values).arguments['request']
    except TypeError as exc:
        raise ValueError('Stored branch route inputs do not match its callable') from exc
    expected = review_branch_route(request)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored branch route contradicts its declared inputs')

    def source_pages(lines, expected_pages):
        return isinstance(lines, (tuple, list)) and bool(lines) and all((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] in expected_pages) for row in lines)) and ({row['pdf_page'] for row in lines} == expected_pages)
    pages = {'IP-3.4': set(range(_piping_reference_rc3('rc3:b3112.ip34_branch_route:151:33'), _piping_reference_rc3('rc3:b3112.ip34_branch_route:151:37'))), 'IP-3.4.1': _piping_reference('b3112.ip34_branch_route:153:56'), 'IP-3.4.2': _piping_reference('b3112.ip34_branch_route:154:25'), 'IP-3.4.3': _piping_reference('b3112.ip34_branch_route:154:54'), 'IP-3.8.2': {_piping_reference_rc3('rc3:b3112.ip34_branch_route:152:156')}}
    sources = payload.get('source_lines')
    clauses = {clause.split('(')[0] for clause in expected.clauses}
    if not isinstance(sources, Mapping) or set(sources) != clauses or any((not source_pages(lines, pages[clause]) for clause, lines in sources.items())):
        raise ValueError('Stored branch route lacks its applicable clause sources')
    groups = _branch_route_link_groups(request, expected)
    rows = payload.get('rule_evidence')
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored branch route has an incomplete linked rule set')
    seen = set()
    calculated = {name: getattr(expected, name) for name in ('status', 'clauses', 'fields')}
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored branch route has the wrong linked requirement identity')
        seen.add(key)
        clause, expected_pages = groups[key]
        if requirement.get('clause_id') != clause or not source_pages(requirement.get('sources'), expected_pages) or codec.dumps(row.get('calculated_values')) != codec.dumps(calculated):
            raise ValueError('Stored branch route linked sources or values contradict its native review')
