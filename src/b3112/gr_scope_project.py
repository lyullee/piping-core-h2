"""Declared GR scope/design review coverage for explicit project targets.

Applicability condition truth, declared design checks, and software coverage are
separate results. Neither a source link nor an aggregate authenticates a design.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from inspect import signature
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256
from .report_store import validate_release, valid_key as _store_key
from .evaluation import CheckResult, Evaluation
from .ip34_design_evidence import Finding
from .source_binding import SourceRef

class ScopeOperation(str, Enum):
    GENERAL = 'review_gr_scope'
    DESIGN = 'review_gr_design_intent'
    PACKAGE = 'review_packaged_equipment'
    IP_PACKAGE = 'review_ip_construction_packaged_equipment'
GENERAL_FIELDS = ('hydrogen_service_in_scope', 'item_within_piping_boundary', 'single_design_part_established')
PACKAGE_FIELDS = _piping_reference('b3112.gr_scope_project:28:15')
DESIGN_FIELDS = _piping_reference('b3112.gr_scope_project:30:14')
ADVISORY_FIELDS = ('listed_elements_used',)

def valid_key(value, name):
    if type(value) is not str:
        raise ValueError(name + ' requires native text')
    _store_key(value, name)

def release(value):
    if isinstance(value, Mapping):
        if any((type(key) is not str for key in value)):
            raise ValueError('Scope release keys require native text')
        if any((item is not None and type(item) is not str for item in value.values())):
            raise ValueError('Scope release values require native text or optional None')
    value = validate_release(value)
    return {name: value.get(name) for name in ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')}

def ids(value, name):
    if not isinstance(value, (tuple, list)):
        raise ValueError(f'{name} requires an explicit inventory')
    value = tuple(value)
    for item in value:
        valid_key(item, name)
    if len(set(value)) != len(value):
        raise ValueError(f'Duplicate {name}')
    return value

def references(value):
    if not isinstance(value, (tuple, list)):
        raise ValueError('References require an explicit inventory')
    result = []
    for row in value:
        if not isinstance(row, Mapping):
            raise ValueError('Reference must be a mapping')
        valid_key(row.get('uri'), 'reference URI')
        sha = row.get('sha256')
        if type(sha) is not str or len(sha) != 64 or any((x not in '0123456789abcdef' for x in sha)):
            raise ValueError('Reference requires SHA-256')
        result.append(SourceSnapshot(row))
    return tuple(result)

@dataclass(frozen=True)
class ScopeContext(ProvenanceIdentity):
    project_id: str
    target_id: str
    revision: str
    source_release: Mapping
    assessed_on: date

    def __post_init__(self):
        for name in ('project_id', 'target_id', 'revision'):
            valid_key(getattr(self, name), name)
        if type(self.assessed_on) is not date:
            raise ValueError('Scope assessment requires native date')
        object.__setattr__(self, 'source_release', SourceSnapshot(release(self.source_release)))

def normalized_inputs(operation, inputs, *, args=()):
    operation = coerce_enum(ScopeOperation, operation, field='operation')
    from .gr11_scope import review_general_scope
    from .gr13_design_intent import review_design_intent
    from .gr14_packaged_equipment import review_packaged_equipment
    function = {ScopeOperation.GENERAL: review_general_scope, ScopeOperation.DESIGN: review_design_intent, ScopeOperation.PACKAGE: review_packaged_equipment, ScopeOperation.IP_PACKAGE: review_packaged_equipment}[operation]
    values = dict(inputs)
    if any((type(key) is not str for key in values)):
        raise ValueError('Scope keyword names require native text')
    values.pop('scope_context', None)
    bound = signature(function).bind(*args, **values)
    bound.apply_defaults()
    return SourceSnapshot(bound.arguments)

def validate_context(context, *, source_release=None, project_id=None, target_id=None):
    if context is None:
        return
    if not isinstance(context, ScopeContext):
        raise ValueError('scope_context requires ScopeContext')
    if source_release is not None and dict(context.source_release) != dict(source_release):
        raise ValueError('Scope context and source release differ')
    if project_id is not None and context.project_id != project_id:
        raise ValueError('Scope context and project differ')
    if target_id is not None and context.target_id != target_id:
        raise ValueError('Scope context and target differ')

def design_evaluation(context, findings):
    if context is None:
        return None
    checks = []
    for finding in findings:
        if finding.field in ADVISORY_FIELDS:
            continue
        if finding.status not in ('met', 'not_met', 'needs_evidence', 'not_applicable'):
            raise ValueError('Unexpected design declaration status')
        checks.append(CheckResult(context.target_id, finding.field, finding.status, f'Declared GR-1.3 check {finding.field}: {finding.status}', {'finding': finding, 'authority': 'not_authenticated'}))
    return Evaluation('declared_gr_design_intent_checks', (context.target_id,), tuple(checks))

@dataclass(frozen=True)
class ScopeAssessment(ProvenanceIdentity):
    operation: ScopeOperation
    context: ScopeContext | None
    inputs: Mapping
    applicability: bool | None
    required_parts: tuple[str, ...]
    findings: tuple[Finding, ...]
    source_refs: tuple[SourceRef, ...]
    candidate_ids: tuple[str, ...]
    declaration_evaluation: Evaluation | None
    pending: tuple[str, ...]
    record_authority: str = 'not_authenticated'
    full_project_compliance: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        operation = coerce_enum(ScopeOperation, self.operation, field='operation')
        object.__setattr__(self, 'operation', operation)
        if self.context is not None and (not isinstance(self.context, ScopeContext)):
            raise ValueError('Assessment context must be ScopeContext')
        if self.applicability is not None and type(self.applicability) is not bool:
            raise ValueError('Applicability requires bool or unknown')
        expected = GENERAL_FIELDS if operation is ScopeOperation.GENERAL else DESIGN_FIELDS if operation is ScopeOperation.DESIGN else PACKAGE_FIELDS
        findings = tuple(self.findings)
        if any((not isinstance(row, Finding) for row in findings)) or tuple((row.field for row in findings)) != expected:
            raise ValueError('Scope finding inventory differs from its operation')
        for row in findings:
            for name in ('field', 'clause', 'status'):
                valid_key(getattr(row, name), 'finding ' + name)
            if type(row.pdf_page) is not int or row.pdf_page < _piping_reference_rc3('rc3:b3112.gr_scope_project:139:61'):
                raise ValueError('Scope finding requires a positive native page index')
        parts = ids(self.required_parts, 'required parts')
        if any((part not in ('GR', 'IP', 'PL') for part in parts)):
            raise ValueError('Unknown required design part')
        refs = tuple(self.source_refs)
        if not refs or any((not isinstance(row, SourceRef) for row in refs)):
            raise ValueError('Assessment requires positioned SourceRefs')
        if self.context is not None and any((dict(row.release) != dict(self.context.source_release) for row in refs)):
            raise ValueError('Assessment source refs have a different release')
        expected_eval = design_evaluation(self.context, findings) if operation is ScopeOperation.DESIGN else None
        if provenance_sha256(expected_eval) != provenance_sha256(self.declaration_evaluation):
            raise ValueError('Design declaration aggregate differs from its findings')
        flags = _piping_reference('b3112.gr_scope_project:149:14')
        if any((type(getattr(self, name)) is not str or getattr(self, name) != value for name, value in flags.items())):
            raise ValueError('Scope declarations cannot approve a project')
        for name, value in (('findings', findings), ('required_parts', parts), ('source_refs', refs), ('candidate_ids', ids(self.candidate_ids, 'candidate IDs')), ('pending', ids(self.pending, 'pending'))):
            object.__setattr__(self, name, value)
        if not isinstance(self.inputs, Mapping) or any((type(key) is not str for key in self.inputs)):
            raise ValueError('Scope inputs require a native keyword mapping')
        object.__setattr__(self, 'inputs', SourceSnapshot(self.inputs))

    @property
    def input_sha256(self):
        return provenance_sha256(self.inputs)

def make_assessment(operation, context, inputs, result):
    operation = coerce_enum(ScopeOperation, operation, field='operation')
    review = result.get('review')
    findings = tuple(result.get('findings', getattr(review, 'findings', ())))
    applicability = getattr(review, 'applicable', None)
    required_parts = tuple(getattr(review, 'required_parts', ()))
    pending = ['record_authority_not_authenticated', 'full_project_compliance_not_evaluated']
    if context is None:
        pending.append('project_scope_context_missing')
    if operation is ScopeOperation.DESIGN:
        pending.extend((f'advisory:{row.field}:{row.status}' for row in findings if row.field in ADVISORY_FIELDS and row.status in ('recommended_action', 'needs_evidence')))
    return ScopeAssessment(operation, context, inputs, applicability, required_parts, findings, tuple(result['source_refs']), tuple(result['requirement_bindings']), design_evaluation(context, findings) if operation is ScopeOperation.DESIGN else None, tuple(pending))

@dataclass(frozen=True)
class ScopeTargetPlan:
    context: ScopeContext
    is_packaged_equipment: bool | None
    expected_governing_part: str | None = None

    def __post_init__(self):
        if not isinstance(self.context, ScopeContext):
            raise ValueError('Target plan requires ScopeContext')
        if self.is_packaged_equipment is not None and type(self.is_packaged_equipment) is not bool:
            raise ValueError('Package applicability must be bool or unknown')
        if self.expected_governing_part is not None and (type(self.expected_governing_part) is not str or self.expected_governing_part not in ('IP', 'PL')):
            raise ValueError('Target part requires IP/PL or unknown')

@dataclass(frozen=True)
class ScopeProjectPlan(ProvenanceIdentity):
    project_id: str
    source_release: Mapping
    expected_target_ids: tuple[str, ...]
    targets: tuple[ScopeTargetPlan, ...]
    inventory_complete: bool | None = None
    inventory_refs: tuple[Mapping, ...] = ()
    adopted_recommendations: tuple[str, ...] = ()
    adoption_refs: tuple[Mapping, ...] = ()
    not_applicable_reason: str | None = None

    def __post_init__(self):
        valid_key(self.project_id, 'project_id')
        source_release = release(self.source_release)
        targets = tuple(self.targets)
        if any((not isinstance(row, ScopeTargetPlan) for row in targets)):
            raise ValueError('Project target plan inventory requires typed plans')
        expected = ids(self.expected_target_ids, 'expected target IDs')
        names = [row.context.target_id for row in targets]
        if len(set(names)) != len(names) or set(names) - set(expected):
            raise ValueError('Duplicate or foreign project target plan')
        if any((row.context.project_id != self.project_id or dict(row.context.source_release) != source_release for row in targets)):
            raise ValueError('Project target context differs')
        if self.inventory_complete is not None and type(self.inventory_complete) is not bool:
            raise ValueError('Inventory completeness requires bool or unknown')
        adopted = ids(self.adopted_recommendations, 'adopted recommendations')
        if set(adopted) - set(ADVISORY_FIELDS):
            raise ValueError('Unknown scope recommendation adoption')
        if self.not_applicable_reason is not None:
            valid_key(self.not_applicable_reason, 'project scope nonapplicability')
            if expected or targets:
                raise ValueError('Scope nonapplicability requires an empty inventory')
        for name, value in (('targets', targets), ('expected_target_ids', expected), ('adopted_recommendations', adopted), ('source_release', SourceSnapshot(source_release)), ('inventory_refs', references(self.inventory_refs)), ('adoption_refs', references(self.adoption_refs))):
            object.__setattr__(self, name, value)

@dataclass(frozen=True)
class ScopeProjectReview(ProvenanceIdentity):
    plan: ScopeProjectPlan
    assessments: tuple[ScopeAssessment, ...]
    review_coverage: Evaluation
    declared_obligations: Evaluation
    advisory_findings: tuple[Finding, ...]
    pending: tuple[str, ...]
    full_project_compliance: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        object.__setattr__(self, 'assessments', tuple(self.assessments))
        if not isinstance(self.plan, ScopeProjectPlan) or any((not isinstance(row, ScopeAssessment) for row in self.assessments)):
            raise ValueError('Project scope review requires its typed plan and assessments')
        if any((type(value) is not str or value != 'not_evaluated' for value in (self.full_project_compliance, self.engineering_approval))):
            raise ValueError('Declared scope reviews cannot approve an entire project')
        for name in ('assessments', 'advisory_findings'):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        object.__setattr__(self, 'pending', ids(self.pending, 'pending'))
        expected = _project_components(self.plan, self.assessments)
        actual = (self.review_coverage, self.declared_obligations, self.advisory_findings, self.pending)
        if provenance_sha256(expected) != provenance_sha256(actual):
            raise ValueError('Project scope aggregate differs from its plan/assessments')

    def as_dict(self):
        return dict(plan=self.plan, assessments=self.assessments, review_coverage=self.review_coverage.as_dict(), declared_obligations=self.declared_obligations.as_dict(), advisory_findings=self.advisory_findings, pending=self.pending, full_project_compliance=self.full_project_compliance, engineering_approval=self.engineering_approval)

def _project_components(plan, assessments):
    """Aggregate the named GR review duties for actual, explicitly identified targets."""
    if not isinstance(plan, ScopeProjectPlan):
        raise ValueError('Expected ScopeProjectPlan')
    if not isinstance(assessments, (tuple, list)):
        raise ValueError('Assessments require an explicit inventory')
    assessments = tuple(assessments)
    lookup = {}
    seen = set()
    coverage = []
    obligations = []
    advisory = []
    plans = {row.context.target_id: row for row in plan.targets}
    used = set()
    for row in assessments:
        if not isinstance(row, ScopeAssessment) or row.context is None:
            raise ValueError('Project aggregation requires scoped assessments')
        context = row.context
        target = context.target_id
        if target not in plans or context.provenance_sha256 != plans[target].context.provenance_sha256:
            raise ValueError('Assessment target/context is outside the project plan')
        key = (target, row.operation)
        if key in seen:
            raise ValueError('Duplicate target operation assessment')
        seen.add(key)
        lookup[key] = row
    for row in assessments:
        if row.operation is ScopeOperation.IP_PACKAGE:
            key = (row.context.target_id, ScopeOperation.PACKAGE)
            other = lookup.get(key)
            if other is not None and (other.input_sha256 != row.input_sha256 or other.applicability is not row.applicability):
                raise ValueError(_piping_reference_rc3('rc3:b3112.gr_scope_project:257:141'))
            lookup.setdefault(key, row)

    def check(target, name, status, detail, evidence=None):
        return CheckResult(target, name, status, detail, {} if evidence is None else evidence)

    def required(target, operation):
        row = lookup.get((target, operation))
        if row is not None:
            used.add((target, row.operation))
        coverage.append(check(target, operation.value, 'met' if row is not None else 'needs_evidence', 'Scoped review returned' if row is not None else 'Required scoped review is missing', {'assessment': row}))
        return row
    for target in plan.expected_target_ids:
        target_plan = plans.get(target)
        if target_plan is None:
            coverage.append(check(target, 'target_plan', 'needs_evidence', 'Expected target has no plan'))
            obligations.append(check(target, 'obligation_selection', 'needs_evidence', 'No target plan establishes applicable review duties'))
            continue
        coverage.append(check(target, 'inventory_declaration', 'met' if plan.inventory_complete is True and plan.inventory_refs else 'needs_evidence', 'Referenced target inventory declared complete' if plan.inventory_complete is True and plan.inventory_refs else 'Complete referenced project target inventory is unresolved', {'inventory_refs': plan.inventory_refs}))
        general = required(target, ScopeOperation.GENERAL)
        if general is None:
            obligations.append(check(target, 'obligation_selection', 'needs_evidence', 'General scope applicability is unresolved'))
            continue
        applicable = general.applicability
        part = next((value for value in general.required_parts if value in ('IP', 'PL')), None)
        if applicable is False:
            obligations.append(check(target, 'gr_scope_applicability', 'not_applicable', 'Declared general scope places this target outside the assessed duties', {'general': general}))
            continue
        if target_plan.expected_governing_part is not None:
            coverage.append(check(target, 'governing_part', 'needs_evidence' if part is None else 'met' if part == target_plan.expected_governing_part else 'not_met', 'Declared governing part versus expected project part', {'selected_part': part}))
        if target_plan.is_packaged_equipment is None:
            coverage.append(check(target, 'package_target_classification', 'needs_evidence', 'Whether the target is packaged equipment is unknown'))
            if applicable is not False:
                applicable = None
        elif target_plan.is_packaged_equipment:
            package = required(target, ScopeOperation.PACKAGE)
            if package is None:
                applicable = None
            elif any((row.status == 'met' for row in package.findings if row.field in PACKAGE_FIELDS[1:])):
                applicable = False
            elif package.applicability is not True:
                applicable = None
            if part == 'IP':
                required(target, ScopeOperation.IP_PACKAGE)
        if applicable is False:
            obligations.append(check(target, 'gr_scope_applicability', 'not_applicable', 'Declared scope/exclusion conditions place this target outside the assessed GR review duties', {'general': general}))
            continue
        if applicable is None:
            obligations.append(check(target, 'gr_scope_applicability', 'needs_evidence', 'Combined declared scope applicability is unresolved'))
            continue
        design = required(target, ScopeOperation.DESIGN)
        if design is None:
            obligations.append(check(target, 'gr_design_intent', 'needs_evidence', 'Required declared design review is missing'))
            continue
        obligations.extend(design.declaration_evaluation.checks)
        for finding in design.findings:
            if finding.field not in ADVISORY_FIELDS:
                continue
            advisory.append(finding)
            if finding.field in plan.adopted_recommendations:
                status = 'not_met' if finding.status == 'recommended_action' else finding.status
                if not plan.adoption_refs:
                    status = 'needs_evidence'
                obligations.append(check(target, f'adopted:{finding.field}', status, 'Explicitly adopted recommendation; applicability and adoption references retained', {'finding': finding, 'adoption_refs': plan.adoption_refs}))
    reason = plan.not_applicable_reason
    coverage_eval = Evaluation('declared_project_scope_review_coverage', plan.expected_target_ids, tuple(coverage), reason)
    obligation_eval = Evaluation('declared_project_gr_design_obligations', plan.expected_target_ids, tuple(obligations), reason)
    pending = ['record_authority_not_authenticated', 'full_selected_part_requirements_not_evaluated', 'full_project_compliance_not_evaluated']
    if coverage_eval.status not in ('met', 'not_applicable'):
        pending.append('scope_review_coverage_incomplete_or_failed')
    if obligation_eval.status not in ('met', 'not_applicable'):
        pending.append('declared_design_obligations_incomplete_or_failed')
    pending.extend((f'unused_assessment:{row.context.target_id}:{row.operation.value}' for row in assessments if (row.context.target_id, row.operation) not in used))
    return (coverage_eval, obligation_eval, tuple(advisory), tuple(pending))

def evaluate_scope_project(plan, assessments):
    """Return coverage and declared duties for the explicit project target inventory."""
    coverage, obligations, advisory, pending = _project_components(plan, assessments)
    return ScopeProjectReview(plan, tuple(assessments), coverage, obligations, advisory, pending)

def validate_scope_request(wrapper, inputs, *, project_id=None, target_id=None, source_release=None, resolved=False):
    if wrapper not in tuple((operation.value for operation in ScopeOperation)):
        return
    context = inputs.get('scope_context')
    from .api import ResultRef
    if isinstance(context, ResultRef) and (not resolved):
        return
    validate_context(context, source_release=source_release, project_id=project_id, target_id=target_id)
