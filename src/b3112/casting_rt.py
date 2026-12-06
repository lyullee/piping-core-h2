"""Owned RT declarations and strict row/report boundaries, without film reading."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
import math, re
from .pl231_reinforcement import _dimension
from .provenance import SourceSnapshot, provenance_sha256
from .report_store import validate_release

def text(value, name):
    if type(value) is not str or not value.strip():
        raise ValueError(f'{name} must be native nonempty text')
    return value

def standard_name(value):
    if value is None:
        return None
    return ''.join(text(value, 'standard').upper().split()).removeprefix('ASTM')

@dataclass(frozen=True)
class RTReportInput:
    standard: str | None = None
    criteria_level: int | None = None
    full_coverage: bool | None = None
    method_complies: bool | None = None
    reference_comparison_passed: bool | None = None

    def __post_init__(self):
        value = standard_name(self.standard)
        if value == '':
            raise ValueError('Provide the ASTM reference standard designation')
        object.__setattr__(self, 'standard', value)
        if self.criteria_level is not None and (type(self.criteria_level) is not int or self.criteria_level < 1):
            raise ValueError('Provide a positive integer report criteria level')
        for name in ('full_coverage', 'method_complies', 'reference_comparison_passed'):
            if getattr(self, name) is not None and type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} must be bool or None')

@dataclass(frozen=True)
class CastingRTRecord:
    record_id: str
    casting_id: str
    material: str
    report: RTReportInput
    thickness: Fraction | None = None
    unit: str | None = None
    standard_edition: str | None = None
    discontinuity_kind: str | None = None
    discontinuity_codes: tuple[str, ...] = ()
    discontinuity_inventory_complete: bool | None = None
    geometry: Mapping = field(default_factory=dict)
    record_refs: tuple[Mapping, ...] = ()
    source_release: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('record_id', 'casting_id', 'material'):
            text(getattr(self, name), name)
        if not isinstance(self.report, RTReportInput):
            raise ValueError('report must be RTReportInput')
        if self.thickness is None:
            if self.unit is not None:
                raise ValueError('Provide examined thickness with its unit')
        else:
            if type(self.unit) is not str or self.unit not in ('mm', 'in'):
                raise ValueError('Specify mm or in for examined thickness')
            object.__setattr__(self, 'thickness', _dimension(self.thickness, 'examined thickness'))
        for name in ('standard_edition', 'discontinuity_kind'):
            if getattr(self, name) is not None:
                text(getattr(self, name), name)
        if isinstance(self.discontinuity_codes, str):
            raise ValueError('Provide a sequence of discontinuity codes')
        codes = tuple(self.discontinuity_codes)
        if any((type(code) is not str or not code for code in codes)) or len(set(codes)) != len(codes):
            raise ValueError('Discontinuity codes must be unique native nonempty text')
        if self.discontinuity_inventory_complete is not None and type(self.discontinuity_inventory_complete) is not bool:
            raise ValueError('discontinuity_inventory_complete must be bool or None')
        refs = tuple(self.record_refs)
        for reference in refs:
            if not isinstance(reference, Mapping):
                raise ValueError('RT record reference must be a mapping')
            text(reference.get('uri'), 'record reference uri')
            if type(reference.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}', reference['sha256']) is None:
                raise ValueError('RT record reference requires a SHA256 declaration')
        release = dict(self.source_release)
        if any((type(key) is not str or (value is not None and type(value) is not str) for key, value in release.items())):
            raise ValueError('RT source release requires native keys and values')
        if release:
            release = validate_release(release)
        object.__setattr__(self, 'source_release', SourceSnapshot(release))
        object.__setattr__(self, 'geometry', SourceSnapshot(self.geometry))
        object.__setattr__(self, 'record_refs', tuple((SourceSnapshot(row) for row in refs)))
        object.__setattr__(self, 'discontinuity_codes', codes)

def resolve_report(*, material, thickness, unit, report, record):
    if not isinstance(report, RTReportInput):
        raise ValueError('Expected RTReportInput')
    if material is not None:
        text(material, 'material')
    if unit is not None and (type(unit) is not str or unit not in ('mm', 'in')):
        raise ValueError('Specify native mm or in for examined thickness')
    if record is not None:
        if not isinstance(record, CastingRTRecord):
            raise ValueError('report_record must be CastingRTRecord')
        if any((getattr(report, name) is not None for name in _piping_reference('b3112.casting_rt:83:60'))):
            raise ValueError('Use report_record or separate report arguments, not both')
        if material is not None and material != record.material:
            raise ValueError('RT record material conflicts with selected material')
        if unit is not None and unit != record.unit:
            raise ValueError('RT record unit conflicts with selected unit')
        if thickness is not None and _dimension(thickness, 'examined thickness') != record.thickness:
            raise ValueError('RT record thickness conflicts with selected thickness')
        return (record.material, record.thickness, record.unit, record.report)
    return (material, thickness, unit, report)

def validate_inventory(casting_ids, reports):
    if not isinstance(casting_ids, (tuple, list)) or not casting_ids:
        raise ValueError('RT casting IDs require an explicit nonempty inventory')
    for casting_id in casting_ids:
        text(casting_id, 'casting ID')
    if len(set(casting_ids)) != len(casting_ids):
        raise ValueError('Duplicate RT casting ID')
    if not isinstance(reports, Mapping) or set(reports) - set(casting_ids):
        raise ValueError('RT reports must belong to the declared casting inventory')
    for casting_id, report in reports.items():
        text(casting_id, 'casting ID')
        if not isinstance(report, Mapping):
            raise ValueError('Each RT report must be a mapping of wrapper arguments')
        record = report.get('report_record')
        if record is not None and (not isinstance(record, CastingRTRecord) or record.casting_id != casting_id):
            raise ValueError('RT report record belongs to another casting')
    return tuple(casting_ids)

def validate_stored_case(case, release):
    """Validate consumed RT declarations using pure rules, without reading films/DB."""
    wrapper = case.get('wrapper')
    if wrapper not in ('review_supplementary_casting_factors', 'review_casting_quality_factor'):
        return
    values = case['inputs']
    result = case.get('result')
    if not isinstance(result, Mapping):
        raise ValueError('Casting result requires its native envelope')
    inventory = values.get('rt_inventory')
    if wrapper == 'review_casting_quality_factor':
        basic = result.get('basic_review')
        candidates = basic.get('candidates', ()) if isinstance(basic, Mapping) else ()
        used = isinstance(basic, Mapping) and basic.get('status') == 'met' and (len(candidates) == 1) and ('3' in candidates[0]['note_labels'])
        if not used:
            return
        result = result.get('supplementary_review')
        if not isinstance(result, Mapping):
            raise ValueError('Casting quality result lacks its supplementary review')
    actual = result.get('rt_inventory_review')
    if inventory is None:
        if actual is not None:
            raise ValueError('Stored RT inventory has no original input')
        return
    if not isinstance(inventory, Mapping) or set(inventory) != {'casting_ids', 'reports'}:
        raise ValueError('Invalid stored RT inventory arguments')
    ids = validate_inventory(inventory['casting_ids'], inventory['reports'])
    if not isinstance(actual, Mapping):
        raise ValueError('Stored casting result omits its RT inventory review')
    reviews = actual.get('casting_reviews')
    if not isinstance(reviews, Mapping) or set(reviews) != set(inventory['reports']):
        raise ValueError('Stored RT report inventory differs')
    states = []
    for casting_id, inputs in inventory['reports'].items():
        _validate_report(inputs, reviews[casting_id], release)
        states.append(reviews[casting_id]['note_3b_met'])
    missing = [item for item in ids if item not in reviews]
    met = False if False in states else None if missing or None in states else True
    expected = dict(note_3b_met=met, casting_ids=ids, missing_report_ids=missing, casting_reviews=reviews)
    if provenance_sha256(actual) != provenance_sha256(expected):
        raise ValueError('Stored RT inventory summary differs from its report declarations')

def _validate_report(inputs, actual, release):
    from .ip228_casting_quality import _review_casting_rt_report
    if not isinstance(actual, Mapping):
        raise ValueError('Stored RT report requires its result envelope')
    allowed = _piping_reference('b3112.casting_rt:142:12')
    if set(inputs) - allowed:
        raise ValueError('Unknown stored RT report input')
    report = RTReportInput(**{name: inputs.get(name) for name in _piping_reference('b3112.casting_rt:144:62')})
    record = inputs.get('report_record')
    material, thickness, unit, report = resolve_report(material=inputs.get('material'), thickness=inputs.get('thickness'), unit=inputs.get('unit'), report=report, record=record)
    if record is not None and record.source_release and any((release.get(k) != v for k, v in record.source_release.items())):
        raise ValueError('Stored RT record source release differs')
    row = actual.get('source_row')
    if row is None:
        candidates = actual.get('candidates')
        if not isinstance(candidates, list) or len(candidates) == 1:
            raise ValueError('Stored unselected RT criteria inventory differs')
        for candidate in candidates:
            own_row(candidate)
        expected = dict(status='needs_evidence' if candidates else 'no_match', note_3b_met=None, findings=(), candidates=candidates, source_row=None, report_inputs=report, report_record=record, report_evaluation='not_evaluated_no_unique_criterion', unused_report_fields=tuple((name for name in _piping_reference('b3112.casting_rt:155:56') if getattr(report, name) is not None)), film_interpretation='caller_declaration_not_performed', record_authenticity='not_authenticated', engineering_approval='not_evaluated')
    else:
        row = own_row(row)
        if row['material'] != material:
            raise ValueError('Stored RT criterion material differs')
        if thickness is not None:
            value = _dimension(thickness, 'examined thickness')
            bounds = row['thickness_' + unit]
            if bounds is not None and (bounds[0] is not None and value <= Fraction(bounds[_piping_reference_rc3('rc3:b3112.casting_rt:164:89')]) or value > Fraction(bounds[_piping_reference_rc3('rc3:b3112.casting_rt:164:119')])):
                raise ValueError('Stored RT criterion thickness differs')
        arguments = {'report_record': record} if record is not None else {name: getattr(report, name) for name in _piping_reference('b3112.casting_rt:163:109')}
        expected = _review_casting_rt_report(row, **arguments)
        expected['source_validation'] = 'snapshot_catalog_record'
    canonical_release = {name: release.get(name) for name in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}
    expected.update(selection_inputs=SourceSnapshot(dict(material=material, thickness=thickness, unit=unit)), source_release=SourceSnapshot(canonical_release))
    if set(actual) != set(expected) or any((provenance_sha256(actual[key]) != provenance_sha256(value) for key, value in expected.items())):
        raise ValueError('Stored RT report differs from its original inputs and declared criterion')

def own_row(row):
    if not isinstance(row, Mapping):
        raise ValueError('RT criteria row must be a mapping')
    required = _piping_reference('b3112.casting_rt:173:13')
    if not required <= row.keys():
        raise ValueError('Incomplete RT criteria source row')
    if row['table_label'] != 'IP-2.2.8-2' or type(row['pdf_page']) is not int or row['pdf_page'] < _piping_reference_rc3('rc3:b3112.casting_rt:177:95'):
        raise ValueError('Invalid RT criteria source identity')
    for name in ('material', 'standard', 'organization', 'discontinuity_kind'):
        text(row[name], name)
    if row['organization'] != 'ASTM':
        raise ValueError('RT table requires its ASTM reference')
    if row['level_or_class'] is not None and (type(row['level_or_class']) is not int or row['level_or_class'] < 1):
        raise ValueError('Invalid source level/class')
    for unit in ('mm', 'in'):
        bounds = row['thickness_' + unit]
        if bounds is None:
            continue
        if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
            raise ValueError('Invalid printed RT thickness interval')
        lower, upper = bounds

        def bound(value, label, allow_zero=False):
            if isinstance(value, str):
                try:
                    value = Fraction(value)
                except (ValueError, ZeroDivisionError) as error:
                    raise ValueError('Invalid printed numeric RT bound') from error
            return _dimension(value, label, allow_zero=allow_zero)
        upper = bound(upper, 'source upper thickness')
        if lower is not None and bound(lower, 'source lower thickness', allow_zero=True) >= upper:
            raise ValueError('Invalid printed RT interval order')
    codes = row['discontinuity_codes']
    if not isinstance(codes, (list, tuple)) or any((not isinstance(code, str) or not code for code in codes)) or len(set(codes)) != len(codes):
        raise ValueError('Invalid source discontinuity codes')
    if not isinstance(row['source_rows'], (list, tuple)) or not row['source_rows']:
        raise ValueError('RT criteria require positioned source rows')
    ordinals = []
    for line in row['source_rows']:
        if not isinstance(line, (list, tuple)) or not line:
            raise ValueError('RT criteria source line is empty')
        for word in line:
            if not isinstance(word, Mapping) or type(word.get('ordinal')) is not int or word['ordinal'] < 1:
                raise ValueError('Invalid RT source word ordinal')
            coords = [word.get(key) for key in ('x0', 'top', 'x1', 'bottom')]
            if any((type(value) not in (int, float) or not math.isfinite(value) for value in coords)) or coords[0] > coords[2] or coords[1] > coords[3]:
                raise ValueError('Invalid RT source word coordinates')
            text(word.get('text'), 'source word text')
            ordinals.append(word['ordinal'])
    if len(ordinals) != len(set(ordinals)):
        raise ValueError('Duplicate RT source words')
    return SourceSnapshot(row)
