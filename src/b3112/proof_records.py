"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from fractions import Fraction
from decimal import Decimal
import hashlib, os
import re
from pathlib import Path
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256
from .report_store import validate_release, valid_key
from .record_retention import valid_date
from .pl25_thermal import _exact
from .gr52_operations import _work_control_finding

class ProofMethod(str, Enum):
    HYDROSTATIC = 'hydrostatic'
    PNEUMATIC = 'pneumatic'

class ProofUnit(str, Enum):
    PSI = 'psi'
    KPA = 'kPa'
    MPA = 'MPa'
    KSI = 'ksi'
    SECOND = 's'
    MINUTE = 'min'
    HOUR = 'h'
    MM = 'mm'
    M = 'm'
    INCH = 'in'
    FOOT = 'ft'
    C = 'C'
    F = 'F'
UNIT_DIMENSIONS = {ProofUnit.PSI: {'pressure', 'stress'}, ProofUnit.KPA: {'pressure', 'stress'}, ProofUnit.MPA: {'pressure', 'stress'}, ProofUnit.KSI: {'pressure', 'stress'}, ProofUnit.SECOND: {'duration'}, ProofUnit.MINUTE: {'duration'}, ProofUnit.HOUR: {'duration'}, ProofUnit.MM: {'length'}, ProofUnit.M: {'length'}, ProofUnit.INCH: {'length'}, ProofUnit.FOOT: {'length'}, ProofUnit.C: {'temperature'}, ProofUnit.F: {'temperature'}}

def _record_key(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} must be native text')
    valid_key(value, name)

def _record_release(value):
    result = validate_release(value)
    if any((type(k) is not str or (v is not None and type(v) is not str) for k, v in result.items())):
        raise ValueError('Proof release fields require native identity text')
    return result

def ids(values, name, *, nonempty=False):
    if not isinstance(values, (tuple, list)):
        raise ValueError(f'{name} requires an explicit inventory')
    result = tuple(values)
    for value in result:
        _record_key(value, name)
    if len(set(result)) != len(result) or (nonempty and (not result)):
        raise ValueError(f'{name} requires distinct IDs')
    return result

def optional_text(value, name):
    if value is not None:
        _record_key(value, name)

def sha(value, name):
    if type(value) is not str or len(value) != 64 or any((x not in '0123456789abcdef' for x in value)):
        raise ValueError(f'{name} must be SHA-256')

@dataclass(frozen=True)
class ProofQuantity:
    value: Fraction | Decimal
    unit: ProofUnit
    dimension: str
    pressure_basis: str | None = None

    def __post_init__(self):
        unit = coerce_enum(ProofUnit, self.unit, field='unit')
        value = _exact(self.value)
        if type(self.dimension) is not str or self.dimension not in UNIT_DIMENSIONS[unit]:
            raise ValueError('Proof quantity dimension/unit mismatch')
        if self.dimension in ('pressure', 'stress', 'duration') and value < 0:
            raise ValueError('Recorded pressure/stress/duration cannot be negative')
        if self.dimension == 'temperature' and value < (Fraction(-_piping_reference_rc3('rc3:b3112.proof_records:83:62'), _piping_reference_rc3('rc3:b3112.proof_records:83:68')) if unit is ProofUnit.C else Fraction(-_piping_reference_rc3('rc3:b3112.proof_records:83:111'), _piping_reference_rc3('rc3:b3112.proof_records:83:117'))):
            raise ValueError(_piping_reference_rc3('rc3:b3112.proof_records:84:29'))
        if self.dimension == 'pressure':
            if type(self.pressure_basis) is not str or self.pressure_basis not in ('gauge', 'absolute', 'differential', 'unspecified'):
                raise ValueError('Recorded pressure requires an explicit convention')
        elif self.pressure_basis is not None:
            raise ValueError('Only pressure has a pressure convention')
        object.__setattr__(self, 'value', self.value if isinstance(self.value, Decimal) else value)
        object.__setattr__(self, 'unit', unit)

