"""Evidence checks for increased longitudinal weld factors in IP-2.2.9(b)."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, replace
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .pl231_reinforcement import _dimension

@owned_record
@dataclass(frozen=True)
class RadiographyEvidence:
    beyond_product_specification: bool | None = None
    method_complies: bool | None = None
    acceptance_criteria_met: bool | None = None
    full_coverage: bool | None = None
    all_welder_intervals_accounted_for: bool | None = None
    minimum_spot_length: Fraction | None = None
    length_unit: str | None = None

@owned_record
@dataclass(frozen=True)
class WeldInterval:
    weld_id: str
    welder_id: str
    start: Fraction
    end: Fraction

def summarize_spot_radiography(evidence, *, weld_intervals, accepted_rt_spans, length_unit):
    """Measure accepted RT coverage in each declared welder inspection interval."""
    _validated_radiography_evidence(evidence)
    _validate_rt_unit(length_unit)
    limits = _piping_reference('b3112.ip229_joint_quality:37:13')
    if length_unit not in limits:
        raise ValueError('Specify mm or ft for weld station coordinates')
    if evidence.minimum_spot_length is not None or evidence.length_unit is not None:
        raise ValueError('Provide interval records or a spot-length summary')
    intervals = _measure_intervals(weld_intervals, accepted_rt_spans, window_limit=limits[length_unit])
    coverage = tuple(((interval, interval.end - interval.start - sum((end - start for start, end in gaps), Fraction())) for interval, gaps in intervals))
    summary = replace(evidence, minimum_spot_length=min((length for _, length in coverage), default=None), length_unit=length_unit, all_welder_intervals_accounted_for=evidence.all_welder_intervals_accounted_for if coverage else None)
    return (summary, coverage)

def summarize_full_radiography(evidence, *, weld_intervals, accepted_rt_spans, inventory_complete=None):
    """Check full coverage on a common station scale and return uncovered spans."""
    _validated_radiography_evidence(evidence)
    if evidence.full_coverage is not None:
        raise ValueError('Provide interval records or a full-coverage summary')
    if inventory_complete is not None and type(inventory_complete) is not bool:
        raise ValueError('inventory_complete must be boolean or unknown')
    intervals = _measure_intervals(weld_intervals, accepted_rt_spans)
    full = False if any((gaps for _, gaps in intervals)) else True if intervals and inventory_complete else None
    return (replace(evidence, full_coverage=full), intervals)

def _measure_intervals(weld_intervals, accepted_rt_spans, *, window_limit=None):

    def grouped(records, *, window_limit=None):
        by_weld = {}
        for record in records:
            _validate_weld_interval(record)
            if not record.weld_id or not record.welder_id:
                raise ValueError('Provide weld and welder identifiers')
            start = _rt_dimension(record.start, 'interval start', allow_zero=True)
            end = _rt_dimension(record.end, 'interval end')
            if end <= start or (window_limit is not None and end - start > window_limit):
                raise ValueError('Invalid inspection interval length')
            by_weld.setdefault((record.weld_id, record.welder_id), []).append((start, end))
        return {key: sorted(spans) for key, spans in by_weld.items()}
    windows = grouped(weld_intervals, window_limit=window_limit)
    radiographs = grouped(accepted_rt_spans)
    coverage = []
    for key, intervals in windows.items():
        if any((left[1] > right[0] for left, right in zip(intervals, intervals[1:]))):
            raise ValueError(f'Overlapping inspection intervals for {key}')
        for start, end in intervals:
            gaps = []
            covered_until = start
            for shot_start, shot_end in radiographs.get(key, ()):
                left, right = (max(covered_until, shot_start), min(end, shot_end))
                if right > left:
                    if left > covered_until:
                        gaps.append((covered_until, left))
                    covered_until = right
            if covered_until < end:
                gaps.append((covered_until, end))
            coverage.append((WeldInterval(*key, start, end), tuple(gaps)))
    return tuple(coverage)

def review_increased_factor(examination, evidence: RadiographyEvidence):
    """See the public API and extraction documentation."""
    validate_joint_selectors(None, examination)
    _validated_radiography_evidence(evidence)
    if examination not in {'spot_radiography', 'full_radiography'}:
        raise ValueError('Select spot or full radiography for an increased factor')
    checks = [('beyond_product_specification', 'IP-2.2.9(b)', evidence.beyond_product_specification), ('method_complies', 'IP-10.4.5.3', evidence.method_complies), ('acceptance_criteria_met', 'Table IP-10.4.3-1', evidence.acceptance_criteria_met)]
    if examination == 'full_radiography':
        checks.append(('full_coverage', 'Table IP-2.2.9-1', evidence.full_coverage))
    else:
        checks.append(('all_welder_intervals_accounted_for', 'Table IP-2.2.9-1 Note (1)', evidence.all_welder_intervals_accounted_for))
        meets_length = None
        if evidence.minimum_spot_length is not None:
            thresholds = _piping_reference('b3112.ip229_joint_quality:119:25')
            if evidence.length_unit not in thresholds:
                raise ValueError('Specify mm or ft for the spot length')
            length = _rt_dimension(evidence.minimum_spot_length, 'minimum spot length', allow_zero=True)
            meets_length = length >= thresholds[evidence.length_unit]
        checks.append(('minimum_spot_length', 'Table IP-2.2.9-1 Note (1)', meets_length))
    pages = _piping_reference('b3112.ip229_joint_quality:125:12')
    findings = []
    for field, clause, value in checks:
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be boolean or unknown')
        status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[value]
        findings.append(Finding(field, clause, status, pages.get(clause, 94)))
    return tuple(findings)

def _rt_dimension(value, label, *, allow_zero=False):
    if isinstance(value, Enum):
        raise ValueError(f'{label} requires an exact quantity outside Enum domains')
    return _dimension(value, label, allow_zero=allow_zero)

def _validate_rt_unit(value):
    if not isinstance(value, str) or isinstance(value, Enum) or value not in ('mm', 'ft'):
        raise ValueError('Specify native mm or ft for radiography lengths')

def validate_joint_selectors(joint, examination):
    if joint is not None and (not isinstance(joint, str) or isinstance(joint, Enum) or (not joint.strip())):
        raise ValueError('Joint requires a nonempty string outside Enum domains')
    if not isinstance(examination, str) or isinstance(examination, Enum) or examination not in ('spot_radiography', 'full_radiography'):
        raise ValueError('Select native spot_radiography or full_radiography')

def _validated_radiography_evidence(evidence):
    if type(evidence) is not RadiographyEvidence:
        raise ValueError('Provide native RadiographyEvidence')
    for name in _piping_reference('b3112.ip229_joint_quality:156:16'):
        value = getattr(evidence, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be boolean or unknown')
    if evidence.length_unit is not None:
        _validate_rt_unit(evidence.length_unit)
    if evidence.minimum_spot_length is not None:
        _rt_dimension(evidence.minimum_spot_length, 'minimum spot length', allow_zero=True)
        _validate_rt_unit(evidence.length_unit)
    return evidence

def _validate_weld_interval(record):
    if type(record) is not WeldInterval:
        raise ValueError('Provide native WeldInterval records')
    for name in ('weld_id', 'welder_id'):
        value = getattr(record, name)
        if not isinstance(value, str) or isinstance(value, Enum) or (not value.strip()):
            raise ValueError('Provide nonempty weld/welder string identifiers outside Enum domains')

def validate_joint_row(row, joint, examination):
    """Check the four printed increased-factor rows on source94, without actual NDE approval."""
    from collections.abc import Mapping
    validate_joint_selectors(joint, examination)
    if joint not in ('electric_fusion_single_butt', 'electric_fusion_double_butt'):
        raise ValueError('Increased factor requires a supported electric-fusion butt joint')
    if not isinstance(row, Mapping) or row.get('table_label') != 'IP-2.2.9-1' or type(row.get('pdf_page')) is not int or (row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip229_joint_quality:186:74')) or (row.get('joint') != joint) or (row.get('examination') != examination):
        raise ValueError('Increased-factor row has the wrong source/joint/examination identity')
    expected = Fraction(_piping_reference_rc3('rc3:b3112.ip229_joint_quality:189:24'), _piping_reference_rc3('rc3:b3112.ip229_joint_quality:189:27')) if examination == 'spot_radiography' else Fraction(_piping_reference_rc3('rc3:b3112.ip229_joint_quality:189:82'))
    token = row.get('factor')
    word = row.get('factor_source_word')
    if not isinstance(token, str) or isinstance(token, Enum) or (not isinstance(word, Mapping)) or (not isinstance(word.get('text'), str)):
        raise ValueError('Increased-factor row lacks its printed numeric tokens')
    try:
        matches = Fraction(token) == expected and Fraction(word['text']) == expected
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError('Increased-factor row has an invalid numeric token') from exc
    if not matches or not row.get('source_rows') or (examination == 'spot_radiography' and (not row.get('note_rows'))):
        raise ValueError('Increased-factor row contradicts the printed source94 value/note')
    return expected

def validate_rt_context(wrapper, inputs, args, unit_basis):
    if wrapper != 'review_ip_longitudinal_joint_increase' or inputs.get('examination') != 'spot_radiography':
        return
    records = inputs.get('spot_interval_records')
    if records is not None:
        from collections.abc import Mapping
        if not isinstance(records, Mapping):
            raise ValueError('Provide spot interval keyword records')
        unit = records.get('length_unit')
    else:
        evidence = inputs.get('evidence')
        unit = None if evidence is None else _validated_radiography_evidence(evidence).length_unit
    if unit is not None and unit_basis.get('length') not in (None, unit):
        raise ValueError('Radiography station/spot length unit conflicts with the context')

def _replay_increase_call(*, joint, examination, evidence=None, spot_interval_records=None, full_interval_records=None):
    validate_joint_selectors(joint, examination)
    evidence = RadiographyEvidence() if evidence is None else evidence
    extras = {}
    if spot_interval_records is not None:
        if examination != 'spot_radiography':
            raise ValueError('Spot interval records apply to spot radiography')
        evidence, coverage = summarize_spot_radiography(evidence, **spot_interval_records)
        extras['interval_coverage'] = coverage
    if full_interval_records is not None:
        if examination != 'full_radiography':
            raise ValueError('Full interval records apply to full radiography')
        evidence, gaps = summarize_full_radiography(evidence, **full_interval_records)
        extras['interval_gaps'] = gaps
    findings = review_increased_factor(examination, evidence)
    statuses = {f.status for f in findings}
    status = 'not_met' if 'not_met' in statuses else 'needs_evidence' if 'needs_evidence' in statuses else 'met'
    return (findings, status, extras)

def validate_joint_stored_case(case):
    """Replay findings, exact coverage/gaps and eligible source94 factor from declared inputs."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_longitudinal_joint_increase':
        marker = payload.get('source_row') if isinstance(payload, Mapping) else None
        if isinstance(marker, Mapping) and marker.get('table_label') == 'IP-2.2.9-1':
            raise ValueError('Joint-factor result is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-2.2.9' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))):
        raise ValueError('Stored joint-factor review has the wrong clause/input/result/provider roles')
    try:
        signature(_replay_increase_call).bind(*args, **values)
    except TypeError as exc:
        raise ValueError('Stored joint-factor inputs do not match the callable') from exc
    findings, status, extras = _replay_increase_call(*args, **values)
    factor = validate_joint_row(payload.get('source_row'), values['joint'], values['examination'])
    expected = {'findings': findings, 'status': status, 'factor': factor if status == 'met' else None, **extras}
    codec = native_codec()
    if any((codec.dumps(payload.get(name)) != codec.dumps(value) for name, value in expected.items())):
        raise ValueError('Stored joint-factor findings/factor/coverage contradict declared inputs')
    if any((name in payload and name not in extras for name in ('interval_coverage', 'interval_gaps'))):
        raise ValueError('Stored joint-factor review contains unrelated interval evidence')
    rows = payload.get('increased_factor_requirement')
    if not isinstance(rows, (tuple, list)) or len(rows) != 1 or (not isinstance(rows[0], Mapping)) or (rows[0].get('id') != '30e949cf71597933aed1628d') or (rows[0].get('clause_id') != 'IP-2.2.9'):
        raise ValueError('Stored joint-factor review lacks the additional-examination requirement')
    sources = rows[0].get('sources')
    if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(row, Mapping) or type(row.get('pdf_page')) is not int or row['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip229_joint_quality:272:159') for row in sources)):
        raise ValueError('Stored additional-examination requirement lacks source92')
