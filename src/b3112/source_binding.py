"""Required positioned sources and owned failure evidence for wrapper assembly.

Source identities and candidate records remain declarations. These checks do not
authenticate ASME interpretation, an inspection record or a field exclusion.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, fields, is_dataclass
import hashlib, json, math
from inspect import signature
from typing import get_type_hints, get_args
from .catalog import CatalogDataError
from .provenance import SourceSnapshot

@dataclass(frozen=True)
class SourceRef:
    dataset: str
    requested_scope: str
    source_labels: tuple[str, ...]
    pdf_pages: tuple[int, ...]
    occurrences: tuple[Mapping, ...]
    source_rows_sha256: str
    release: Mapping
    aliases: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('dataset', 'requested_scope'):
            if type(getattr(self, name)) is not str or not getattr(self, name).strip():
                raise ValueError('Source reference requires dataset/scope')
        if any((not isinstance(getattr(self, name), (tuple, list)) for name in ('pdf_pages', 'source_labels', 'occurrences'))):
            raise ValueError('Source reference requires explicit page, label and occurrence inventories')
        pages = tuple(self.pdf_pages)
        labels = tuple(self.source_labels)
        occurrences = tuple(self.occurrences)
        if not pages or any((type(page) is not int or page < 1 for page in pages)) or len(set(pages)) != len(pages):
            raise ValueError('Source reference requires distinct positive PDF pages')
        if not labels or any((type(label) is not str or not label for label in labels)):
            raise ValueError('Source labels must be retained')
        if not occurrences:
            raise ValueError('A positioned source requires occurrences')
        if type(self.source_rows_sha256) is not str or len(self.source_rows_sha256) != 64 or any((x not in '0123456789abcdef' for x in self.source_rows_sha256)):
            raise ValueError('Source row digest must be SHA-256')
        object.__setattr__(self, 'pdf_pages', pages)
        object.__setattr__(self, 'source_labels', labels)
        object.__setattr__(self, 'occurrences', tuple((SourceSnapshot(row) for row in occurrences)))
        object.__setattr__(self, 'release', SourceSnapshot(self.release))
        object.__setattr__(self, 'aliases', SourceSnapshot(self.aliases))

@dataclass(frozen=True)
class SourceBindingFailure:
    wrapper: str
    stage: str
    dataset: str
    requested_scope: str
    handler_executed: bool
    partial_result: Mapping
    acquired_sources: tuple[SourceRef, ...]
    release: Mapping
    execution_state: str = 'incomplete'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.handler_executed) is not bool or type(self.execution_state) is not str or type(self.engineering_approval) is not str or (self.execution_state != 'incomplete') or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Source failure cannot be promoted to completed or engineering approved')
        for name in ('wrapper', 'stage', 'dataset', 'requested_scope'):
            if type(getattr(self, name)) is not str or not getattr(self, name):
                raise ValueError('Source failure requires explicit scope/stage')
        if not isinstance(self.acquired_sources, (tuple, list)):
            raise ValueError('Acquired sources require an explicit reference inventory')
        sources = tuple(self.acquired_sources)
        if any((not isinstance(row, SourceRef) for row in sources)):
            raise ValueError('Invalid acquired source references')
        if not self.handler_executed and self.partial_result:
            raise ValueError('A nonexecuted handler has no calculated result')
        object.__setattr__(self, 'partial_result', SourceSnapshot(self.partial_result))
        object.__setattr__(self, 'release', SourceSnapshot(self.release))
        object.__setattr__(self, 'acquired_sources', sources)

class SourceBindingError(CatalogDataError):

    def __init__(self, code, detail, failure):
        if not isinstance(failure, SourceBindingFailure):
            raise ValueError('Expected source failure evidence')
        self.failure = failure
        super().__init__(code, dataset=failure.dataset, scope=failure.requested_scope, detail=detail)
        self.context.update(stage=failure.stage, wrapper=failure.wrapper, handler_executed=failure.handler_executed)

class SourceBinding:
    """One call's staged assembly state; partial outputs never become a report."""

    def __init__(self, source, wrapper):
        if type(wrapper) is not str or not wrapper:
            raise ValueError('Source binding requires a native wrapper identity')
        self.source = source
        self.wrapper = wrapper
        self.partial = SourceSnapshot({})
        self.executed = False
        self.refs = []
        self.release = SourceSnapshot(dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=getattr(source, 'verified_staging_sha256', None)))

    def calculated(self, result):
        self.partial = SourceSnapshot(result)
        self.executed = True
        return result

    def fail(self, code, detail, *, stage, dataset, scope):
        raise SourceBindingError(code, detail, SourceBindingFailure(self.wrapper, stage, dataset, scope, self.executed, self.partial, tuple(self.refs), self.release))

    def read(self, operation, *, stage, dataset, scope):
        try:
            return operation()
        except SourceBindingError:
            raise
        except Exception as error:
            try:
                self.fail('SOURCE_LOOKUP_FAILED', f'{type(error).__name__}: {error}', stage=stage, dataset=dataset, scope=scope)
            except SourceBindingError as failure:
                raise failure from error

    def unique(self, operation, *, dataset, scope):
        rows = self.read(operation, stage='source_lookup', dataset=dataset, scope=scope)
        if not isinstance(rows, (list, tuple)) or len(rows) != 1 or (not isinstance(rows[0], Mapping)):
            self.fail('SOURCE_CARDINALITY_ERROR', 'Expected exactly one source record', stage='source_lookup', dataset=dataset, scope=scope)
        return rows[0]

    def lines(self, rows, *, dataset, scope, required_labels=(), aliases=None):

        def invalid(code, detail):
            self.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)
        if not isinstance(rows, (list, tuple)) or not rows:
            invalid('MISSING_SOURCE_LINES', 'Required positioned lines are empty')
        keys = set()
        occurrences = []
        labels = []
        pages = []
        for row in rows:
            if not isinstance(row, Mapping):
                invalid('INVALID_SOURCE_LINE', 'Source line must be a mapping')
            page = row.get('pdf_page')
            words = row.get('word_ordinals')
            bbox = row.get('bbox')
            label = row.get('clause_label')
            if type(page) is not int or not 1 <= page <= self.source.page_count:
                invalid('INVALID_SOURCE_PAGE', 'Source page is outside the release')
            if type(label) is not str or not label:
                invalid('MISSING_SOURCE_LABEL', 'Printed source label is missing')
            if not isinstance(words, (list, tuple)) or not words or any((type(x) is not int or x < 1 for x in words)):
                invalid('INVALID_SOURCE_OCCURRENCE', 'Positioned words are required')
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4 or any((type(x) not in (int, float) or not math.isfinite(x) for x in bbox)) or (bbox[0] > bbox[2]) or (bbox[1] > bbox[3]):
                invalid('INVALID_SOURCE_BBOX', 'Expected finite ordered source coordinates')
            if type(row.get('search_text')) is not str or not row['search_text'].strip():
                invalid('EMPTY_SOURCE_TEXT', 'Positioned source text is empty')
            key = (page, tuple(words))
            if key in keys:
                invalid('DUPLICATE_SOURCE_OCCURRENCE', _piping_reference_rc3('rc3:b3112.source_binding:125:65'))
            keys.add(key)
            labels.append(label)
            pages.append(page)
            occurrences.append(dict(pdf_page=page, word_ordinals=tuple(words), bbox=tuple(bbox), printed_label=label))
        aliases = {} if aliases is None else dict(aliases)
        for label in required_labels:
            if aliases.get(label, label) not in labels:
                invalid('MISSING_REQUIRED_SOURCE_LABEL', f'Required source label {label!r} is absent')
        try:
            payload = json.dumps([dict(row) for row in rows], ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
        except (TypeError, ValueError) as error:
            invalid('INVALID_SOURCE_LINE', str(error))
        reference = SourceRef(dataset, scope, tuple(dict.fromkeys(labels)), tuple(dict.fromkeys(pages)), tuple(occurrences), hashlib.sha256(payload.encode('utf8')).hexdigest(), self.release, {key: value for key, value in aliases.items() if value in labels})
        self.refs.append(reference)
        return json.loads(payload)

    def requirements(self, operation, *, dataset, scope, required_scopes=()):
        rows = self.read(operation, stage='requirement_binding', dataset=dataset, scope=scope)
        if not isinstance(rows, (list, tuple)) or not rows:
            self.fail('MISSING_REQUIREMENTS', 'Required candidate records are empty', stage='requirement_binding', dataset=dataset, scope=scope)
        ids = []
        scopes = []
        for row in rows:
            if not isinstance(row, Mapping) or type(row.get('id')) is not str or (not row['id']):
                self.fail('INVALID_REQUIREMENT_ID', 'Candidate requires an ID', stage='requirement_binding', dataset=dataset, scope=scope)
            ids.append(row['id'])
            scopes.append(row.get('clause_id'))
        if len(set(ids)) != len(ids):
            self.fail('DUPLICATE_REQUIREMENT_ID', 'Candidate IDs are not unique', stage='requirement_binding', dataset=dataset, scope=scope)
        if any((label not in scopes for label in required_scopes)):
            self.fail('MISSING_REQUIREMENT_SCOPE', 'Required candidate scope is missing', stage='requirement_binding', dataset=dataset, scope=scope)
        return [deepcopy(dict(row)) for row in rows]

    def rule_evidence(self, operation, *, scope, require_nonempty=True):
        if type(require_nonempty) is not bool:
            raise ValueError('require_nonempty requires bool')
        rows = self.read(operation, stage='requirement_binding', dataset='requirement_rule_links', scope=scope)
        if not isinstance(rows, (list, tuple)) or (require_nonempty and (not rows)):
            self.fail('MISSING_RULE_EVIDENCE', _piping_reference_rc3('rc3:b3112.source_binding:157:46'), stage='requirement_binding', dataset='requirement_rule_links', scope=scope)
        return rows

def validate_handler_dtos(handler, args, inputs):
    """Validate declared native DTO boundaries, including skipped bool fields."""
    bound = signature(handler).bind(*args, **inputs)
    hints = get_type_hints(handler)
    for name, value in bound.arguments.items():
        declared = hints.get(name)
        if not isinstance(declared, type) or not is_dataclass(declared):
            continue
        if not isinstance(value, declared):
            raise ValueError(f"{name}{_piping_reference_rc3('rc3:b3112.source_binding:168:67:f1')}{declared.__name__}")
        annotations = get_type_hints(declared)
        for member in fields(declared):
            kind = annotations.get(member.name)
            types = set(get_args(kind)) or {kind}
            if types <= {bool, type(None)}:
                item = getattr(value, member.name)
                if item is not None and type(item) is not bool:
                    raise ValueError(f'{name}.{member.name} must be bool or None')
    return bound
