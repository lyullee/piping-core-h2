"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .interval import Interval, tan_half_degrees

@owned_record
@dataclass(frozen=True)
class MiterInput:
    joint_count: int
    offset_degrees: Decimal
    outside_diameter: Decimal
    nominal_wall: Decimal
    minimum_wall: Decimal
    allowance: Decimal
    effective_radius: Decimal
    thickness_extent: Decimal
    effective_stress: Decimal
    design_pressure: Decimal
    length_unit: str
    liquid_hydrogen: bool = False
    analysis_and_approval: bool | None = None
    full_penetration_welds: bool | None = None
    pressure_or_thermal_cycles: int | None = None

@owned_record
@dataclass(frozen=True)
class MiterResult:
    status: str
    pressure_limits: tuple[tuple[str, Decimal], ...] = ()
    maximum_pressure: Decimal | None = None
    minimum_radius: Decimal | None = None
    minimum_thickness_extent: Decimal | None = None
    failed: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    clause: str = 'IP-3.3.3'
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip33_miter:41:33')
    liquid_hydrogen_checks: tuple[tuple[str, bool | None], ...] = ()
    radius_coefficient_a: Decimal | None = None
    numeric_bounds: tuple[tuple[str, Decimal, Decimal], ...] = ()
    numeric_precision: int | None = None
    numeric_method: str | None = None

def review_miter(design: MiterInput) -> MiterResult:
    """See the public API and extraction documentation."""
    if type(design) is not MiterInput:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_miter:54:25'))
    if type(design.joint_count) is not int or design.joint_count < 1:
        raise ValueError('joint_count must be a positive integer')
    if type(design.length_unit) is not str or design.length_unit not in ('mm', 'in'):
        raise ValueError('length_unit must be mm or in')
    for name in ('liquid_hydrogen', 'analysis_and_approval', 'full_penetration_welds'):
        value = getattr(design, name)
        if (name == 'liquid_hydrogen' or value is not None) and type(value) is not bool:
            raise ValueError(f'Invalid {name}')
    for name in ('offset_degrees', 'outside_diameter', 'nominal_wall', 'minimum_wall', 'allowance', 'effective_radius', 'thickness_extent', 'effective_stress', 'design_pressure'):
        value = getattr(design, name)
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError(f'{name} must be a finite nonnegative Decimal')
    if design.offset_degrees >= 180:
        raise ValueError('offset must be below 180 degrees')
    if not 0 < Fraction(design.nominal_wall) < Fraction(design.outside_diameter) / 2:
        raise ValueError('Invalid nominal wall or outside diameter')
    if not 0 <= Fraction(design.allowance) < Fraction(design.minimum_wall) < Fraction(design.outside_diameter) / 2:
        raise ValueError('Invalid minimum wall or allowance')
    if design.effective_stress <= 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_miter:75:25'))
    cycles = design.pressure_or_thermal_cycles
    if cycles is not None and (type(cycles) is not int or cycles < 0):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip33_miter:78:25'))
    service_checks = ()
    if design.liquid_hydrogen:
        service_checks = (('analysis_and_approval', design.analysis_and_approval), ('full_penetration_welds', design.full_penetration_welds), ('lifetime_cycles', None if cycles is None else cycles <= _piping_reference_rc3('rc3:b3112.ip33_miter:84:70')))
    if design.offset_degrees <= 3:
        failed = tuple((key for key, value in service_checks if value is False))
        missing = tuple((key for key, value in service_checks if value is None))
        return MiterResult('not_met' if failed else 'needs_evidence' if missing else 'miter_calculation_not_required', failed=failed, missing=missing, liquid_hydrogen_checks=service_checks)
    if design.joint_count > 1 and design.offset_degrees > 45:
        return MiterResult('outside_equation_scope', failed=tuple((key for key, value in service_checks if value is False)), missing=tuple((key for key, value in service_checks if value is None)), liquid_hydrogen_checks=service_checks)
    digits = max((len(getattr(design, name).as_tuple().digits) for name in ('offset_degrees', 'outside_diameter', 'nominal_wall', 'minimum_wall', 'allowance', 'effective_radius', 'thickness_extent', 'effective_stress', 'design_pressure')))
    initial = max(60, digits + 20)
    for precision in (initial, initial * _piping_reference_rc3('rc3:b3112.ip33_miter:102:38'), initial * _piping_reference_rc3('rc3:b3112.ip33_miter:102:48')):
        limits, minimum_radius, extent, a = _bounded_limits(design, precision)
        maximum = Interval(min((x.lower for _, x in limits)), min((x.upper for _, x in limits)), precision=precision) if design.joint_count == 1 or len(limits) == 2 else None
        checks = {'radius': minimum_radius.le(design.effective_radius), 'thickness_extent': extent.le(design.thickness_extent), 'pressure': False if maximum is None else maximum._other(design.design_pressure).le(maximum)}
        if all((value is not None for value in checks.values())):
            break
    checks.update(service_checks)
    failed = tuple((key for key, value in checks.items() if value is False))
    missing = tuple((key for key, value in checks.items() if value is None))
    if any((value is None for value in (checks['radius'], checks['thickness_extent'], checks['pressure']))):
        missing += ('numeric_precision_unresolved',)
    status = 'not_met' if failed else 'needs_evidence' if missing else 'meets_checked_conditions'
    bounds = tuple(((name, value.lower, value.upper) for name, value in (*limits, ('minimum_radius', minimum_radius), ('minimum_thickness_extent', extent))))
    return MiterResult(status, tuple(((name, _miter_display(value)) for name, value in limits)), None if maximum is None else _miter_display(maximum), _miter_display(minimum_radius), _miter_display(extent), failed, missing, liquid_hydrogen_checks=service_checks, radius_coefficient_a=_miter_display(a), numeric_bounds=bounds, numeric_precision=precision, numeric_method='outward_decimal_intervals')

