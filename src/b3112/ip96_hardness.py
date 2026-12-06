"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol
from collections.abc import Mapping
from enum import Enum
from fractions import Fraction
from .ip34_design_evidence import Finding
from .provenance import SourceSnapshot, ProvenanceIdentity
LIMITS = _piping_reference('b3112.ip96_hardness:14:9')

class HardnessLimitSource(Protocol):

    def qualification_hardness_limits(self, group: str) -> list[dict]:
        ...
POSITIONS = frozenset((f'{zone}:{level}' for zone in ('weld', 'haz_left', 'haz_right') for level in ('top', 'middle', 'bottom')))

def review_hardness_testing_requirement(group, *, limits: HardnessLimitSource, testing_conducted=None):
    """See the public API and extraction documentation."""
    group = _label(group, _piping_reference_rc3('rc3:b3112.ip96_hardness:29:26')).strip().upper()
    if testing_conducted is not None and type(testing_conducted) is not bool:
        raise ValueError('testing_conducted must be bool or None')
    rows = list(_read_limits(limits, group))
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}[testing_conducted]
    finding = Finding('qualification_hardness_testing_conducted', 'IP-9.6.3', status if rows else 'not_applicable', 124)
    return (finding, rows)

@owned_record
@dataclass(frozen=True)
class HardnessSurvey:
    group: str
    method: str
    readings: tuple[tuple[str, Decimal], ...]
    after_pwht: bool
    records_on_wps_pqr: bool | None = None
    design_stress_fraction_of_smys: Decimal | None = None
    wps_includes_pwht: bool | None = None
    alternate_method_specified: bool | None = None
    alternate_survey_specified: bool | None = None
    alternate_survey_completed: bool | None = None
    aluminum: bool = False
    other_limit: Decimal | None = None
    other_limit_source: str | None = None
    test_procedure_conforms: bool | None = None

@owned_record
@dataclass(frozen=True)
class HardnessReview(ProvenanceIdentity):
    limit: Decimal | None
    limit_source: str | None
    exceeded_positions: tuple[str, ...]
    findings: tuple[Finding, ...]
    table_evidence: dict | None = field(default=None, compare=False, repr=False)
    limit_cell: dict | None = field(default=None, compare=False, repr=False)

    def __post_init__(self):
        for name in ('table_evidence', 'limit_cell'):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, SourceSnapshot(value))
        for name in ('exceeded_positions', 'findings'):
            object.__setattr__(self, name, tuple(getattr(self, name)))

