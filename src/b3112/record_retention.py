"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from .provenance import SourceSnapshot
from .evaluation import Evaluation, CheckResult
PREPARATION_FIELDS = _piping_reference('b3112.record_retention:12:19')

def valid_date(value, name, *, optional=False):
    if value is None and optional:
        return value
    if type(value) is not date:
        raise ValueError(f'{name} must be a date')
    return value

def identity(value, name):
    if type(value) is not str or not value.strip():
        raise ValueError(f'{name} must be native nonempty text')
    return value

def five_year_anniversary(generated_on):
    valid_date(generated_on, 'generated_on')
    if generated_on.year > 9994:
        return None
    return generated_on.replace(year=generated_on.year + 5, day=28 if (generated_on.month, generated_on.day) == _piping_reference('b3112.record_retention:27:106') else generated_on.day)

@dataclass(frozen=True)
class RetentionDesignBasis:
    reference: str
    document_sha256: str
    specified_retention_date: date
    applicable_record_ids: tuple[str, ...]
    review_status: str = 'needs_review'
    reviewer_reference: str | None = None
    reviewed_on: date | None = None
    authority_status: str = 'not_evaluated'

    def __post_init__(self):
        identity(self.reference, 'design reference')
        valid_date(self.specified_retention_date, 'specified_retention_date')
        if type(self.document_sha256) is not str or len(self.document_sha256) != 64 or any((x not in '0123456789abcdef' for x in self.document_sha256)):
            raise ValueError('Design document requires SHA-256')
        if not isinstance(self.applicable_record_ids, (tuple, list)) or not self.applicable_record_ids:
            raise ValueError('Design basis requires record scope')
        ids = tuple(self.applicable_record_ids)
        for item in ids:
            identity(item, 'record ID')
        if len(set(ids)) != len(ids):
            raise ValueError('Duplicate design record ID')
        if type(self.review_status) is not str or self.review_status not in ('needs_review', 'accepted', 'rejected'):
            raise ValueError('Unknown design review status')
        if self.reviewer_reference is not None:
            identity(self.reviewer_reference, 'reviewer reference')
        if self.review_status in ('accepted', 'rejected'):
            identity(self.reviewer_reference, 'reviewer reference')
            valid_date(self.reviewed_on, 'reviewed_on')
        elif self.reviewed_on is not None:
            valid_date(self.reviewed_on, 'reviewed_on')
        if type(self.authority_status) is not str or self.authority_status != 'not_evaluated':
            raise ValueError('Software cannot authenticate the declared design authority')
        object.__setattr__(self, 'applicable_record_ids', ids)

@dataclass(frozen=True)
class RetentionBasis:
    generated_on: date | None
    default_retention_date: date | None
    selected_retention_date: date | None
    selection: str
    authorization_status: str
    design_basis: RetentionDesignBasis | None = None
    pending: tuple[str, ...] = ()

    def __post_init__(self):
        for name in ('generated_on', 'default_retention_date', 'selected_retention_date'):
            valid_date(getattr(self, name), name, optional=True)
        if type(self.selection) is not str or self.selection not in ('code_default', 'design_override', 'undetermined'):
            raise ValueError('Unknown retention selection')
        if type(self.authorization_status) is not str or self.authorization_status not in ('not_required', 'needs_evidence', 'declared_accepted', 'declared_rejected'):
            raise ValueError('Unknown authorization status')
        if self.design_basis is not None and (not isinstance(self.design_basis, RetentionDesignBasis)):
            raise ValueError('Expected RetentionDesignBasis')
        object.__setattr__(self, 'pending', tuple(self.pending))

def retention_basis(*, generated_on, design_override, design_date, design_basis=None, record_id=None, assessed_on=None):
    valid_date(generated_on, 'generated_on', optional=True)
    valid_date(design_date, 'design_date', optional=True)
    if design_override is not None and type(design_override) is not bool:
        raise ValueError('Design override requires bool or None')
    if design_date is not None and design_override is not True:
        raise ValueError('A design retention date requires an explicit design override')
    if generated_on is not None and design_date is not None and (design_date < generated_on):
        raise ValueError('Design retention date precedes record generation')
    if record_id is not None:
        identity(record_id, 'record_id')
    valid_date(assessed_on, 'assessed_on', optional=True)
    if design_basis is not None and (not isinstance(design_basis, RetentionDesignBasis)):
        raise ValueError('design_retention_basis must be RetentionDesignBasis')
    if design_basis is not None and design_override is not True:
        raise ValueError('Design basis requires an explicit design override')
    default = five_year_anniversary(generated_on) if generated_on is not None else None
    pending = []
    if generated_on is None:
        pending.append('generation_date_missing')
    elif default is None:
        pending.append('default_retention_date_out_of_range')
    if design_override is False:
        return RetentionBasis(generated_on, default, default, 'code_default', 'not_required', pending=tuple(pending))
    if design_override is None:
        return RetentionBasis(generated_on, default, None, 'undetermined', 'needs_evidence', pending=(*pending, 'design_override_policy_unknown'))
    if design_date is None:
        pending.append('design_retention_date_missing')
    status = 'needs_evidence'
    if design_basis is None:
        pending.append('design_retention_basis_missing')
    else:
        if design_date is not None and design_basis.specified_retention_date != design_date:
            raise ValueError('Design basis/date mismatch')
        if record_id is None:
            pending.append('design_record_scope_not_bound')
        elif record_id not in design_basis.applicable_record_ids:
            raise ValueError('Design basis is outside the record scope')
        if assessed_on is None:
            pending.append('design_review_date_not_assessed')
        elif design_basis.reviewed_on is not None and design_basis.reviewed_on > assessed_on:
            pending.append('design_review_is_future')
        if design_basis.review_status == 'needs_review':
            pending.append('design_retention_review_pending')
        elif design_basis.review_status == 'rejected':
            status = 'declared_rejected'
        elif record_id is not None and assessed_on is not None and ('design_review_is_future' not in pending):
            status = 'declared_accepted'
    return RetentionBasis(generated_on, default, design_date, 'design_override', status, design_basis, tuple(pending))

