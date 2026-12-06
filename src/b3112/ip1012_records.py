"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from .provenance import owned_record
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from .ip105_leak_review import _finding
from .ip34_design_evidence import Finding

@owned_record
@dataclass(frozen=True)
class RecordReview:
    retain_until: date
    findings: tuple[Finding, ...]

def review_test_record(*, generated_on: date, planned_or_actual_retained_until: date | None=None, specified_retention_end: date | None=None, records_prepared_by_responsible_organization: bool | None=None, required_testing_and_qc_documentation_complete: bool | None=None) -> RecordReview:
    """See the public API and extraction documentation."""
    for label, value in (('generated_on', generated_on), ('planned_or_actual_retained_until', planned_or_actual_retained_until), ('specified_retention_end', specified_retention_end)):
        if type(value) is not date and (value is not None or label == 'generated_on'):
            raise ValueError(f'{label} must be a date')
        if value is not None and value < generated_on:
            raise ValueError(f'{label} precedes record generation')
    deadline = specified_retention_end
    if deadline is None:
        year = generated_on.year + 5
        day = min(generated_on.day, monthrange(year, generated_on.month)[1])
        deadline = date(year, generated_on.month, day)
    retained = None if planned_or_actual_retained_until is None else planned_or_actual_retained_until >= deadline
    return RecordReview(deadline, (_finding('records_prepared_by_responsible_organization', 'IP-10.12(a)', records_prepared_by_responsible_organization, _piping_reference_rc3('rc3:b3112.ip1012_records:48:63')), _finding('required_testing_and_qc_documentation_complete', 'IP-10.12(a)', required_testing_and_qc_documentation_complete, _piping_reference_rc3('rc3:b3112.ip1012_records:50:65')), _finding('retention_through_required_date', 'IP-10.12(b)', retained, _piping_reference_rc3('rc3:b3112.ip1012_records:51:77'))))

def _validate_record_links(rows, expected, codec):
    from collections.abc import Mapping
    if not isinstance(rows, (tuple, list)) or not rows:
        raise ValueError('Stored test record lacks its linked rule evidence')
    allowed = {codec.dumps(finding) for finding in expected.findings}
    fields = set(RecordReview.__dataclass_fields__)
    ids = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if type(key) is not str or not key.strip() or key in ids:
            raise ValueError('Stored test-record linked requirement has an invalid identity')
        ids.add(key)
        if not any((group in row for group in ('findings', 'calculated_values'))):
            raise ValueError('Stored test-record link omits its result values')
        if 'findings' in row:
            linked = row['findings']
            if not isinstance(linked, (tuple, list)) or not linked or any((codec.dumps(f) not in allowed for f in linked)):
                raise ValueError('Stored test-record linked findings contradict the native review')
        if 'calculated_values' in row:
            values = row['calculated_values']
            if not isinstance(values, Mapping) or not values or any((name not in fields | {'review'} or codec.dumps(value) != codec.dumps(expected if name == 'review' else getattr(expected, name)) for name, value in values.items())):
                raise ValueError('Stored test-record linked values contradict the native review')

def validate_stored_case(case):
    """Recompute the original calendar deadline, all findings and linked values."""
    from collections.abc import Mapping
    from inspect import signature
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'review_ip_test_record':
        if isinstance(payload, Mapping) and isinstance(payload.get('review'), RecordReview):
            raise ValueError('Test-record result is paired with the wrong stored operation')
        return
    values, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-10.12' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))) or args:
        raise ValueError('Stored test record has the wrong clause/input/result/provider roles')
    try:
        signature(review_test_record).bind(**values)
    except TypeError as exc:
        raise ValueError('Stored test-record inputs do not match the callable') from exc
    expected = review_test_record(**values)
    codec = native_codec()
    if codec.dumps(payload.get('review')) != codec.dumps(expected) or codec.dumps(payload.get('findings')) != codec.dumps(expected.findings):
        raise ValueError('Stored test-record native result/findings contradict declared inputs')
    _validate_record_links(payload.get('rule_evidence'), expected, codec)
    sources = payload.get('source_lines')
    if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip1012_records:109:102') for line in sources)):
        raise ValueError('Stored test-record source omits its page or includes an unrelated page')