def review_qualification_hardness(survey: HardnessSurvey, *, limits: HardnessLimitSource | None=None) -> HardnessReview:
    """Evaluate one material group using readings on the stated test scale."""
    _validate_survey(survey)
    findings = []

    def add(field, item, value):
        if value is not None and type(value) is not bool:
            raise ValueError(f'{field} must be bool or None')
        findings.append(Finding(field, f'IP-9.6.3.{item}', {True: 'met', False: 'not_met', None: 'needs_evidence'}[value], 124))
    hv = survey.method in ('HV5', 'HV10')
    if survey.aluminum:
        add('astm_b648_method', '1(b)', survey.method == 'ASTM B648')
    elif survey.method == 'HRC':
        ratio = survey.design_stress_fraction_of_smys
        if ratio is not None and (not isinstance(ratio, Decimal) or not ratio.is_finite() or ratio < 0):
            raise ValueError('Invalid design stress fraction')
        add('hrc_stress_limit', '1(c)', None if ratio is None else Fraction(ratio) * 3 <= 2)
        add('wps_includes_pwht', '1(c)', survey.wps_includes_pwht)
    elif not hv and survey.method != '15N':
        add('alternate_method_specified', '1(d)', survey.alternate_method_specified)
    add('test_procedure_conforms', '1', survey.test_procedure_conforms)
    readings = dict(survey.readings)
    if len(readings) != len(survey.readings) or any((not name for name in readings)):
        raise ValueError('Survey positions must be nonempty and unique')
    for value in readings.values():
        if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
            raise ValueError('Hardness readings must be finite nonnegative Decimals')
    if survey.alternate_survey_specified is True:
        add('alternate_survey_completed', '1(e)', survey.alternate_survey_completed if readings else None)
    elif not POSITIONS.issubset(readings):
        add('nine_location_survey', '1(e)', None if survey.alternate_survey_specified is None else False)
    else:
        add('nine_location_survey', '1(e)', True)
    limit, source = (None, None)
    evidence = None
    cell = None
    if survey.after_pwht and (not survey.aluminum) and (hv or survey.method == '15N'):
        group = survey.group.strip().upper()
        if limits is None:
            table = LIMITS.get(group)
            if table is not None:
                limit = Decimal(table[_piping_reference_rc3('rc3:b3112.ip96_hardness:120:38') if hv else _piping_reference_rc3('rc3:b3112.ip96_hardness:120:51')])
                source = 'Table IP-9.6.3-1, PDF 125'
        else:
            rows = _read_limits(limits, group)
            if rows:
                evidence = rows[0]
                key = 'vickers_hv_max' if hv else 'rockwell_15n_max'
                limit = Decimal(evidence[key])
                cell = evidence.get('scale_cells', {}).get(key)
                source = f"Table {evidence['table_label']}, PDF {evidence['pdf_page']}"
    if limit is None and survey.other_limit is not None:
        limit = survey.other_limit
        source = survey.other_limit_source
        if not isinstance(limit, Decimal) or not limit.is_finite() or limit <= 0 or (not source) or (not source.strip()):
            raise ValueError('Provide a positive alternate limit with its source')
    exceeded = tuple((name for name, value in readings.items() if limit is not None and value > limit))
    add('hardness_within_limit', '2', not exceeded if readings and limit is not None else None)
    add('records_on_wps_pqr', '3', survey.records_on_wps_pqr)
    return HardnessReview(limit, source, exceeded, tuple(findings), evidence, cell)

def _label(value, role):
    if not isinstance(value, str) or isinstance(value, Enum) or (not value.strip()):
        raise ValueError(f'Provide a nonempty {role} string')
    return value

def _validate_survey(survey):
    if type(survey) is not HardnessSurvey:
        raise ValueError('Provide a native HardnessSurvey')
    _label(survey.group, _piping_reference_rc3('rc3:b3112.ip96_hardness:150:24'))
    _label(survey.method, _piping_reference_rc3('rc3:b3112.ip96_hardness:150:63'))
    for name in ('after_pwht', 'aluminum'):
        if type(getattr(survey, name)) is not bool:
            raise ValueError(f'{name} must be bool')
    for name in _piping_reference('b3112.ip96_hardness:151:16'):
        value = getattr(survey, name)
        if value is not None and type(value) is not bool:
            raise ValueError(f'{name} must be bool or None')
    ratio = survey.design_stress_fraction_of_smys
    if ratio is not None and (type(ratio) is not Decimal or not ratio.is_finite() or ratio < 0):
        raise ValueError('Design stress fraction must be a finite nonnegative Decimal')
    limit = survey.other_limit
    if limit is not None:
        if type(limit) is not Decimal or not limit.is_finite() or limit <= 0:
            raise ValueError('Alternate hardness limit must be a finite positive Decimal')
        _label(survey.other_limit_source, 'alternate limit source')
    elif survey.other_limit_source is not None:
        _label(survey.other_limit_source, 'alternate limit source')
    if not isinstance(survey.readings, (tuple, list)):
        raise ValueError('Survey readings require ordered position/value pairs')
    names = set()
    for reading in survey.readings:
        if not isinstance(reading, (tuple, list)) or len(reading) != 2:
            raise ValueError('Survey reading requires a position/value pair')
        name, value = reading
        _label(name, 'survey position')
        if name in names:
            raise ValueError('Survey positions must be unique')
        names.add(name)
        if type(value) is not Decimal or not value.is_finite() or value < 0:
            raise ValueError('Hardness readings must be finite nonnegative Decimals')

