"""Declared Case186 evidence packages, calculation scope and incomplete assemblies.

Coverage roles are software evidence axes, not a new ASME compliance checklist.
References and reviewer declarations never authenticate an inspection or engine.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field, replace
from contextvars import ContextVar
from datetime import date
from enum import Enum
from functools import wraps
from inspect import signature, Parameter
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256
from .report_store import valid_key, validate_release

class Case186EvidenceRole(str, Enum):
    TABLE_APPLICABILITY = 'table_applicability'
    OWNER_ADOPTION = 'owner_adoption'
    PROCEDURE_QUALIFICATION = 'procedure_qualification'
    SCAN_PLAN = 'scan_plan'
    RAW_DATA = 'raw_data'
    CALIBRATION = 'calibration'
    PERSONNEL_QUALIFICATION = 'personnel_qualification'
    INSPECTOR_APPROVAL = 'inspector_approval'
    EQUIPMENT_TRAINING = 'equipment_training'
    DATA_REVIEW = 'data_review'
    IP_RECORDS = 'ip_records'
    MEASUREMENT = 'measurement'
    INDICATION_INVENTORY = 'indication_inventory'
    GROUP_INVENTORY = 'group_inventory'
    SURFACE_CONNECTION = 'surface_connection'
    ACCEPTANCE_BASIS = 'acceptance_basis'

class Case186ReviewDisposition(str, Enum):
    ACCEPTED = 'accepted'
    REJECTED = 'rejected'
    NEEDS_EVIDENCE = 'needs_evidence'

def _native_text(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} requires a native string')
    valid_key(value, name)

def _native_release(value):
    if not isinstance(value, Mapping) or any((type(key) is not str or (item is not None and type(item) is not str) for key, item in value.items())):
        raise ValueError('Case186 release requires native identity keys and values')

def identifiers(value, name, *, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value, (tuple, list)):
        raise ValueError(f'{name} requires an explicit inventory')
    result = tuple(value)
    for item in result:
        _native_text(item, name)
    if len(set(result)) != len(result):
        raise ValueError(f'Duplicate {name}')
    return result

def digest_value(value, name):
    if type(value) is not str or len(value) != 64 or any((x not in '0123456789abcdef' for x in value)):
        raise ValueError(f'{name} must be SHA-256')

def exact_date(value, name):
    if type(value) is not date:
        raise ValueError(f'{name} requires native date')

def release_values(value):
    _native_release(value)
    result = validate_release(value)
    return {name: result.get(name) for name in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def release_frame(value):
    if value is None:
        return {}
    _native_release(value)
    return {} if not value else {name: value.get(name) for name in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

@dataclass(frozen=True)
class Case186Context(ProvenanceIdentity):
    project_id: str
    weld_id: str
    examination_id: str
    coordinate_system_id: str
    release: Mapping
    length_unit: str
    assessed_on: date

    def __post_init__(self):
        for name in ('project_id', 'weld_id', 'examination_id', 'coordinate_system_id'):
            _native_text(getattr(self, name), name)
        if type(self.length_unit) is not str or self.length_unit not in ('mm', 'in'):
            raise ValueError('Case186 context requires mm or in')
        exact_date(self.assessed_on, 'assessed_on')
        object.__setattr__(self, 'release', SourceSnapshot(release_values(self.release)))

@dataclass(frozen=True)
class Case186EvidenceRecord(ProvenanceIdentity):
    record_id: str
    context: Case186Context
    roles: tuple[Case186EvidenceRole, ...]
    uri: str
    sha256: str
    issued_on: date | None = None
    issuer_id: str | None = None
    indication_ids: tuple[str, ...] = ()
    group_ids: tuple[str, ...] = ()
    metadata: Mapping = field(default_factory=dict)

    def __post_init__(self):
        _native_text(self.record_id, 'record_id')
        _native_text(self.uri, 'record URI')
        digest_value(self.sha256, 'record digest')
        if not isinstance(self.context, Case186Context):
            raise ValueError('Evidence requires Case186Context')
        if not isinstance(self.roles, (tuple, list)) or not self.roles:
            raise ValueError('Evidence requires a nonempty role inventory')
        roles = tuple((coerce_enum(Case186EvidenceRole, role, field='role') for role in self.roles))
        if len(set(roles)) != len(roles):
            raise ValueError('Duplicate evidence role')
        if self.issued_on is not None:
            exact_date(self.issued_on, 'issued_on')
            if self.issued_on > self.context.assessed_on:
                raise ValueError('Evidence date is later than the assessment')
        if self.issuer_id is not None:
            _native_text(self.issuer_id, 'issuer_id')
        object.__setattr__(self, 'roles', roles)
        for name in ('indication_ids', 'group_ids'):
            object.__setattr__(self, name, identifiers(getattr(self, name), name))
        object.__setattr__(self, 'metadata', SourceSnapshot(self.metadata))

@dataclass(frozen=True)
class Case186ReviewDeclaration(ProvenanceIdentity):
    review_id: str
    context: Case186Context
    reviewer_id: str
    reviewed_on: date
    disposition: Case186ReviewDisposition
    evidence_package_sha256: str
    assessment_sha256: str
    review_uri: str
    review_sha256: str

    def __post_init__(self):
        for name in ('review_id', 'reviewer_id', 'review_uri'):
            _native_text(getattr(self, name), name)
        if not isinstance(self.context, Case186Context):
            raise ValueError('Review requires Case186Context')
        exact_date(self.reviewed_on, 'reviewed_on')
        if self.reviewed_on > self.context.assessed_on:
            raise ValueError('Review date is later than the assessment')
        object.__setattr__(self, 'disposition', coerce_enum(Case186ReviewDisposition, self.disposition, field='disposition'))
        for name in ('evidence_package_sha256', 'assessment_sha256', 'review_sha256'):
            digest_value(getattr(self, name), name)

@dataclass(frozen=True)
class Case186ValidationBasis(ProvenanceIdentity):
    context: Case186Context
    records: tuple[Case186EvidenceRecord, ...] = ()
    expected_indication_ids: tuple[str, ...] | None = None
    expected_group_ids: tuple[str, ...] | None = None
    review: Case186ReviewDeclaration | None = None

    def __post_init__(self):
        if not isinstance(self.context, Case186Context):
            raise ValueError('Validation requires Case186Context')
        if not isinstance(self.records, (tuple, list)) or any((not isinstance(row, Case186EvidenceRecord) for row in self.records)):
            raise ValueError('Validation records require an explicit typed inventory')
        records = tuple(self.records)
        if len({row.record_id for row in records}) != len(records):
            raise ValueError('Duplicate validation record ID')
        for row in records:
            if row.context != self.context:
                raise ValueError('Record and assessment contexts differ')
        object.__setattr__(self, 'records', records)
        for name in ('expected_indication_ids', 'expected_group_ids'):
            object.__setattr__(self, name, identifiers(getattr(self, name), name, optional=True))
        for row in records:
            for name, inventory in (('indication_ids', self.expected_indication_ids), ('group_ids', self.expected_group_ids)):
                if inventory is not None and set(getattr(row, name)) - set(inventory):
                    raise ValueError(_piping_reference_rc3('rc3:b3112.case186_validation:171:100'))
        if self.review is not None:
            if not isinstance(self.review, Case186ReviewDeclaration) or self.review.context != self.context:
                raise ValueError('Review and assessment contexts differ')
            if self.review.evidence_package_sha256 != self.evidence_package_sha256:
                raise ValueError('Review refers to a different evidence package')
            if any((row.issued_on is not None and row.issued_on > self.review.reviewed_on for row in records)):
                raise ValueError('Review predates a referenced evidence record')

    @property
    def evidence_package_sha256(self):
        return provenance_sha256(dict(context=self.context, records=self.records, expected_indication_ids=self.expected_indication_ids, expected_group_ids=self.expected_group_ids))

@dataclass(frozen=True)
class Case186QualificationBoundary(ProvenanceIdentity):
    operation: str
    evaluation_scope: str
    source_release: Mapping
    release_basis: str
    assessment_sha256: str
    basis: Case186ValidationBasis | None
    required_roles: tuple[Case186EvidenceRole, ...]
    supplied_roles: tuple[Case186EvidenceRole, ...]
    missing_roles: tuple[Case186EvidenceRole, ...]
    unused_record_ids: tuple[str, ...]
    pending: tuple[str, ...]
    domain_status: str | None
    completed_phases: tuple[str, ...] = ()
    inspection_acceptance: str = 'not_evaluated'
    record_authority: str = 'not_authenticated'
    lower_engine_qualification: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        _native_text(self.operation, 'operation')
        _native_text(self.evaluation_scope, 'evaluation_scope')
        digest_value(self.assessment_sha256, 'assessment digest')
        if self.basis is not None and (not isinstance(self.basis, Case186ValidationBasis)):
            raise ValueError('Boundary basis requires Case186ValidationBasis')
        if type(self.release_basis) is not str or self.release_basis not in ('snapshot_identity', 'caller_declaration', 'unbound_core'):
            raise ValueError('Unknown release binding kind')
        if self.domain_status is not None:
            _native_text(self.domain_status, 'domain status')
        for name in ('required_roles', 'supplied_roles', 'missing_roles'):
            values = getattr(self, name)
            if not isinstance(values, (tuple, list)):
                raise ValueError('Boundary role inventories require sequences')
            roles = tuple((coerce_enum(Case186EvidenceRole, role, field='role') for role in values))
            if len(set(roles)) != len(roles):
                raise ValueError('Duplicate boundary role')
            object.__setattr__(self, name, roles)
        if tuple((role for role in self.required_roles if role not in self.supplied_roles)) != self.missing_roles:
            raise ValueError('Boundary missing role inventory differs')
        for name in ('pending', 'completed_phases', 'unused_record_ids'):
            object.__setattr__(self, name, identifiers(getattr(self, name), name))
        if any((type(getattr(self, name)) is not str for name in ('inspection_acceptance', 'record_authority', 'lower_engine_qualification', 'engineering_approval'))) or self.inspection_acceptance != 'not_evaluated' or self.record_authority != 'not_authenticated' or (self.lower_engine_qualification != 'not_evaluated') or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Evidence declarations cannot approve an inspection or qualify an engine')
        _native_release(self.source_release)
        object.__setattr__(self, 'source_release', SourceSnapshot(self.source_release))

    @property
    def evidence_status(self):
        return 'needs_evidence' if self.missing_roles or self.basis is None else 'declarations_supplied'

    @property
    def review_status(self):
        return 'not_provided' if self.basis is None or self.basis.review is None else f'declared_{self.basis.review.disposition.value}'

@dataclass(frozen=True)
class Case186AssemblyFailure:
    operation: str
    failed_phase: str
    completed_phases: tuple[str, ...]
    partial_result: Mapping
    basis: Case186ValidationBasis | None
    execution_state: str = 'incomplete'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        _native_text(self.operation, 'operation')
        _native_text(self.failed_phase, 'failed_phase')
        if type(self.execution_state) is not str or type(self.engineering_approval) is not str or self.execution_state != 'incomplete' or (self.engineering_approval != 'not_evaluated'):
            raise ValueError('Incomplete assembly cannot be approved')
        if self.basis is not None and (not isinstance(self.basis, Case186ValidationBasis)):
            raise ValueError('Invalid assembly basis')
        object.__setattr__(self, 'completed_phases', identifiers(self.completed_phases, 'completed phases'))
        object.__setattr__(self, 'partial_result', SourceSnapshot(self.partial_result))
_OPERATIONS = {}
_CURRENT_ASSESSMENT = ContextVar('case186_current_assessment', default=None)
_CURRENT_ASSEMBLY = ContextVar('case186_current_assembly', default=None)
_NAMES = frozenset(_piping_reference('b3112.case186_validation:249:17'))

def call_frame(operation, args, inputs):
    if operation not in _NAMES:
        raise ValueError('Unknown Case186 assessment operation')
    if operation not in _OPERATIONS:
        from . import snapshot, case186_acceptance, case186_aligned_flaws
    function, method, scope = _OPERATIONS[operation]
    bound = signature(function).bind(*((None, *args) if method else args), **inputs)
    bound.apply_defaults()
    values = {}
    basis = None
    for name, value in bound.arguments.items():
        if name == 'self':
            continue
        if name == 'validation_basis':
            basis = value
            continue
        if signature(function).parameters[name].kind is Parameter.VAR_KEYWORD:
            values.update(value)
        else:
            values[name] = value
    return (values, basis, scope)

def assessment_sha256(operation, inputs, *, args=(), release=None):
    values, basis, _ = call_frame(operation, args, inputs)
    if release is None and basis is not None:
        release = basis.context.release
    return provenance_sha256(dict(operation=operation, inputs=values, source_release=release_frame(release)))

def validate_basis(basis, values, release, *, project_id=None, weld_id=None, unit_system=None):
    nested = []

    def visit(value):
        if isinstance(value, Mapping):
            for key, item in value.items():
                if key == 'validation_basis' and item is not None:
                    if not isinstance(item, Case186ValidationBasis):
                        raise ValueError('Nested validation_basis must be Case186ValidationBasis')
                    nested.append(item)
                else:
                    visit(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                visit(item)
    visit(values)
    contexts = ([basis.context] if isinstance(basis, Case186ValidationBasis) else []) + [item.context for item in nested]
    if contexts and any((context != contexts[0] for context in contexts)):
        raise ValueError('Nested Case186 validation contexts differ')
    if release is not None and any((dict(context.release) != dict(release) for context in contexts)):
        raise ValueError('Nested Case186 validation release differs from the source')
    if basis is None:
        return
    if not isinstance(basis, Case186ValidationBasis):
        raise ValueError('validation_basis must be Case186ValidationBasis')
    context = basis.context
    if release is not None and dict(context.release) != dict(release):
        raise ValueError('Case186 validation release differs from the source')
    if project_id is not None and context.project_id != project_id:
        raise ValueError('Case186 project differs from the evaluation context')
    if weld_id is not None and context.weld_id != weld_id:
        raise ValueError('Case186 weld differs from the evaluation target')
    if unit_system is not None and context.length_unit != ('mm' if unit_system == 'SI' else 'in'):
        raise ValueError('Case186 length unit differs from the evaluation context')
    geometry = values.get('geometry')
    unit = values.get('unit') or getattr(geometry, 'unit', None)
    prerequisites = values.get('prerequisites')
    if isinstance(prerequisites, Mapping):
        unit = prerequisites.get('unit', unit)
    if unit is not None and unit != context.length_unit:
        raise ValueError('Case186 calculation and evidence units differ')
    for key, inventory in (('indications', basis.expected_indication_ids), ('flaw_groups', basis.expected_group_ids)):
        if key in values and values[key] is not None and (inventory is not None):
            if not isinstance(values[key], Mapping) or set(values[key]) - set(inventory):
                raise ValueError('Case186 evaluation contains targets outside the evidence inventory')

def required_roles(scope, values, result):
    R = Case186EvidenceRole
    roles = [R.TABLE_APPLICABILITY]
    if scope in ('single', 'indication', 'group', 'aligned', 'weld'):
        roles.extend((R.RAW_DATA, R.CALIBRATION, R.MEASUREMENT, R.INDICATION_INVENTORY))
    if scope in ('group', 'aligned'):
        roles.append(R.GROUP_INVENTORY)
    if scope == 'aligned':
        roles.append(R.ACCEPTANCE_BASIS)
    if scope == 'weld':
        roles.extend((R.OWNER_ADOPTION, R.PROCEDURE_QUALIFICATION, R.SCAN_PLAN, R.PERSONNEL_QUALIFICATION, R.INSPECTOR_APPROVAL, R.EQUIPMENT_TRAINING, R.DATA_REVIEW, R.IP_RECORDS))
        indications = values.get('indications')
        if values.get('flaw_groups') or (isinstance(indications, Mapping) and len(indications) > 1):
            roles.append(R.GROUP_INVENTORY)
    if isinstance(result, Mapping) and result.get('surface_review'):
        roles.append(R.SURFACE_CONNECTION)
    return tuple(dict.fromkeys(roles))

def boundary(operation, scope, values, basis, release, result=None):
    release_basis = 'snapshot_identity' if release is not None else 'caller_declaration' if basis else 'unbound_core'
    if release is None and basis is not None:
        release = basis.context.release
    release = release_frame(release)
    validate_basis(basis, values, release or None)
    required = required_roles(scope, values, result)
    supplied = tuple(dict.fromkeys((role for row in (() if basis is None else basis.records) for role in row.roles)))
    missing = tuple((role for role in required if role not in supplied))
    pending = [f'missing_evidence_role:{role.value}' for role in missing]
    pending.extend(('record_authority_not_authenticated', 'lower_engine_qualification_not_evaluated', 'engineering_acceptance_not_evaluated'))
    payload_sha = provenance_sha256(dict(operation=operation, inputs=values, source_release=release))
    unused = []
    if basis is None:
        pending.append('case186_validation_basis_missing')
    else:
        for row in basis.records:
            if not set(row.roles) & set(required):
                unused.append(row.record_id)
            if row.issued_on is None:
                pending.append(f'evidence_date_missing:{row.record_id}')
            if row.issuer_id is None:
                pending.append(f'evidence_issuer_missing:{row.record_id}')
        if scope in ('single', 'indication', 'group', 'aligned', 'weld'):
            if basis.expected_indication_ids is None:
                pending.append('expected_indication_inventory_unknown')
            else:
                covered = {identifier for row in basis.records if Case186EvidenceRole.MEASUREMENT in row.roles for identifier in row.indication_ids}
                pending.extend((f'indication_measurement_missing:{identifier}' for identifier in basis.expected_indication_ids if identifier not in covered))
                if scope in ('single', 'indication') and len(basis.expected_indication_ids) != 1:
                    pending.append('single_indication_scope_not_unique')
        if scope == 'weld':
            for key, inventory, label in (('indications', basis.expected_indication_ids, 'indication'), ('flaw_groups', basis.expected_group_ids, 'group')):
                if inventory is not None:
                    evaluated = values.get(key) or {}
                    pending.extend((f'{label}_not_evaluated:{identifier}' for identifier in inventory if identifier not in evaluated))
        if scope in ('group', 'aligned') or (scope == 'weld' and values.get('flaw_groups')):
            if basis.expected_group_ids is None:
                pending.append('expected_group_inventory_unknown')
        if basis.review is None:
            pending.append('independent_review_missing')
        else:
            if basis.review.assessment_sha256 != payload_sha:
                raise ValueError('Case186 review refers to a different calculation/assembly input payload')
            pending.append(f'review_declared_{basis.review.disposition.value}')
            pending.append('reviewer_authority_not_authenticated')
    if release_basis != 'snapshot_identity':
        pending.append('source_release_not_bound_by_core')
    status = None if not isinstance(result, Mapping) else result.get('status', result.get('grouping_status'))
    phases = () if not isinstance(result, Mapping) else tuple(result.get('completed_phases', ()))
    return Case186QualificationBoundary(operation, scope, release, release_basis, payload_sha, basis, required, supplied, missing, tuple(unused), tuple(dict.fromkeys(pending)), status, phases)

def assessed(scope, *, method=False):

    def decorate(function):
        operation = function.__name__
        _OPERATIONS[operation] = (function, method, scope)

        @wraps(function)
        def evaluate(*args, **kwargs):
            if not method and operation in ('table1_limits', 'table2_depth_limit', 'table2_length_at_depth'):
                bound = signature(function).bind(*args, **kwargs)
                rows = bound.arguments['rows']
                if not isinstance(rows, (list, tuple)):
                    bound.arguments['rows'] = tuple(rows)
                    args, kwargs = (bound.args, bound.kwargs)
            values, basis, _ = call_frame(operation, args[1:] if method else args, kwargs)
            source = args[0] if method else None
            release = None if source is None else dict(edition=source.edition, document_sha256=source.sha256, catalog_sha256=source.verified_catalog_sha256, staging_sha256=source.verified_staging_sha256)
            validate_basis(basis, values, release)
            preflight = boundary(operation, scope, values, basis, release) if scope in ('weld', 'indication') or (basis is not None and basis.review is not None) else None
            token = _CURRENT_ASSESSMENT.set(preflight)
            assembly_token = _CURRENT_ASSEMBLY.set(None)
            try:
                result = function(*args, **kwargs)
            except Exception as error:
                active = _CURRENT_ASSEMBLY.get()
                previous = getattr(error, 'b3112_case186_failure', None)
                if active is not None and (previous is None or previous.operation != operation):
                    partial = dict(active.partial)
                    if previous is not None:
                        partial['nested_assembly_failure'] = previous
                    error.b3112_case186_failure = Case186AssemblyFailure(operation, active.phase, tuple(active.completed), partial, basis)
                raise
            finally:
                _CURRENT_ASSEMBLY.reset(assembly_token)
                _CURRENT_ASSESSMENT.reset(token)
            result['qualification_boundary'] = boundary(operation, scope, values, basis, release, result)
            return result
        return evaluate
    return decorate

class Case186Assembly:

    def __init__(self, source, operation, partial, basis=None):
        self.source = source
        self.operation = operation
        self.partial = partial
        self.basis = basis
        self.completed = []
        self.phase = 'assembly_validation'
        _CURRENT_ASSEMBLY.set(self)
        current = _CURRENT_ASSESSMENT.get()
        if current is not None and current.operation == operation:
            self.partial['qualification_boundary'] = current

    def call(self, phase, operation):
        self.phase = phase
        try:
            value = operation()
        except Exception as error:
            partial = dict(self.partial)
            nested = getattr(error, 'b3112_case186_failure', None)
            if isinstance(nested, Case186AssemblyFailure):
                partial['nested_assembly_failure'] = nested
            error.b3112_case186_failure = Case186AssemblyFailure(self.operation, phase, tuple(self.completed), partial, self.basis)
            from .source_binding import SourceBindingError
            if isinstance(error, SourceBindingError):
                from .case186_sources import Case186Sources
                sources = Case186Sources(self.source, self.operation, partial)

                def failed():
                    raise error
                try:
                    sources.call(failed)
                except SourceBindingError as rebased:
                    rebased.b3112_case186_failure = error.b3112_case186_failure
                    raise
            raise
        self.completed.append(phase)
        self.partial['completed_phases'] = tuple(self.completed)
        if isinstance(value, Mapping):
            references = list(self.partial.get('source_refs', ()))
            for reference in value.get('source_refs', ()):
                if reference not in references:
                    references.append(reference)
            self.partial['source_refs'] = tuple(references)
        if 'qualification_boundary' in self.partial:
            self.partial['qualification_boundary'] = replace(self.partial['qualification_boundary'], completed_phases=tuple(self.completed))
        return value

    def prepare(self, phase, inputs):
        self.phase = phase
        self.partial['active_phase_inputs'] = SourceSnapshot(inputs)
        self.partial.pop('active_phase_result', None)

    def clear(self):
        self.partial.pop('active_phase_inputs', None)
        self.partial.pop('active_phase_result', None)

def validate_stored_case(case, release, project_id):
    result = case.get('result')
    from .case186_geometry import validate_geometry_result
    if case.get('wrapper') == 'case186_weld_thickness':
        if case.get('args'):
            raise ValueError('Stored weld geometry requires keyword inputs')
        validate_geometry_result(case['wrapper'], case['inputs'], result)
    if not isinstance(result, Mapping) or not isinstance(result.get('qualification_boundary'), Case186QualificationBoundary):
        if case.get('wrapper') in _NAMES:
            raise ValueError('Stored Case186 route requires its typed qualification boundary')
        return
    actual = result['qualification_boundary']
    values, basis, scope = call_frame(case['wrapper'], case['args'], case['inputs'])
    validate_geometry_result(case['wrapper'], values, result)
    if case['wrapper'] == 'review_case186_ut_weld':
        from .case186_geometry import validate_weld_depth_bindings
        validate_weld_depth_bindings(values, result, release)
        from .case186_projection_binding import validate_weld_projection_bindings
        validate_weld_projection_bindings(values, result)
    validate_basis(basis, values, release, project_id=project_id)
    expected = boundary(case['wrapper'], scope, values, basis, release, result)
    if expected.provenance_sha256 != actual.provenance_sha256:
        raise ValueError('Stored Case186 qualification boundary differs from its input/source scope')

def validate_application_inputs(operation, inputs, args, context):
    if operation not in _NAMES:
        return
    values, basis, _ = call_frame(operation, args, inputs)
    found = []

    def visit(value):
        if isinstance(value, Mapping):
            for key, item in value.items():
                if key == 'validation_basis' and item is not None:
                    validate_basis(item, {}, context.release, project_id=context.project_id, weld_id=context.target_id, unit_system=context.unit_system)
                    found.append(item)
                else:
                    visit(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                visit(item)
    visit(inputs)
    if basis is not None:
        validate_basis(basis, values, context.release, project_id=context.project_id, weld_id=context.target_id, unit_system=context.unit_system)
    if found and any((item.context != found[0].context for item in found)):
        raise ValueError('Nested Case186 validation contexts differ')
    if found and context.unit_basis.get('length') not in (None, found[_piping_reference_rc3('rc3:b3112.case186_validation:476:69')].context.length_unit):
        raise ValueError('Case186 context length basis differs')

def validate_project_inputs(operation, inputs, project_id, *, resolved=False):
    if operation not in _NAMES or project_id is None:
        return
    from .api import ResultRef

    def visit(value):
        if isinstance(value, Mapping):
            for key, item in value.items():
                if key == 'validation_basis' and item is not None:
                    if isinstance(item, ResultRef) and (not resolved):
                        continue
                    if not isinstance(item, Case186ValidationBasis):
                        raise ValueError('validation_basis must be Case186ValidationBasis')
                    if item.context.project_id != project_id:
                        raise ValueError('Case186 project differs from the execution project')
                else:
                    visit(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                visit(item)
    visit(inputs)

def qualification_pending(value):
    pending = []
    seen = set()
    skip = _piping_reference('b3112.case186_validation:498:9')

    def visit(item, root=False):
        if id(item) in seen:
            return
        if isinstance(item, Case186QualificationBoundary):
            pending.extend(item.pending if root else (f'{item.operation}:{reason}' for reason in item.pending))
            return
        if isinstance(item, Mapping):
            seen.add(id(item))
            for key, child in item.items():
                if key not in skip:
                    visit(child, root=item is value and key == 'qualification_boundary')
        elif isinstance(item, (tuple, list)):
            seen.add(id(item))
            for child in item:
                visit(child)
    visit(value)
    return tuple(dict.fromkeys(pending))