@dataclass(frozen=True)
class ProofRecordContext(ProvenanceIdentity):
    project_id: str
    system_id: str
    test_id: str
    test_section_id: str
    record_id: str
    revision: str
    method: ProofMethod
    release: Mapping
    unit_basis: Mapping

    def __post_init__(self):
        for name in _piping_reference('b3112.proof_records:102:20'):
            _record_key(getattr(self, name), name)
        object.__setattr__(self, 'method', coerce_enum(ProofMethod, self.method, field='method'))
        release = _record_release(self.release)
        release.setdefault('staging_sha256', None)
        if not isinstance(self.unit_basis, Mapping):
            raise ValueError('Proof units require a dimension mapping')
        units = dict(self.unit_basis)
        if set(units) != {'pressure', 'stress', 'duration', 'length', 'temperature'}:
            raise ValueError('Proof record requires the five declared quantity dimensions')
        for dimension, value in units.items():
            if type(dimension) is not str:
                raise ValueError('Proof dimension keys require native text')
            unit = coerce_enum(ProofUnit, value, field='value')
            if dimension not in UNIT_DIMENSIONS[unit]:
                raise ValueError('Proof context unit dimension mismatch')
            units[dimension] = unit
        object.__setattr__(self, 'release', SourceSnapshot(release))
        object.__setattr__(self, 'unit_basis', SourceSnapshot(units))

@dataclass(frozen=True)
class ProofComponent:
    component_id: str
    kind: str
    manufacturer: str | None = None
    specification: str | None = None
    smys: ProofQuantity | None = None
    outside_diameter: ProofQuantity | None = None
    wall_thickness: ProofQuantity | None = None

    def __post_init__(self):
        _record_key(self.component_id, 'component_id')
        _record_key(self.kind, 'component kind')
        for name in ('manufacturer', 'specification'):
            optional_text(getattr(self, name), name)
        for name, dimension in (('smys', 'stress'), ('outside_diameter', 'length'), ('wall_thickness', 'length')):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, ProofQuantity) or value.dimension != dimension or value.value <= 0):
                raise ValueError('Component quantity type/dimension/magnitude mismatch')

@dataclass(frozen=True)
class ProofIncident:
    incident_id: str
    kind: str
    description: str
    disposition: str | None = None
    attachment_ids: tuple[str, ...] = ()

    def __post_init__(self):
        _record_key(self.incident_id, 'incident_id')
        _record_key(self.description, 'incident description')
        if type(self.kind) is not str or self.kind not in ('leak', 'failure'):
            raise ValueError('Proof incident requires leak/failure kind')
        optional_text(self.disposition, 'disposition')
        object.__setattr__(self, 'attachment_ids', ids(self.attachment_ids, 'incident attachment'))

@dataclass(frozen=True)
class ProofRecordContent:
    medium: str | None = None
    test_pressure: ProofQuantity | None = None
    test_duration: ProofQuantity | None = None
    test_date: date | None = None
    person_ids: tuple[str, ...] = ()
    operator_id: str | None = None
    contractor_used: bool | None = None
    contractor_id: str | None = None
    environmental_description: str | None = None
    ambient_temperature: ProofQuantity | None = None
    components: tuple[ProofComponent, ...] = ()
    expected_component_ids: tuple[str, ...] = ()
    component_inventory_complete: bool | None = None
    section_description: str | None = None
    leaks_or_failures_occurred: bool | None = None
    incidents: tuple[ProofIncident, ...] = ()
    pressure_volume_plot_applicable: bool | None = None
    plot_nonapplicability_reason: str | None = None
    high_elevation_pressure: ProofQuantity | None = None
    low_elevation_pressure: ProofQuantity | None = None
    measurement_elevation: ProofQuantity | None = None

    def __post_init__(self):
        for name in _piping_reference('b3112.proof_records:174:20'):
            optional_text(getattr(self, name), name)
        valid_date(self.test_date, 'test_date', optional=True)
        for name in ('contractor_used', 'component_inventory_complete', 'leaks_or_failures_occurred', 'pressure_volume_plot_applicable'):
            if getattr(self, name) is not None and type(getattr(self, name)) is not bool:
                raise ValueError('Record applicability flags require bool/None')
        for name, dimension in _piping_reference('b3112.proof_records:179:30'):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, ProofQuantity) or value.dimension != dimension):
                raise ValueError('Record quantity type/dimension mismatch')
        object.__setattr__(self, 'person_ids', ids(self.person_ids, 'test person'))
        expected = ids(self.expected_component_ids, 'expected component')
        object.__setattr__(self, 'expected_component_ids', expected)
        for name, kind, key in (('components', ProofComponent, 'component_id'), ('incidents', ProofIncident, 'incident_id')):
            if not isinstance(getattr(self, name), (tuple, list)):
                raise ValueError('Record inventory requires an explicit tuple/list')
            values = tuple(getattr(self, name))
            if any((not isinstance(value, kind) for value in values)):
                raise ValueError('Record inventory contains an unsupported DTO')
            if len({getattr(value, key) for value in values}) != len(values):
                raise ValueError('Record inventory IDs must be unique')
            object.__setattr__(self, name, values)
        if expected and any((value.component_id not in expected for value in self.components)):
            raise ValueError('Component lies outside expected test section inventory')
        if self.contractor_used is False and self.contractor_id is not None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.proof_records:193:93'))
        if self.leaks_or_failures_occurred is False and self.incidents:
            raise ValueError('No-incident declaration contradicts recorded incidents')