def _read_limits(source, group):
    reader = getattr(source, 'qualification_hardness_limits', None)
    if not callable(reader):
        raise ValueError('Provide a hardness limit source')
    values = reader(group)
    if isinstance(values, (str, bytes, Mapping)):
        raise ValueError('Hardness query requires row records')
    try:
        rows = tuple(values)
    except TypeError as exc:
        raise ValueError('Hardness query is unavailable or malformed') from exc
    if len(rows) > 1:
        raise ValueError(f'Duplicate IP-9.6.3-1 rows for {group}')
    result = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError('Hardness row must be a mapping')
        if _label(row.get('group'), 'catalog material group').strip().upper() != group or type(row.get('table_label')) is not str or row['table_label'] != 'IP-9.6.3-1' or (type(row.get('pdf_page')) is not int) or (row['pdf_page'] < _piping_reference_rc3('rc3:b3112.ip96_hardness:192:75')):
            raise ValueError('Hardness row does not match requested group/source roles')
        for key in ('vickers_hv_max', 'rockwell_15n_max'):
            value = row.get(key)
            if type(value) not in (int, str, Decimal):
                raise ValueError('Hardness table limits require exact numeric roles')
            try:
                limit = Decimal(value)
            except ArithmeticError as exc:
                raise ValueError('Invalid hardness table limit') from exc
            if not limit.is_finite() or limit <= 0:
                raise ValueError('Hardness table limits must be finite and positive')
        cells = row.get('scale_cells', {})
        if not isinstance(cells, Mapping) or any((k in cells and (not isinstance(cells[k], Mapping)) for k in ('vickers_hv_max', 'rockwell_15n_max'))):
            raise ValueError('Hardness scale cells must be source mappings')
        result.append(SourceSnapshot(row))
    return tuple(result)

def validate_stored_case(case):
    """Replay native declarations and captured limits; actual source qualification is separate."""
    wrapper = case.get('wrapper')
    if wrapper not in {'review_qualification_hardness', 'review_ip_construction_qualification_hardness', 'review_ip_qualification_hardness_requirement'}:
        return
    from types import SimpleNamespace
    from .codec import native_codec
    inputs, args, payload = (case.get('inputs'), case.get('args', ()), case.get('result'))
    requirement = wrapper == 'review_ip_qualification_hardness_requirement'
    field = 'group' if requirement else 'survey'
    allowed = {field, 'testing_conducted'} if requirement else {field}
    if not isinstance(inputs, Mapping) or not isinstance(args, (tuple, list)) or len(args) > 1 or (args and field in inputs) or set(inputs) - allowed or case.get('provider_bindings') or (case.get('clause_id') not in {'IP-9.6.3', 'IP-9.6.3.1', 'IP-9.6.3.2', 'IP-9.6.3.3'}):
        raise ValueError('Stored hardness input/source shape is invalid')
    value = args[0] if args else inputs.get(field)
    codec = native_codec()
    if requirement:
        if not isinstance(payload, Mapping):
            raise ValueError('Stored hardness requirement requires a result mapping')
        rows = payload.get('table_evidence')
        expected, rows = review_hardness_testing_requirement(value, limits=SimpleNamespace(qualification_hardness_limits=lambda group: rows), testing_conducted=inputs.get('testing_conducted'))
        findings = (expected,)
        if codec.dumps(payload.get('table_evidence')) != codec.dumps(rows):
            raise ValueError('Stored hardness table rows have invalid roles')
    else:
        actual = payload if wrapper == 'review_qualification_hardness' else payload.get('review') if isinstance(payload, Mapping) else None
        if type(actual) is not HardnessReview:
            raise ValueError('Stored hardness review requires native roles')
        rows = () if actual.table_evidence is None else (actual.table_evidence,)
        expected = review_qualification_hardness(value, limits=SimpleNamespace(qualification_hardness_limits=lambda group: rows))
        if codec.dumps(actual) != codec.dumps(expected):
            raise ValueError('Stored hardness review contradicts input/selected limits')
        if wrapper == 'review_qualification_hardness':
            return
        findings = expected.findings
    if codec.dumps(payload.get('findings')) != codec.dumps(findings):
        raise ValueError('Stored hardness findings contradict input')
    sources = payload.get('source_lines')
    needed = {f.clause.split('(')[0] for f in findings}
    if not isinstance(sources, Mapping) or any((not sources.get(k) for k in needed)) or ('rule_evidence' in payload and (not isinstance(payload['rule_evidence'], (tuple, list)))):
        raise ValueError('Stored hardness result lacks applicable source evidence')