@dataclass(frozen=True)
class ExaminationRecord:
    record_id: str
    generated_on: date | None
    retained_through: date | None = None
    disposed_on: date | None = None
    preparation: Mapping = field(default_factory=dict)
    engineering_design_overrides_retention: bool | None = None
    design_retention_date: date | None = None
    design_retention_basis: RetentionDesignBasis | None = None

    def __post_init__(self):
        identity(self.record_id, 'record_id')
        for name in ('generated_on', 'retained_through', 'disposed_on', 'design_retention_date'):
            valid_date(getattr(self, name), name, optional=True)
        if self.engineering_design_overrides_retention is not None and type(self.engineering_design_overrides_retention) is not bool:
            raise ValueError('Design override requires bool or None')
        if not isinstance(self.preparation, Mapping) or any((type(k) is not str for k in self.preparation)) or set(self.preparation) - set(PREPARATION_FIELDS):
            raise ValueError('Unknown record preparation fields')
        if any((value is not None and type(value) is not bool for value in self.preparation.values())):
            raise ValueError('Preparation requires bool or None')
        if self.design_retention_basis is not None and (not isinstance(self.design_retention_basis, RetentionDesignBasis)):
            raise ValueError('Invalid record design basis')
        for name in ('retained_through', 'disposed_on', 'design_retention_date'):
            value = getattr(self, name)
            if value is not None and self.generated_on is not None and (value < self.generated_on):
                raise ValueError(f'{name} precedes record generation')
        object.__setattr__(self, 'preparation', SourceSnapshot(self.preparation))

@dataclass(frozen=True)
class ExaminationRecordCohort:
    record_reviews: Mapping
    evaluation: Evaluation
    assessed_on: date
    evidence_basis: str = 'caller_declared_inventory_and_dates'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        valid_date(self.assessed_on, 'assessed_on')
        if not isinstance(self.evaluation, Evaluation) or type(self.engineering_approval) is not str or self.engineering_approval != 'not_evaluated':
            raise ValueError('Invalid record cohort result')
        identity(self.evidence_basis, 'cohort evidence basis')
        object.__setattr__(self, 'record_reviews', SourceSnapshot(self.record_reviews))

def review_examination_record_cohort(*, expected_record_ids, records, assessed_on):
    from .gr43_examination import review_examination_records
    valid_date(assessed_on, 'assessed_on')
    if not isinstance(expected_record_ids, (list, tuple)) or not isinstance(records, (list, tuple)):
        raise ValueError('Provide explicit record inventory and records')
    ids = tuple(expected_record_ids)
    for item in ids:
        identity(item, 'record ID')
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate inventory ID')
    rows = {}
    checks = []
    for record in records:
        if not isinstance(record, ExaminationRecord):
            raise ValueError('records must contain ExaminationRecord DTOs')
        if record.record_id not in ids or record.record_id in rows:
            raise ValueError('Unknown or duplicate record ID')
        if record.generated_on is not None and record.generated_on > assessed_on:
            raise ValueError('Record generation is future')
        if record.retained_through is not None and record.retained_through > assessed_on:
            raise ValueError('Future retention plans are not observed retention evidence')
        if record.disposed_on is not None and record.disposed_on > assessed_on:
            raise ValueError('Future disposal is a plan, not an observed event')
        if record.disposed_on is not None and record.retained_through is not None and (record.retained_through > record.disposed_on):
            raise ValueError('Retention evidence extends after disposal')
        through = record.disposed_on if record.disposed_on is not None else record.retained_through
        review = review_examination_records(**dict(record.preparation), generated_on=record.generated_on, retained_through=through, engineering_design_overrides_retention=record.engineering_design_overrides_retention, design_retention_date=record.design_retention_date, design_retention_basis=record.design_retention_basis, record_id=record.record_id, assessed_on=assessed_on)
        rows[record.record_id] = {'record': record, 'review': review}
        for finding in review.findings:
            detail = 'Record evidence or retention policy is unresolved.' if finding.status == 'needs_evidence' else ''
            status = finding.status
            if finding.field == 'minimum_retention_period_met' and record.disposed_on is None and (review.minimum_retention_date is not None) and (assessed_on < review.minimum_retention_date):
                status = 'needs_evidence'
                detail = 'Retention period is ongoing; no final disposition is approved.'
            checks.append(CheckResult(record.record_id, finding.field, status, detail, {'clause': finding.clause, 'pdf_page': finding.pdf_page, 'assessed_on': assessed_on}))
    evaluation = Evaluation('GR-4.12_record_cohort', ids, tuple(checks))
    return ExaminationRecordCohort(rows, evaluation, assessed_on)
