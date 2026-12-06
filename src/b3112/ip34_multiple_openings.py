"""Review documented reinforcement allocations for overlapping branch openings."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
from itertools import combinations
from fractions import Fraction
from .exact import decimal_exact
from .evaluation import Evaluation, CheckResult
from collections.abc import Mapping
import json

@owned_record
@dataclass(frozen=True)
class Opening:
    id: str
    diameter: Decimal
    required_area: Decimal

@owned_record
@dataclass(frozen=True)
class MetalRegion:
    """One nonoverlapping region from the engineering drawing or area model."""
    id: str
    opening_id: str
    credited_area: Decimal

@owned_record
@dataclass(frozen=True)
class OpeningPair:
    left: str
    right: str
    zones_overlap: bool
    center_spacing: Decimal
    intervening_regions: tuple[str, ...] = ()

@owned_record
@dataclass(frozen=True)
class MultipleOpeningReview:
    opening_margins: tuple[tuple[str, Decimal], ...]
    pair_margins: tuple[tuple[str, str, Decimal], ...]
    spacing_advisories: tuple[tuple[str, str], ...]
    clause: str = 'IP-3.4.2(e)'
    pdf_pages: tuple[int, ...] = _piping_reference('b3112.ip34_multiple_openings:49:33')
    nonoverlapping_pairs: tuple[tuple[str, str], ...] = ()

    @property
    def meets_area_requirements(self) -> bool:
        _validate_multiple_review(self)
        return all((row[-1] >= 0 for row in (*self.opening_margins, *self.pair_margins)))

    def evaluate_area_requirements(self, *, expected_opening_ids=None) -> Evaluation:
        """See the public API and extraction documentation."""
        _validate_multiple_review(self)
        identifiers = tuple((row[0] for row in self.opening_margins)) if expected_opening_ids is None else _capture(expected_opening_ids, 'opening inventory')
        for identifier in identifiers:
            _identifier(identifier)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError('Opening inventory has duplicate identifiers')

        def opening_key(identifier):
            return 'opening:' + json.dumps(identifier, ensure_ascii=False)

        def pair_key(left, right):
            return 'pair:' + json.dumps(sorted((left, right)), ensure_ascii=False, separators=(',', ':'))
        targets = tuple((opening_key(i) for i in identifiers)) + tuple((pair_key(a, b) for a, b in combinations(identifiers, 2)))
        checks = []
        for identifier, margin in self.opening_margins:
            checks.append(CheckResult(opening_key(identifier), 'area_margin', 'met' if margin >= 0 else 'not_met', evidence={'margin': margin, 'clause': self.clause}))
        for left, right, margin in self.pair_margins:
            checks.append(CheckResult(pair_key(left, right), 'combined_area_margin', 'met' if margin >= 0 else 'not_met', evidence={'margin': margin, 'clause': self.clause}))
        for left, right in self.nonoverlapping_pairs:
            checks.append(CheckResult(pair_key(left, right), 'combined_area_margin', 'not_applicable', 'Reinforcement zones do not overlap.'))
        return Evaluation('multiple_opening_reinforcement_area', targets, tuple(checks))

def _identifier(value):
    if type(value) is not str or not value.strip():
        raise ValueError('Opening and region identifiers must be nonempty native strings')

def _capture(values, name):
    if isinstance(values, (str, bytes, Mapping)) or values is None:
        raise ValueError(f'{name} requires an inventory, not text or a mapping')
    try:
        return tuple(values)
    except TypeError as exc:
        raise ValueError(f'{name} requires an iterable inventory') from exc

def _validate_multiple_inputs(openings, regions, pairs):
    """Capture once, preserve ordered inputs, and validate even unused references."""
    captured = []
    for values, cls, names in ((openings, Opening, ('id',)), (regions, MetalRegion, ('id', 'opening_id')), (pairs, OpeningPair, ('left', 'right'))):
        rows = _capture(values, cls.__name__)
        for row in rows:
            if type(row) is not cls:
                raise ValueError(f'{cls.__name__} requires native records')
            for name in names:
                _identifier(getattr(row, name))
        if isinstance(values, (set, frozenset)):
            rows = tuple(sorted(rows, key=lambda row: tuple((getattr(row, n) for n in names))))
        captured.append(rows)
    openings, regions, pairs = captured
    by_region = {row.id: row for row in regions}
    for pair in pairs:
        references = pair.intervening_regions
        if not isinstance(references, (tuple, list, set, frozenset)):
            raise ValueError('Intervening regions require an explicit identifier inventory')
        for identifier in references:
            _identifier(identifier)
        if len(set(references)) != len(references):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:125:29'))
        if any((identifier not in by_region or by_region[identifier].opening_id not in (pair.left, pair.right) for identifier in references)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:128:29'))
    return (openings, regions, pairs)

def _validate_multiple_review(review):
    """Validate consumed result roles without treating partial coverage as complete."""
    if type(review) is not MultipleOpeningReview:
        raise ValueError('Expected a native multiple-opening review')
    opening_ids, pair_ids, nonoverlap_ids, advisory_ids = (set(), set(), set(), set())
    for rows, size, seen, margin in ((review.opening_margins, _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:138:33'), opening_ids, True), (review.pair_margins, _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:139:30'), pair_ids, True), (review.nonoverlapping_pairs, _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:140:38'), nonoverlap_ids, False), (review.spacing_advisories, _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:141:36'), advisory_ids, False)):
        if not isinstance(rows, (tuple, list)):
            raise ValueError('Review rows require an ordered inventory')
        for row in rows:
            if not isinstance(row, (tuple, list)) or len(row) != size:
                raise ValueError('Review row has the wrong field roles')
            names = row[:-1] if margin else row
            for name in names:
                _identifier(name)
            key = names[0] if len(names) == 1 else frozenset(names)
            if key in seen or (len(names) == 2 and len(key) != 2):
                raise ValueError('Review contains duplicate or self-pair identifiers')
            seen.add(key)
            if margin and (not isinstance(row[-1], Decimal) or not row[-1].is_finite()):
                raise ValueError('Area margins must be finite Decimals')
    if pair_ids & nonoverlap_ids or not advisory_ids <= pair_ids:
        raise ValueError('Review has contradictory overlap or advisory records')
    _identifier(review.clause)
    if not isinstance(review.pdf_pages, (tuple, list)) or not review.pdf_pages or any((type(page) is not int or page <= 0 for page in review.pdf_pages)):
        raise ValueError('Review source pages must be positive native integers')

def review_multiple_openings(openings: tuple[Opening, ...], regions: tuple[MetalRegion, ...], pairs: tuple[OpeningPair, ...], *, extruded: bool=False) -> MultipleOpeningReview:
    """See the public API and extraction documentation."""
    openings, regions, pairs = _validate_multiple_inputs(openings, regions, pairs)
    by_id = {opening.id: opening for opening in openings}
    if len(by_id) != len(openings) or len(by_id) < 2 or (not all(by_id)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:177:25'))
    by_region = {region.id: region for region in regions}
    if len(by_region) != len(regions) or not all(by_region):
        raise ValueError('Each region can be credited only once')
    expected = {frozenset(pair) for pair in combinations(by_id, 2)}
    given = {frozenset((pair.left, pair.right)) for pair in pairs}
    if given != expected or len(given) != len(pairs):
        raise ValueError('Provide one overlap record for each pair of openings')

    def valid(value, *, positive=False):
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0 or (positive and value == 0):
            raise ValueError('Areas and distances must be finite nonnegative Decimals; diameters must be positive')
    if type(extruded) is not bool:
        raise ValueError('extruded must be bool')
    areas = dict.fromkeys(by_id, Fraction(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:191:42')))
    with localcontext(Context(prec=34)):
        for opening in openings:
            valid(opening.diameter, positive=True)
            valid(opening.required_area)
        for region in regions:
            valid(region.credited_area)
            if region.opening_id not in by_id:
                raise ValueError(f'Unknown opening {region.opening_id}')
            areas[region.opening_id] += Fraction(region.credited_area)
        margins, advisories, nonoverlap = ([], [], [])
        for pair in pairs:
            valid(pair.center_spacing)
            if type(pair.zones_overlap) is not bool:
                raise ValueError('zones_overlap must be bool')
            if not pair.zones_overlap:
                nonoverlap.append((pair.left, pair.right))
                continue
            left, right = (by_id[pair.left], by_id[pair.right])
            ids = set(pair.intervening_regions)
            if len(ids) != len(pair.intervening_regions):
                raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:212:33'))
            if any((i not in by_region or by_region[i].opening_id not in (left.id, right.id) for i in ids)):
                raise ValueError(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:214:33'))
            area = sum((Fraction(by_region[i].credited_area) for i in pair.intervening_regions), Fraction(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:215:106')))
            margins.append((left.id, right.id, decimal_exact(area - (Fraction(left.required_area) + Fraction(right.required_area)) / _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:216:125'))))
            if Fraction(pair.center_spacing) < Fraction(_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:217:56'), _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:217:58')) * (Fraction(left.diameter) + Fraction(right.diameter)):
                advisories.append((left.id, right.id))
        opening_margins = tuple(((o.id, decimal_exact(areas[o.id] - Fraction(o.required_area))) for o in openings))
    return MultipleOpeningReview(opening_margins, tuple(margins), tuple(advisories), 'IP-3.4.3(g) / IP-3.4.2(e)' if extruded else 'IP-3.4.2(e)', _piping_reference('b3112.ip34_multiple_openings:221:8'), tuple(nonoverlap))

def validate_multiple_openings_stored_case(case):
    """Replay native outputs, scoped evaluation and declared source/link roles."""
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_branch_openings':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), MultipleOpeningReview):
            raise ValueError('Multiple-opening review is paired with the wrong operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') not in ('IP-3.4.2', 'IP-3.4.3') or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored openings have invalid clause, provider, input or result roles')
    try:
        bound = signature(review_multiple_openings).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored openings do not match the callable') from exc
    bound.apply_defaults()
    expected = review_multiple_openings(*args, **values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected) or codec.dumps(payload.get('evaluation')) != codec.dumps(expected.evaluate_area_requirements().as_dict()):
        raise ValueError('Stored opening review or evaluation contradicts its inputs')
    pages = _piping_reference('b3112.ip34_multiple_openings:250:12')
    groups = _piping_reference('b3112.ip34_multiple_openings:251:13')
    if bound.arguments['extruded']:
        pages['IP-3.4.3'] = _piping_reference('b3112.ip34_multiple_openings:256:28')
        groups[_piping_reference_rc3('rc3:b3112.ip34_multiple_openings:256:15')] = ('IP-3.4.3', _piping_reference_rc3('rc3:b3112.ip34_multiple_openings:256:58'), ('opening_margins', 'pair_margins'))

    def source_pages(rows, expected_pages):
        return isinstance(rows, (tuple, list)) and bool(rows) and all((isinstance(row, Mapping) and type(row.get('pdf_page')) is int and (row['pdf_page'] in expected_pages) for row in rows)) and ({row['pdf_page'] for row in rows} == expected_pages)
    lines = payload.get('source_lines')
    if not isinstance(lines, Mapping) or set(lines) != set(pages) or any((not source_pages(lines[clause], scope) for clause, scope in pages.items())):
        raise ValueError('Stored openings lack their applicable source pages')
    rows = payload.get('rule_evidence')
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored openings have an incomplete linked rule set')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if type(key) is not str or key not in groups or key in seen:
            raise ValueError('Stored openings have the wrong linked requirement identity')
        seen.add(key)
        clause, page, names = groups[key]
        if requirement.get('clause_id') != clause or not source_pages(requirement.get('sources'), {page}) or codec.dumps(row.get('calculated_values')) != codec.dumps({name: getattr(expected, name) for name in names}):
            raise ValueError('Stored opening links contradict their native review')