@dataclass(frozen=True)
class ProofAttachment:
    attachment_id: str
    context: ProofRecordContext
    roles: tuple[str, ...]
    uri: str
    sha256: str
    local_path: str | None = None
    created_on: date | None = None

    def __post_init__(self):
        if not isinstance(self.context, ProofRecordContext):
            raise ValueError('Attachment requires a proof record context')
        _record_key(self.attachment_id, 'attachment_id')
        _record_key(self.uri, 'attachment uri')
        sha(self.sha256, 'attachment sha256')
        object.__setattr__(self, 'roles', ids(self.roles, 'attachment role', nonempty=True))
        optional_text(self.local_path, 'local_path')
        valid_date(self.created_on, 'created_on', optional=True)
        if self.local_path is not None:
            path = Path(self.local_path)
            if path.is_absolute() or path.drive or '..' in path.parts:
                raise ValueError('Attachment local_path must remain relative to the explicit root')

@dataclass(frozen=True)
class ProofRetention:
    custodian_id: str | None = None
    useful_life_commitment: bool | None = None
    pipeline_life_end_on: date | None = None
    retain_until_on: date | None = None
    archive_reference: str | None = None

    def __post_init__(self):
        for name in ('custodian_id', 'archive_reference'):
            optional_text(getattr(self, name), name)
        if self.useful_life_commitment is not None and type(self.useful_life_commitment) is not bool:
            raise ValueError('Useful-life commitment requires bool/None')
        for name in ('pipeline_life_end_on', 'retain_until_on'):
            valid_date(getattr(self, name), name, optional=True)

@dataclass(frozen=True)
class ProofSignature:
    signer_id: str
    kind: str
    signed_on: date
    signed_payload_sha256: str
    attachment_id: str
    key_reference: str | None = None

    def __post_init__(self):
        for name in ('signer_id', 'attachment_id'):
            _record_key(getattr(self, name), name)
        if type(self.kind) is not str or self.kind not in ('scan', 'external_digital_signature', 'typed_name'):
            raise ValueError('Unknown signature declaration kind')
        valid_date(self.signed_on, 'signed_on')
        sha(self.signed_payload_sha256, 'signed payload')
        optional_text(self.key_reference, 'signature key reference')

@dataclass(frozen=True)
class ProofReviewDeclaration(ProvenanceIdentity):
    review_id: str
    context: ProofRecordContext
    record_payload_sha256: str
    reviewer_id: str
    reviewed_on: date
    disposition: str
    attachment_ids: tuple[str, ...] = ()
    signature: ProofSignature | None = None

    def __post_init__(self):
        for name in ('review_id', 'reviewer_id'):
            _record_key(getattr(self, name), name)
        if not isinstance(self.context, ProofRecordContext):
            raise ValueError('Review requires record context')
        valid_date(self.reviewed_on, 'reviewed_on')
        sha(self.record_payload_sha256, 'reviewed record payload')
        if type(self.disposition) is not str or self.disposition not in ('needs_review', 'accepted', 'rejected'):
            raise ValueError('Unknown code-review disposition')
        object.__setattr__(self, 'attachment_ids', ids(self.attachment_ids, 'review attachment'))
        if self.signature is not None:
            if not isinstance(self.signature, ProofSignature):
                raise ValueError('Expected signature declaration')
            if self.signature.signer_id != self.reviewer_id or self.signature.signed_payload_sha256 != self.signing_payload_sha256:
                raise ValueError('Signature declaration does not match reviewer/review payload')

    @property
    def signing_payload_sha256(self):
        return provenance_sha256({key: getattr(self, key) for key in _piping_reference('b3112.proof_records:270:67')})