def _bounded_limits(design, precision):

    def number(value):
        return Interval.rational(value, precision=precision)
    slope = tan_half_degrees(design.offset_degrees, precision=precision)
    t = number(design.minimum_wall)
    net_exact = Fraction(design.minimum_wall) - Fraction(design.allowance)
    net = number(net_exact)
    r2_exact = (Fraction(design.outside_diameter) - Fraction(design.nominal_wall)) / 2
    r2 = number(r2_exact)
    r1 = number(design.effective_radius)
    base = number(design.effective_stress) * net / r2
    constant = Fraction(_piping_reference_rc3('rc3:b3112.ip33_miter:133:22'), _piping_reference_rc3('rc3:b3112.ip33_miter:133:26')) if design.offset_degrees <= 45 else Fraction(_piping_reference_rc3('rc3:b3112.ip33_miter:133:75'), _piping_reference_rc3('rc3:b3112.ip33_miter:133:77'))
    pressure = base * net / (net + constant * slope * (r2 * net).sqrt())
    limits = [('4a' if design.offset_degrees <= _piping_reference_rc3('rc3:b3112.ip33_miter:135:44') else '4c', pressure)]
    if design.joint_count > 1 and Fraction(design.effective_radius) > r2_exact:
        limits.append(('4b', base * (r1 - r2) / (r1 - r2 / _piping_reference_rc3('rc3:b3112.ip33_miter:137:48'))))
    low, high, first, last = map(Fraction, _piping_reference('b3112.ip33_miter:136:37') if design.length_unit == 'mm' else _piping_reference('b3112.ip33_miter:136:92'))
    a = number(first if net_exact <= low else 2 * net_exact if net_exact < high else 2 * net_exact / 3 + last)
    radius = a / slope + number(design.outside_diameter) / 2
    one = Fraction(_piping_reference_rc3('rc3:b3112.ip33_miter:141:17'), _piping_reference_rc3('rc3:b3112.ip33_miter:141:19')) * (r2 * t).sqrt()
    two = slope * (r1 - r2)
    extent = Interval(max(one.lower, two.lower), max(one.upper, two.upper), precision=precision)
    return (limits, radius, extent, a)

def _miter_display(interval):
    """Round the exact midpoint once; keep all decisions on outward bounds."""
    from .exact import decimal_display
    return decimal_display((Fraction(interval.lower) + Fraction(interval.upper)) / 2)

def validate_miter_context(wrapper, inputs, args, unit_system, unit_basis):
    """Bind the nested explicit printed length axis to its evaluation context."""
    if wrapper != 'review_ip_miter_bend':
        return
    from inspect import signature
    try:
        design = signature(review_miter).bind(*args, **inputs).arguments['design']
    except TypeError as exc:
        raise ValueError('Miter inputs do not match the callable') from exc
    if type(design) is not MiterInput or type(design.length_unit) is not str or design.length_unit not in ('mm', 'in'):
        raise ValueError('Miter context requires a native design and printed length axis')
    if unit_system != ('SI' if design.length_unit == 'mm' else 'US') or unit_basis.get('length') not in (None, design.length_unit):
        raise ValueError('Miter printed length axis conflicts with the evaluation context')

