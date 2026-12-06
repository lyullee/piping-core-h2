"""Combined reinforcement of pipeline openings under PL-2.4.1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class Opening:
    id: str
    diameter: Fraction
    required_area: Fraction

@owned_record
@dataclass(frozen=True)
class OpeningPair:
    left: str
    right: str
    center_spacing: Fraction
    adjacent: bool
    intervening_region_ids: tuple[str, ...] = ()

@owned_record
@dataclass(frozen=True)
class MetalRegion:
    """See the public API and extraction documentation."""
    id: str
    strength_adjusted_area: Fraction

@owned_record
@dataclass(frozen=True)
class CombinedReview:
    required_area: Fraction
    credited_area: Fraction
    pair_margins: tuple[tuple[str, str, Fraction], ...]
    excluded_region_ids: tuple[str, ...]
    findings: tuple[Finding, ...]

def needs_combined_reinforcement(center_spacing, diameter_a, diameter_b) -> bool:
    """Apply the strict spacing threshold to two adjacent branches."""
    spacing = _dimension(center_spacing, 'center spacing')
    return spacing < _dimension(diameter_a, 'first diameter') + _dimension(diameter_b, 'second diameter')

def _identifier(value):
    if type(value) is not str or not value.strip():
        raise ValueError('Opening and region IDs must be nonempty native strings')

def review_combined_reinforcement(openings: tuple[Opening, ...], pairs: tuple[OpeningPair, ...], regions: tuple[MetalRegion, ...]) -> CombinedReview:
    """See the public API and extraction documentation."""
    for records, record_type in ((openings, Opening), (pairs, OpeningPair), (regions, MetalRegion)):
        if not isinstance(records, (tuple, list)) or any((not isinstance(item, record_type) for item in records)):
            raise ValueError('Provide native opening, pair and region record inventories')
    for opening in openings:
        _identifier(opening.id)
    for region in regions:
        _identifier(region.id)
    for pair in pairs:
        _identifier(pair.left)
        _identifier(pair.right)
        if not isinstance(pair.intervening_region_ids, (tuple, list)):
            raise ValueError('Intervening region IDs require an explicit inventory')
        for region_id in pair.intervening_region_ids:
            _identifier(region_id)
    by_id = {opening.id: opening for opening in openings}
    if len(by_id) < 2 or len(by_id) != len(openings) or (not all(by_id)):
        raise ValueError(_piping_reference_rc3('rc3:b3112.pl241_multiple_openings:85:25'))
    expected = {frozenset(pair) for pair in combinations(by_id, 2)}
    supplied = {frozenset((pair.left, pair.right)) for pair in pairs}
    if expected != supplied or len(supplied) != len(pairs):
        raise ValueError('Provide one spacing record for each pair')
    areas = {region.id: _dimension(region.strength_adjusted_area, 'region area', allow_zero=True) for region in regions}
    if len(areas) != len(regions) or not all(areas):
        raise ValueError('Metal regions must have unique IDs and must not overlap')
    required = {o.id: _dimension(o.required_area, _piping_reference_rc3('rc3:b3112.pl241_multiple_openings:94:50'), allow_zero=True) for o in openings}
    diameters = {o.id: _dimension(o.diameter, 'opening diameter') for o in openings}
    excluded = set()
    validated_pairs = []
    for pair in pairs:
        if type(pair.adjacent) is not bool:
            raise ValueError('adjacent must be bool')
        ids = set(pair.intervening_region_ids)
        if len(ids) != len(pair.intervening_region_ids) or not ids <= areas.keys():
            raise ValueError('Intervening regions must reference unique known IDs')
        average = (diameters[pair.left] + diameters[pair.right]) / 2
        spacing = _dimension(pair.center_spacing, 'center spacing')
        if len(openings) > 2 and pair.adjacent and (spacing < Fraction(_piping_reference_rc3('rc3:b3112.pl241_multiple_openings:106:70'), _piping_reference_rc3('rc3:b3112.pl241_multiple_openings:106:73')) * average):
            excluded.update(ids)
        validated_pairs.append((pair, average, spacing, ids))
    credited = sum((area for id_, area in areas.items() if id_ not in excluded), Fraction())
    total_required = sum(required.values(), Fraction())
    findings = [Finding('combined_strength', 'PL-2.4.1(a)', 'met' if credited >= total_required else 'not_met', _piping_reference_rc3('rc3:b3112.pl241_multiple_openings:112:76'))]
    margins = []
    if len(openings) > 2:
        for pair, average, spacing, ids in validated_pairs:
            name = f'{pair.left}/{pair.right}'
            findings.append(Finding(f'{name}: center spacing', 'PL-2.4.1(b)', 'met' if spacing >= Fraction(_piping_reference_rc3('rc3:b3112.pl241_multiple_openings:118:65'), _piping_reference_rc3('rc3:b3112.pl241_multiple_openings:118:68')) * average else 'recommendation_not_met', 142))
            area = sum((areas[id_] for id_ in ids - excluded), Fraction())
            margin = area - (required[pair.left] + required[pair.right]) / 2
            margins.append((pair.left, pair.right, margin))
            findings.append(Finding(f'{name}: intervening area', 'PL-2.4.1(b)', 'met' if margin >= 0 else 'not_met', 142))
    return CombinedReview(total_required, credited, tuple(margins), tuple(sorted(excluded)), tuple(findings))

def review_enclosing_opening(*, encloses_all_openings: bool | None, reinforcement_meets_assumed_opening: bool | None):
    """Review the alternate enclosing-opening route under PL-2.4.1(d)."""
    findings = []
    for field, value in (('encloses_all_openings', encloses_all_openings), ('reinforcement_meets_assumed_opening', reinforcement_meets_assumed_opening)):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, 'PL-2.4.1(d)', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 142))
    return tuple(findings)