@dataclass(frozen=True)
class ProofTestRecord(ProvenanceIdentity):
    context: ProofRecordContext
    content: ProofRecordContent
    attachments: tuple[ProofAttachment, ...] = ()
    item_attachments: Mapping = field(default_factory=dict)
    retention: ProofRetention | None = None
    review: ProofReviewDeclaration | None = None

    def __post_init__(self):
        if not isinstance(self.context, ProofRecordContext) or not isinstance(self.content, ProofRecordContent):
            raise ValueError('Expected proof context/content DTOs')
        if not isinstance(self.attachments, (tuple, list)):
            raise ValueError('Attachments require an explicit tuple/list')
        if not isinstance(self.item_attachments, Mapping):
            raise ValueError('Item attachments require a mapping')
        attachments = tuple(self.attachments)
        if any((not isinstance(row, ProofAttachment) or row.context != self.context for row in attachments)):
            raise ValueError('Attachment record/test/section/revision/release context mismatch')
        names = ids(tuple((row.attachment_id for row in attachments)), 'attachment inventory')
        signature_ids = {row.attachment_id for row in attachments if 'signature' in row.roles}
        if any(('signature' in row.roles and row.roles != ('signature',) for row in attachments)):
            raise ValueError('Signature evidence must be a detached signature-only attachment')
        object.__setattr__(self, 'attachments', attachments)
        references = {}
        for item, values in self.item_attachments.items():
            if type(item) is not str or item not in ALL_RECORD_FIELDS:
                raise ValueError('Unknown original record item field')
            references[item] = ids(values, 'item attachment')
        for values in references.values():
            if any((value not in names for value in values)):
                raise ValueError('Item references an absent attachment')
            if any((value in signature_ids for value in values)):
                raise ValueError('Detached signature cannot substitute for original record content')
        for incident in self.content.incidents:
            if any((value not in names for value in incident.attachment_ids)):
                raise ValueError('Incident references an absent attachment')
        object.__setattr__(self, 'item_attachments', SourceSnapshot(references))
        for component in self.content.components:
            for name in ('smys', 'outside_diameter', 'wall_thickness'):
                _quantity_frame(getattr(component, name), self.context)
        for name in _piping_reference('b3112.proof_records:304:20'):
            _quantity_frame(getattr(self.content, name), self.context)
        if self.retention is not None and (not isinstance(self.retention, ProofRetention)):
            raise ValueError('Expected ProofRetention')
        if self.review is not None:
            if not isinstance(self.review, ProofReviewDeclaration) or self.review.context != self.context or self.review.record_payload_sha256 != self.record_payload_sha256:
                raise ValueError('Code review is stale or belongs to another record scope')
            refs = (*self.review.attachment_ids, *((self.review.signature.attachment_id,) if self.review.signature else ()))
            if any((value not in names for value in refs)):
                raise ValueError('Review/signature references an absent attachment')
            if self.review.signature is not None and (not any((row.attachment_id == self.review.signature.attachment_id and 'signature' in row.roles for row in attachments))):
                raise ValueError('Signature attachment must declare its signature role')

    @property
    def record_payload_sha256(self):
        payload = {key: getattr(self, key) for key in ('context', 'content', 'item_attachments', 'retention')}
        payload['attachments'] = tuple((row for row in self.attachments if row.roles != ('signature',)))
        return provenance_sha256(payload)

def _quantity_frame(value, context):
    if value is not None and value.unit != context.unit_basis[value.dimension]:
        raise ValueError('Recorded quantity and record unit frame differ')
COMMON_ITEMS = _piping_reference('b3112.proof_records:326:13')
HYDRO_ITEMS = _piping_reference('b3112.proof_records:329:12')
ALL_RECORD_FIELDS = frozenset((field for field, _ in (*COMMON_ITEMS, *HYDRO_ITEMS))) | {'contractor_identified', 'retained_for_useful_life', 'records_reviewed_for_code_compliance'}

