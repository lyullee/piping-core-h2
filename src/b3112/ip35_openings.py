"""IP-3.5(c) closure opening routing and reinforcement checks."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from .exact import decimal_exact
from .ip34_branch_route import BranchRoute
from .ip34_design_evidence import BranchDesignEvidence, Finding, review_branch_design
from .ip34_multiple_openings import MultipleOpeningReview
from collections.abc import Mapping

@owned_record
@dataclass(frozen=True)
class PlaneArea:
    plane_id: str
    bpvc_required: Decimal
    left_credited: Decimal
    right_credited: Decimal

@owned_record
@dataclass(frozen=True)
class ClosureOpeningReview:
    route: str
    findings: tuple[Finding, ...] = ()
    plane_margins: tuple[tuple[str, Decimal, Decimal], ...] = ()
    bpvc_references: tuple[str, ...] = ()
    pdf_pages: tuple[int, int] = _piping_reference('b3112.ip35_openings:31:33')

def _validate(value, name, *, positive=False):
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (positive and value == 0):
        raise ValueError(f'Invalid Decimal for {name}')

def _validate_closure_inputs(planes, outlet, multiple, design, *flags):
    """Capture planes once and validate all provided roles before route returns."""
    if any((value is not None and type(value) is not bool for value in flags)):
        raise ValueError('Closure evidence selectors require bool or None')
    if isinstance(planes, (str, bytes, Mapping)) or planes is None:
        raise ValueError('planes requires an explicit plane inventory')
    try:
        captured = tuple(planes)
    except TypeError as exc:
        raise ValueError('planes requires an iterable inventory') from exc
    seen = set()
    for plane in captured:
        if type(plane) is not PlaneArea:
            raise ValueError('planes requires native PlaneArea records')
        if type(plane.plane_id) is not str or not plane.plane_id.strip() or plane.plane_id in seen:
            raise ValueError('Plane IDs must be nonempty unique native strings')
        seen.add(plane.plane_id)
        for name in ('bpvc_required', 'left_credited', 'right_credited'):
            _validate(getattr(plane, name), name)
    if isinstance(planes, (set, frozenset)):
        captured = tuple(sorted(captured, key=lambda plane: plane.plane_id))
    if outlet is not None:
        if type(outlet) is not BranchRoute or type(outlet.status) is not str or outlet.status not in ('inherent_strength', 'reinforcement_review', 'ip382_qualification_path', 'needs_evidence'):
            raise ValueError('outlet requires a native branch route with a known status')
        for name in ('clauses', 'fields'):
            values = getattr(outlet, name)
            if not isinstance(values, (tuple, list)) or (name == 'clauses' and (not values)) or any((type(value) is not str or not value.strip() for value in values)):
                raise ValueError('Branch route clause and field roles are invalid')
        if outlet.status == 'inherent_strength' and outlet.fields:
            raise ValueError('An inherent-strength outlet cannot have unresolved or failed fields')
        if not isinstance(outlet.pdf_pages, (tuple, list)) or not outlet.pdf_pages or any((type(page) is not int or page <= 0 for page in outlet.pdf_pages)):
            raise ValueError('Branch route pages must be positive native integers')
    if multiple is not None:
        from .ip34_multiple_openings import _validate_multiple_review
        _validate_multiple_review(multiple)
    if design is not None:
        review_branch_design(design)
    return captured

def review_closure_opening(*, closure_inside_diameter: Decimal, opening_dimension_ug36: Decimal, flat: bool, outlet: BranchRoute | None=None, planes: tuple[PlaneArea, ...]=(), plane_coverage_confirmed: bool | None=None, zone_per_ip34_confirmed: bool | None=None, opening_count: int=1, multiple: MultipleOpeningReview | None=None, design: BranchDesignEvidence | None=None) -> ClosureOpeningReview:
    """See the public API and extraction documentation."""
    planes = _validate_closure_inputs(planes, outlet, multiple, design, plane_coverage_confirmed, zone_per_ip34_confirmed)
    _validate(closure_inside_diameter, 'closure_inside_diameter', positive=True)
    _validate(opening_dimension_ug36, 'opening_dimension_ug36', positive=True)
    if type(flat) is not bool or type(opening_count) is not int or opening_count < 1:
        raise ValueError('Provide a boolean flat flag and a positive opening_count')
    with localcontext(Context(prec=34)):
        oversized = Fraction(opening_dimension_ug36) * 2 > Fraction(closure_inside_diameter)
    if oversized:
        return ClosureOpeningReview('ip36_flange_recommended' if flat else 'ip37_reducer_recommended')
    findings = []

    def add(field, item, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, f'IP-3.5(c)({item})', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 105))
    inherent = outlet is not None and outlet.status == 'inherent_strength' and (outlet.clauses in _piping_reference('b3112.ip35_openings:116:38'))
    margins = []
    refs = () if inherent else ('UG-37(b)', 'UG-38', 'UG-39')
    if inherent:
        add('outlet_reinforcement', 2, True)
    else:
        add('zone_per_ip34_confirmed', 5, zone_per_ip34_confirmed)
        add('plane_coverage_confirmed', 3, plane_coverage_confirmed if planes else None)
        if len({p.plane_id for p in planes}) != len(planes) or any((not p.plane_id for p in planes)):
            raise ValueError('Plane IDs must be nonempty and unique')
        with localcontext(Context(prec=34)):
            for p in planes:
                for field in ('bpvc_required', 'left_credited', 'right_credited'):
                    _validate(getattr(p, field), field)
                half = Fraction(p.bpvc_required) / 2
                margins.append((p.plane_id, decimal_exact(Fraction(p.left_credited) - half), decimal_exact(Fraction(p.right_credited) - half)))
                add(p.plane_id + ':left', 3, Fraction(p.left_credited) >= half)
                add(p.plane_id + ':right', 3, Fraction(p.right_credited) >= half)
    if opening_count > 1:
        if multiple is not None and len(multiple.opening_margins) != opening_count:
            raise ValueError('Multiple-opening result does not cover opening_count')
        multiple_status = None if multiple is None else multiple.evaluate_area_requirements().status
        multiple_met = None if multiple_status in (None, 'needs_evidence', 'error') else multiple_status in ('met', 'not_applicable')
        add('multiple_opening_reinforcement', 6, multiple_met)
    if design is None:
        add('additional_branch_design_review', 7, None)
    else:
        findings.extend(review_branch_design(design))
    return ClosureOpeningReview('inherent_reinforcement' if inherent else 'area_review', tuple(findings), tuple(margins), refs)

def _closure_opening_link_groups(review, flat):
    groups = {'cedd1c5babf89806e2ec9dae': {'calculated_values': {'route': review.route}}}
    if review.route in ('area_review', 'inherent_reinforcement'):
        groups['d1abdb1ae1439a266104dbf4'] = {'calculated_values': {'route': review.route}}
        groups['3453f577d8b9dbe8f4728380'] = {'calculated_values': {'findings': review.findings}}
    if review.route == 'area_review':
        groups['d3cab149c2ce8e7ef18dfa6f'] = {'calculated_values': {'plane_margins': review.plane_margins}}
        groups['f886d4af2c796c466e6dc65e'] = {'calculated_values': {'bpvc_references': review.bpvc_references}}
    zone = tuple((f for f in review.findings if f.field == 'zone_per_ip34_confirmed'))
    if zone:
        groups[_piping_reference_rc3('rc3:b3112.ip35_openings:161:15')] = {'findings': zone}
        if not flat:
            groups[_piping_reference_rc3('rc3:b3112.ip35_openings:163:19')] = {'findings': zone}
    multiple = tuple((f for f in review.findings if f.field == 'multiple_opening_reinforcement'))
    if multiple:
        groups[_piping_reference_rc3('rc3:b3112.ip35_openings:166:15')] = {'findings': multiple}
    return groups

def validate_closure_opening_stored_case(case, release=None, project_id=None):
    """Replay all five output fields, input scope and conditional source links."""
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_closure_opening':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), ClosureOpeningReview):
            raise ValueError('Closure-opening review is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-3.5' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored closure opening has invalid operation, input or result roles')
    try:
        from .opening_binding import assess_opening
        core_values = dict(values)
        basis = core_values.pop('opening_basis', None)
        from .opening_binding import request_binding
        request_binding(case['wrapper'], values, args, source_release=release, project_id=project_id, resolved=True)
        bound = signature(review_closure_opening).bind(*args, **core_values)
    except TypeError as exc:
        raise ValueError('Stored closure opening does not match the callable') from exc
    expected = review_closure_opening(*args, **core_values)
    codec = native_codec()
    if basis is not None or 'opening_assessment' in payload:
        assessment = assess_opening(core_values, expected, basis, release=release)
        if codec.dumps(payload.get('opening_assessment')) != codec.dumps(assessment):
            raise ValueError('Stored closure opening assessment contradicts its inputs')
    if codec.dumps(payload.get('review')) != codec.dumps(expected):
        raise ValueError('Stored closure opening contradicts its declared inputs')
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip35_openings:202:113') for line in lines)) or (not isinstance(lines[0].get('search_text'), str)) or (not lines[0]['search_text'].startswith('(c) Openings')):
        raise ValueError('Stored closure opening lacks its positioned opening source')
    rows, groups = (payload.get('rule_evidence'), _closure_opening_link_groups(expected, bound.arguments['flat']))
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored closure opening has an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if type(key) is not str or key not in groups or key in seen:
            raise ValueError('Stored closure opening has the wrong linked requirement identity')
        seen.add(key)
        sources = requirement.get('sources')
        if requirement.get('clause_id') != 'IP-3.5' or not isinstance(sources, (tuple, list)) or (not sources) or any((not isinstance(source, Mapping) or type(source.get('pdf_page')) is not int or source['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip35_openings:216:123') for source in sources)) or (codec.dumps({k: v for k, v in row.items() if k != 'requirement'}) != codec.dumps(groups[key])):
            raise ValueError('Stored closure-opening links contradict their native review')