def _miter_link_groups(design, review):
    groups = _piping_reference('b3112.ip33_miter:167:13')
    if design.offset_degrees > 3:
        if design.joint_count > 1:
            groups['b9adc6ec7cb7145368e0becb'] = (_piping_reference_rc3('rc3:b3112.ip33_miter:172:50'), ('pressure_limits', 'maximum_pressure'))
        elif design.offset_degrees <= 45:
            groups['38cd68be9054d0c3fa0526f2'] = (_piping_reference_rc3('rc3:b3112.ip33_miter:174:50'), ('maximum_pressure',))
        else:
            groups['ff8a2491224e15a3fb14bba6'] = (_piping_reference_rc3('rc3:b3112.ip33_miter:176:50'), ('maximum_pressure',))
    if review.minimum_radius is not None:
        groups['d7482fb964f05fa880b42203'] = (_piping_reference_rc3('rc3:b3112.ip33_miter:178:46'), ('minimum_thickness_extent',))
        groups['cee6db8e4ef15321c1ef7169'] = (_piping_reference_rc3('rc3:b3112.ip33_miter:179:46'), ('minimum_radius',))
    return groups

def _validate_miter_source_roles(payload, design, review):
    """Check existing source roles, without certifying staged text or glyphs."""
    from collections.abc import Mapping
    from math import isfinite
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(row, Mapping) or type(row.get('pdf_page')) is not int or row['pdf_page'] not in _piping_reference('b3112.ip33_miter:187:114') for row in lines)) or ({row['pdf_page'] for row in lines} != _piping_reference('b3112.ip33_miter:188:53')):
        raise ValueError('Stored miter lacks its applicable source pages')
    equations = _piping_reference('b3112.ip33_miter:190:16')
    rows = payload.get('source_equation_candidates')
    if not isinstance(rows, (tuple, list)) or len(rows) != 4:
        raise ValueError('Stored miter lacks its existing equation candidates')
    seen = set()
    for row in rows:
        name = row.get('equation_label') if isinstance(row, Mapping) else None
        if not isinstance(name, str) or name not in equations or name in seen:
            raise ValueError('Stored miter has the wrong equation candidate identity')
        seen.add(name)
        page, regions = equations[name]
        ids = row.get('region_ids')
        if type(row.get('pdf_page')) is not int or row['pdf_page'] != page or row.get('clause_id') != 'IP-3.3.3' or (not isinstance(ids, (tuple, list))) or (len(ids) != len(regions)) or (set(ids) != regions):
            raise ValueError('Stored miter equation candidate has the wrong source roles')
    has_geometry = review.minimum_radius is not None

    def check_regions(key, expected_ids, window=None):
        entries = payload.get(key)
        if not isinstance(entries, (tuple, list)) or len(entries) != len(expected_ids):
            raise ValueError('Stored miter has an incomplete geometric source region set')
        found = set()
        for row in entries:
            if not isinstance(row, Mapping) or row.get('id') not in expected_ids or row['id'] in found:
                raise ValueError('Stored miter has the wrong geometric source identity')
            found.add(row['id'])
            box = row.get('bbox')
            if type(row.get('pdf_page')) is not int or row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip33_miter:217:75') or type(row.get('column')) is not int or (row['column'] != 0) or ('IP-3.3.3' not in row.get('clause_candidates', ())) or (not isinstance(box, (tuple, list))) or (len(box) != 4) or any((type(v) not in (int, float) or not isfinite(v) for v in box)) or (box[0] >= box[2]) or (box[1] >= box[3]) or (window is not None and (not window[0] <= box[1] < window[1])):
                raise ValueError('Stored miter has invalid geometric source coordinates')
    check_regions('source_thickness_extent_regions', {'math:99:0:334'} if has_geometry else set())
    ids = {'math:99:0:' + v for v in (_piping_reference('b3112.ip33_miter:227:36') if design.length_unit == 'mm' else _piping_reference('b3112.ip33_miter:227:104'))}
    check_regions('source_radius_coefficient_regions', ids if has_geometry else set(), _piping_reference('b3112.ip33_miter:229:18') if design.length_unit == 'mm' else _piping_reference('b3112.ip33_miter:229:64'))

def validate_miter_stored_case(case):
    """Replay all native fields, including outward bounds, and source roles."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_miter_bend':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), MiterResult):
            raise ValueError('Miter review is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-3.3.3' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored miter has invalid clause, provider, input or result roles')
    try:
        design = signature(review_miter).bind(*args, **values).arguments['design']
    except TypeError as exc:
        raise ValueError('Stored miter inputs do not match its callable') from exc
    expected = review_miter(design)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored miter review contradicts its declared inputs')
    rows, groups = (payload.get('rule_evidence'), _miter_link_groups(design, expected))
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored miter has an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored miter has the wrong linked rule identity')
        seen.add(key)
        page, names = groups[key]
        sources = requirement.get('sources')
        if requirement.get('clause_id') != 'IP-3.3.3' or not isinstance(sources, (tuple, list)) or (not sources) or any((not isinstance(v, Mapping) or type(v.get('pdf_page')) is not int or v['pdf_page'] != page for v in sources)) or (codec.dumps(row.get('calculated_values')) != codec.dumps({name: getattr(expected, name) for name in names})):
            raise ValueError('Stored miter linked source or values contradict its native review')
    _validate_miter_source_roles(payload, design, expected)