@dataclass(frozen=True)
class AttachmentInspection:
    attachment_id: str
    expected_sha256: str
    observed_sha256: str | None
    size_bytes: int | None
    status: str
    checked_at: datetime
    detail: str = ''
    file_versions: tuple[Mapping, ...] = ()

    def __post_init__(self):
        _record_key(self.attachment_id, 'inspected attachment')
        sha(self.expected_sha256, 'expected attachment SHA')
        if self.observed_sha256 is not None:
            sha(self.observed_sha256, 'observed attachment SHA')
        if self.size_bytes is not None and (type(self.size_bytes) is not int or self.size_bytes < 0):
            raise ValueError('Invalid attachment byte count')
        if type(self.status) is not str or self.status not in _piping_reference('b3112.proof_records:351:62'):
            raise ValueError('Unknown inspection state')
        if not isinstance(self.checked_at, datetime) or self.checked_at.utcoffset() is None:
            raise ValueError('Attachment inspection requires an actual timezone-aware timestamp')
        if self.status == 'hash_match' and (self.expected_sha256 != self.observed_sha256 or self.size_bytes is None):
            raise ValueError('Byte match requires observed matching bytes')
        object.__setattr__(self, 'file_versions', tuple((SourceSnapshot(row) for row in self.file_versions)))

def inspect_attachments(record, root=None):
    base = None if root is None else Path(root).resolve(strict=True)
    if base is not None and (not base.is_dir()):
        raise ValueError('Attachment root must be an existing directory')
    result = []
    for row in record.attachments:
        observed = None
        size = None
        detail = ''
        receipt = ()
        if base is None or row.local_path is None:
            status = 'declared_only'
            detail = 'No explicit local materialization was requested or supplied.'
        else:
            try:
                path = (base / row.local_path).resolve(strict=True)
                if not path.is_relative_to(base) or not path.is_file():
                    raise ValueError(_piping_reference_rc3('rc3:b3112.proof_records:363:88'))
                before = path.stat()
                with path.open('rb') as stream:
                    opened = os.fstat(stream.fileno())
                    observed = hashlib.file_digest(stream, 'sha256').hexdigest()
                    after_open = os.fstat(stream.fileno())
                after = path.stat()
                stats = (before, opened, after_open, after)
                versions = {(s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, getattr(s, 'st_birthtime_ns', None)) for s in stats}
                stable = len(versions) == 1 and before.st_ctime_ns == after.st_ctime_ns and (opened.st_ctime_ns == after_open.st_ctime_ns)
                receipt = tuple((dict(origin=origin, device=s.st_dev, inode=s.st_ino, size_bytes=s.st_size, mtime_ns=s.st_mtime_ns, ctime_ns=s.st_ctime_ns, birthtime_ns=getattr(s, 'st_birthtime_ns', None)) for origin, s in zip(('path_before', 'handle_before', 'handle_after', 'path_after'), stats, strict=True)))
                size = after_open.st_size
                status = 'changed_during_read' if not stable else 'hash_match' if observed == row.sha256 else 'hash_mismatch'
            except FileNotFoundError as error:
                status = 'missing'
                detail = f'{type(error).__name__}: {error}'
            except (OSError, ValueError) as error:
                status = 'unavailable'
                detail = f'{type(error).__name__}: {error}'
        result.append(AttachmentInspection(row.attachment_id, row.sha256, observed, size, status, datetime.now(timezone.utc), detail, receipt))
    return tuple(result)

@dataclass(frozen=True)
class ProofRecordReview:
    record: ProofTestRecord
    assessed_on: date
    findings: tuple
    item_map: tuple[Mapping, ...]
    attachment_inspections: tuple[AttachmentInspection, ...]
    missing_component_ids: tuple[str, ...]
    review_status: str
    retention_status: str
    pending: tuple[str, ...]
    record_authority: str = 'not_authenticated'
    reviewer_authority: str = 'not_authenticated'
    signature_authentication: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        valid_date(self.assessed_on, 'assessed_on')
        if any((type(getattr(self, k)) is not str for k in ('record_authority', 'reviewer_authority', 'signature_authentication', 'engineering_approval'))) or self.record_authority != 'not_authenticated' or self.reviewer_authority != 'not_authenticated' or (self.signature_authentication != 'not_evaluated') or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Record software review cannot authenticate authority or approve engineering')
        object.__setattr__(self, 'findings', tuple(self.findings))
        object.__setattr__(self, 'item_map', tuple((SourceSnapshot(row) for row in self.item_map)))
        object.__setattr__(self, 'attachment_inspections', tuple(self.attachment_inspections))
        object.__setattr__(self, 'missing_component_ids', tuple(self.missing_component_ids))
        object.__setattr__(self, 'pending', tuple(dict.fromkeys(self.pending)))

def review_proof_record(record, *, assessed_on, method=None, attachment_root=None):
    if not isinstance(record, ProofTestRecord):
        raise ValueError('record must be ProofTestRecord')
    valid_date(assessed_on, 'assessed_on')
    if method is not None and record.context.method != coerce_enum(ProofMethod, method, field='method'):
        raise ValueError('Proof record belongs to a different test method')
    context = record.context
    content = record.content
    hydro = context.method is ProofMethod.HYDROSTATIC
    clause = 'C-2.10' if hydro else 'C-3.5'
    page = 245 if hydro else 246
    pending = ['record_contents_authentication_pending', 'reviewer_authority_pending']
    inspections = inspect_attachments(record, attachment_root)
    for row in inspections:
        if row.status != 'hash_match':
            pending.append('attachment_' + row.status + ':' + row.attachment_id)
    for row in record.attachments:
        if row.created_on is not None and row.created_on > assessed_on:
            pending.append('attachment_created_after_assessment:' + row.attachment_id)
    components = {row.component_id: row for row in content.components}
    missing = tuple((value for value in content.expected_component_ids if value not in components))
    inventory = bool(content.expected_component_ids) and content.component_inventory_complete is True and (not missing)
    if not inventory:
        pending.append('test_section_component_inventory_incomplete')
    inspected = {row.attachment_id: row.status for row in inspections}

    def attachment_roles(field, required):
        selected = tuple((row for row in record.attachments if row.attachment_id in record.item_attachments.get(field, ())))
        if not required <= {role for row in selected for role in row.roles}:
            return False
        if any((row.created_on is not None and row.created_on > assessed_on for row in selected)):
            return None
        if any((inspected[row.attachment_id] in ('missing', 'hash_mismatch', 'unavailable', 'changed_during_read') for row in selected)):
            return False
        if any((inspected[row.attachment_id] != 'hash_match' for row in selected)):
            return None
        return True
    retained = record.retention
    retention_value = None
    retention_status = 'needs_evidence'
    if retained is not None:
        retention_value = retained.useful_life_commitment
        if retained.retain_until_on is not None:
            retention_value = None if retained.pipeline_life_end_on is None else bool(retention_value and retained.retain_until_on >= retained.pipeline_life_end_on)
        if retention_value is not False and (not retained.custodian_id or not retained.archive_reference):
            retention_value = None
        retention_status = 'declared_useful_life_commitment' if retention_value is True else 'declared_insufficient' if retention_value is False else 'needs_evidence'
    if retention_value is not True:
        pending.append('useful_life_retention_basis_pending')
    review = record.review
    review_value = None
    review_status = 'needs_review'
    if review is not None:
        dates_valid = review.reviewed_on <= assessed_on and (content.test_date is None or review.reviewed_on >= content.test_date)
        dates_valid = dates_valid and all((row.created_on is None or row.created_on <= review.reviewed_on for row in record.attachments if row.roles != ('signature',)))
        if review.signature is not None:
            dates_valid = dates_valid and review.reviewed_on <= review.signature.signed_on <= assessed_on
            pending.append('signature_authentication_pending')
        if dates_valid and review.disposition != 'needs_review':
            review_value = review.disposition == 'accepted'
        review_status = 'declared_accepted' if review_value is True else 'declared_rejected' if review_value is False else 'needs_review'
    if review_value is not True:
        pending.append('code_compliance_review_pending')
    if content.test_date is not None and content.test_date > assessed_on:
        pending.append('test_date_is_future')
    pressure = content.test_pressure
    if pressure is not None and pressure.pressure_basis == 'unspecified':
        pending.append('recorded_pressure_convention_unspecified')
    values = {'medium_recorded': bool(content.medium), 'pressure_recorded': pressure is not None and pressure.pressure_basis != 'unspecified', 'duration_recorded': content.test_duration is not None and content.test_duration.value > _piping_reference_rc3('rc3:b3112.proof_records:457:94'), 'date_recorded': content.test_date is not None and content.test_date <= assessed_on, 'pressure_chart_and_log_retained': attachment_roles('pressure_chart_and_log_retained', {'pressure_chart', 'pressure_log'}), 'test_personnel_and_operator_identified': bool(content.person_ids and content.operator_id), 'contractor_identified': bool(content.contractor_id), 'environmental_factors_recorded': bool(content.environmental_description or content.ambient_temperature is not None), 'manufacturers_recorded': bool(inventory and all((row.manufacturer for row in content.components))), 'pipe_specifications_recorded': bool(inventory and any((row.kind == 'pipe' for row in content.components)) and all((row.specification and row.smys and row.outside_diameter and row.wall_thickness for row in content.components if row.kind == 'pipe'))), 'test_section_contents_identified': bool(inventory and content.section_description), 'leaks_failures_and_disposition_recorded': bool(content.incidents and all((row.disposition for row in content.incidents))), 'pressure_volume_plot_retained': attachment_roles('pressure_volume_plot_retained', {'pressure_volume_plot'}), 'high_and_low_elevation_pressures_recorded': content.high_elevation_pressure is not None and content.low_elevation_pressure is not None, 'pressure_measurement_elevation_recorded': content.measurement_elevation is not None}
    items = HYDRO_ITEMS if hydro else COMMON_ITEMS
    applies = {'leaks_failures_and_disposition_recorded': content.leaks_or_failures_occurred, 'pressure_volume_plot_retained': content.pressure_volume_plot_applicable}
    if hydro and content.pressure_volume_plot_applicable is False and (not content.plot_nonapplicability_reason):
        applies['pressure_volume_plot_retained'] = None
        pending.append('pressure_volume_plot_nonapplicability_basis_missing')
    if not hydro and any((getattr(content, name) is not None for name in ('pressure_volume_plot_applicable', 'high_elevation_pressure', 'low_elevation_pressure', 'measurement_elevation'))):
        pending.append('hydrostatic_only_fields_not_used_by_pneumatic_record_review')
    findings = [_work_control_finding('retained_for_useful_life', clause + '(a)', True, retention_value, advisory=True, page=page)]
    item_map = []
    for field, number in items:
        label = f'{clause}(a)({number})'
        applicable = applies.get(field, True)
        findings.append(_work_control_finding(field, label, applicable, values[field], advisory=True, page=page))
        item_map.append(dict(field=field, source_clause=label, printed_modal='should', record_payload_sha256=record.record_payload_sha256, attachment_ids=record.item_attachments.get(field, ()), declared_applicability=applicable))
    personnel_number = 9 if hydro else 6
    findings.append(_work_control_finding('contractor_identified', f'{clause}(a)({personnel_number})', content.contractor_used, values['contractor_identified'], advisory=True, page=page))
    findings.append(_work_control_finding('records_reviewed_for_code_compliance', clause + '(b)', True, review_value, page=page))
    return ProofRecordReview(record, assessed_on, tuple(findings), tuple(item_map), inspections, missing, review_status, retention_status, tuple(pending))

def bind_record_sources(source, wrapper, result, *, clauses, record_review=None):
    """Bind parent provisions and each original numbered item without relabeling words."""
    from .source_binding import SourceBinding
    binding = SourceBinding(source, wrapper)
    binding.calculated(result)
    raw = binding.read(lambda: source.supplement('C')['lines'], stage='source_lookup', dataset='supplement_spans', scope='C')
    if not isinstance(raw, (tuple, list)) or any((not isinstance(row, Mapping) for row in raw)):
        binding.fail('INVALID_RECORD_SOURCE', 'Appendix C lines must be mappings', stage='source_validation', dataset='supplement_spans', scope='C')
    selected = [row for row in raw if row.get('clause_label') in clauses]
    result['source_lines'] = binding.lines(selected, dataset='supplement_spans', scope=','.join(clauses), required_labels=clauses)
    if record_review is not None:
        clause = 'C-2.10' if record_review.record.context.method is ProofMethod.HYDROSTATIC else 'C-3.5'
        rows = [row for row in selected if row['clause_label'] == clause]
        anchors = []
        for index, row in enumerate(rows):
            match = re.match('^\\((\\d+)\\)', row['search_text'].strip())
            if match:
                anchors.append((int(match[_piping_reference_rc3('rc3:b3112.proof_records:507:47')]), index))
        expected = [int(row['source_clause'].split('(')[-1].rstrip(')')) for row in record_review.item_map]
        if [number for number, _ in anchors] != expected:
            binding.fail('RECORD_ITEM_SOURCE_MISMATCH', 'Original numbered record items are missing, duplicated or reordered', stage='source_validation', dataset='supplement_spans', scope=clause)
        header = ' '.join((row['search_text'] for row in rows[:anchors[0][1]]))
        review_rows = [row for row in rows if row['search_text'].strip().startswith('(b)')]
        if 'should' not in header or len(review_rows) != 1 or 'shall' not in review_rows[0]['search_text']:
            binding.fail('RECORD_MODAL_SOURCE_MISMATCH', 'Record content should/review shall source is missing', stage='source_validation', dataset='supplement_spans', scope=clause)
        binding.lines(rows[:anchors[0][1]], dataset='supplement_spans', scope=clause + '(a)', required_labels=(clause,), aliases={clause + '(a)': clause})
        result['record_retention_source'] = {'source_clause': clause + '(a)', 'printed_modal': 'should', 'source_ref': binding.refs[-_piping_reference_rc3('rc3:b3112.proof_records:517:124')]}
        review_start = next((index for index, row in enumerate(rows) if row['search_text'].strip().startswith('(b)')))
        binding.lines(rows[review_start:], dataset='supplement_spans', scope=clause + '(b)', required_labels=(clause,), aliases={clause + '(b)': clause})
        result['record_review_source'] = {'source_clause': clause + '(b)', 'printed_modal': 'shall', 'source_ref': binding.refs[-_piping_reference_rc3('rc3:b3112.proof_records:520:120')], 'review_id': record_review.record.review.review_id if record_review.record.review is not None else None, 'record_payload_sha256': record_review.record.record_payload_sha256}
        mapped = []
        for offset, (number, start) in enumerate(anchors):
            end = anchors[offset + 1][1] if offset + 1 < len(anchors) else len(rows)
            fragment = []
            for row in rows[start:end]:
                if re.match('^\\([ab]\\)', row['search_text'].strip()):
                    break
                fragment.append(row)
            item = record_review.item_map[offset]
            label = item['source_clause']
            binding.lines(fragment, dataset='supplement_spans', scope=label, required_labels=(clause,), aliases={label: clause})
            mapped.append({**dict(item), 'source_ref': binding.refs[-_piping_reference_rc3('rc3:b3112.proof_records:532:67')]})
        result['record_item_sources'] = tuple(mapped)
    result['source_refs'] = tuple(binding.refs)
    return result

def validate_record_binding(record, *, project_id=None, target_id=None, release=None, unit_basis=None):
    if not isinstance(record, ProofTestRecord):
        return
    context = record.context
    if project_id is not None:
        _record_key(project_id, 'project_id')
    if target_id is not None:
        _record_key(target_id, 'target_id')
    if project_id is not None and context.project_id != project_id:
        raise ValueError('Proof record project differs from execution project')
    if target_id is not None and context.test_section_id != target_id:
        raise ValueError('Proof record test section differs from module target')
    if release is not None:
        normalized = _record_release(release)
        normalized.setdefault('staging_sha256', None)
        if dict(context.release) != normalized:
            raise ValueError('Proof record source release differs from execution release')
    for dimension, unit in (unit_basis or {}).items():
        if dimension in context.unit_basis:
            if type(dimension) is not str:
                raise ValueError('Proof dimension keys require native text')
            if context.unit_basis[dimension] != coerce_enum(ProofUnit, unit, field='proof execution unit'):
                raise ValueError('Proof record and execution quantity unit frames differ')
