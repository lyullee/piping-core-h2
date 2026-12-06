"""Headless module facades with explicit project/release and evidence injection.

Results retain native values/findings and source traces. Software completion does
not aggregate unrelated module findings into an engineering approval.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, field, asdict, fields, is_dataclass
import re
from types import MappingProxyType
from .api import RuleRequest, _map_refs, _source_key
from .errors import capture_operation
from .evidence_store import Evidence
from .provenance import SourceSnapshot
from .repositories import ReadRepositories, normalized_release
from .report_store import valid_key
APPLICATION_VERSION = 'b3112.application/1'
MODULE_SCOPES = MappingProxyType(_piping_reference('b3112.application:19:31'))

def _native_text(value, name):
    if type(value) is not str:
        raise ValueError(f'{name} requires a native string')
    valid_key(value, name)

@dataclass(frozen=True)
class EvalContext:
    project_id: str
    snapshot_id: str
    target_id: str
    release: Mapping
    unit_system: str
    evidence_ids: tuple[str, ...] = ()
    adopted_options: Mapping = field(default_factory=dict)
    unit_basis: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('project_id', 'snapshot_id', 'target_id'):
            _native_text(getattr(self, name), name)
        if type(self.unit_system) is not str or self.unit_system not in ('SI', 'US'):
            raise ValueError('Declare SI or US project unit system')
        if not isinstance(self.evidence_ids, (tuple, list)):
            raise ValueError('evidence_ids requires an explicit sequence')
        ids = tuple(self.evidence_ids)
        for identifier in ids:
            _native_text(identifier, 'evidence_id')
        if len(set(ids)) != len(ids):
            raise ValueError('Duplicate evidence ID in evaluation context')
        object.__setattr__(self, 'evidence_ids', ids)
        if not isinstance(self.release, Mapping) or any((type(k) is not str or (v is not None and type(v) is not str) for k, v in self.release.items())):
            raise ValueError('Evaluation release requires native identity keys and values')
        object.__setattr__(self, 'release', SourceSnapshot(normalized_release(self.release)))
        object.__setattr__(self, 'adopted_options', SourceSnapshot(self.adopted_options))
        basis = SourceSnapshot(self.unit_basis)
        for dimension, unit in basis.items():
            _native_text(dimension, 'unit dimension')
            _native_text(unit, 'unit')
        object.__setattr__(self, 'unit_basis', basis)

@dataclass(frozen=True)
class EvidenceInput:
    evidence_id: str
    field: tuple[str, ...] = ()

    def __post_init__(self):
        _native_text(self.evidence_id, 'evidence_id')
        if not isinstance(self.field, tuple) or any((type(key) is not str or not key for key in self.field)):
            raise ValueError('EvidenceInput field must be a tuple of mapping/DTO field names')

@dataclass(frozen=True)
class MaterialQuery:
    part: str | None = None
    organization: str | None = None
    specification: str | None = None
    grade: str | None = None
    material_class: str | None = None
    include_notes: bool = True

    def __post_init__(self):
        if self.part is not None and (type(self.part) is not str or self.part not in ('IP', 'PL')):
            raise ValueError('Material query part requires IP, PL or None')
        for name in ('organization', 'specification', 'grade', 'material_class'):
            if getattr(self, name) is not None:
                _native_text(getattr(self, name), name)
        if type(self.include_notes) is not bool:
            raise ValueError('include_notes requires bool')

@dataclass(frozen=True)
class ModuleResult:
    module: str
    case_id: str
    context: EvalContext
    case: Mapping
    pending: tuple[str, ...] = ()
    engine_version: str = APPLICATION_VERSION

    def __post_init__(self):
        if type(self.module) is not str or self.module not in MODULE_SCOPES:
            raise ValueError('Unknown module namespace')
        _native_text(self.case_id, 'case_id')
        if not isinstance(self.context, EvalContext):
            raise ValueError('ModuleResult requires EvalContext')
        if not isinstance(self.case, Mapping) or 'result' not in self.case:
            raise ValueError('ModuleResult requires its native result envelope')
        object.__setattr__(self, 'case', SourceSnapshot(self.case))
        if not isinstance(self.pending, (tuple, list)) or any((type(item) is not str or not item.strip() for item in self.pending)):
            raise ValueError('Module pending reasons require a sequence of nonempty text')
        if len(set(self.pending)) != len(self.pending):
            raise ValueError('Duplicate module pending reason')
        object.__setattr__(self, 'pending', tuple(self.pending))
        if type(self.engine_version) is not str or self.engine_version != APPLICATION_VERSION:
            raise ValueError('Unsupported module result application adapter version')
        _validate_module_case(self.module, self.case_id, self.context, self.case)
        if not set(_native_pending(self.value)) <= set(self.pending):
            raise ValueError('Module result omits required native pending reasons')
        from .dependency_trace import case_pending
        if not set(case_pending(self.case)) <= set(self.pending):
            raise ValueError('Module result omits dependency provenance pending reasons')

    @property
    def value(self):
        return self.case['result']

    @property
    def findings(self):
        value = self.value
        findings = value.get('findings') if isinstance(value, Mapping) else getattr(value, 'findings', None)
        return None if findings is None else tuple(findings)

    @property
    def trace(self):
        return SourceSnapshot({key: value for key, value in self.case.items() if key != 'result'})

    @property
    def execution_state(self):
        return 'completed'

    @property
    def engineering_approval(self):
        return 'not_evaluated'

class ModuleAPI:

    def __init__(self, application, name):
        if not isinstance(name, str) or name not in MODULE_SCOPES:
            raise ValueError('Unknown module namespace')
        self._app = application
        self._name = name

    @property
    def name(self):
        return self._name

    def _matches(self, request):
        selector = request.clause_id or request.table_label
        return isinstance(selector, str) and re.match(MODULE_SCOPES[self.name], selector) is not None

    def routes(self):
        return tuple((row for row in self._app.repositories.routes() if self._matches(RuleRequest(row.get('clause_id'), row.get('wrapper', ''), {}, table_label=row.get('table_label')))))

    def evaluate(self, request, *, ctx, case_id):
        return self._evaluate(request, ctx=ctx, case_id=case_id)[0]

    def evaluate_with_report(self, request, *, ctx, case_id):
        """Return the native module result and its actual execution report."""
        return self._evaluate(request, ctx=ctx, case_id=case_id)

    def _evaluate(self, request, *, ctx, case_id):
        if not isinstance(request, RuleRequest) or not self._matches(request):
            raise ValueError('Requested clause/table is outside the module namespace')
        pending, evidence = self._app._context(ctx)
        sources = {}

        def resolve(reference, path):
            if reference.evidence_id not in evidence:
                raise ValueError('EvidenceInput is outside the declared context evidence inventory')
            value = evidence[reference.evidence_id].payload
            for key in reference.field:
                if isinstance(value, Mapping) and key in value:
                    value = value[key]
                elif is_dataclass(value) and any((member.name == key for member in fields(value))):
                    value = getattr(value, key)
                else:
                    raise ValueError(f'Evidence {reference.evidence_id!r} has no field {reference.field!r}')
            from .dependency_trace import evidence_unit_binding
            evidence_unit_binding(evidence[reference.evidence_id], reference, ctx)
            key = _source_key(path)
            if key in sources:
                raise ValueError('Ambiguous EvidenceInput target path; use distinct string keys')
            sources[key] = reference
            return value
        prepared = RuleRequest(request.clause_id, request.wrapper, _map_refs(request.inputs, lambda ref, path: resolve(ref, ('inputs', *path)), reference_type=EvidenceInput), args=_map_refs(request.args, lambda ref, path: resolve(ref, ('args', *path)), reference_type=EvidenceInput), table_label=request.table_label)
        _validate_call_context(prepared, ctx)
        report = self._app.repositories.run({case_id: prepared}, providers=self._app.providers, project_id=ctx.project_id)
        case = dict(report['results'][case_id])
        case['evidence_sources'] = sources
        from .dependency_trace import build_context_trace, case_pending
        case['dependency_context_trace'] = build_context_trace(case, ctx, evidence)
        from .performance_binding import validate_stored_case as validate_performance_result
        validate_performance_result(case, ctx.release, ctx.project_id)
        from .facility_binding import validate_stored_case as validate_facility_result
        validate_facility_result(case, ctx.release, ctx.project_id)
        from .shutdown_binding import validate_stored_case as validate_shutdown_result
        validate_shutdown_result(case, ctx.release, ctx.project_id)
        from .preheat_binding import validate_stored_case as validate_preheat_result
        validate_preheat_result(case, ctx.release, ctx.project_id)
        pending = tuple(dict.fromkeys((*pending, *_native_pending(case['result']), *case_pending(case))))
        return (ModuleResult(self.name, case_id, ctx, case, pending), report)

    def try_evaluate(self, request, *, ctx, case_id):
        return capture_operation('module_execution', self.evaluate, request, ctx=ctx, case_id=case_id, context={'module': self.name, 'case_id': case_id, 'project_id': getattr(ctx, 'project_id', None)})

    def _named(self, request, wrappers, *, ctx, case_id):
        if not isinstance(request, RuleRequest) or request.wrapper not in wrappers:
            raise ValueError('Request does not match this named module operation')
        return self.evaluate(request, ctx=ctx, case_id=case_id)

class MaterialsAPI(ModuleAPI):

    def _matches(self, request):
        return request.wrapper in ('review_ix1a_stress_by_material', 'review_material_performance') or super()._matches(request)

    def resolve(self, query, *, ctx, case_id):
        if not isinstance(query, MaterialQuery):
            raise ValueError('resolve requires MaterialQuery')
        pending, _ = self._app._context(ctx)
        rows = self._app.repositories.material_index(**asdict(query))
        status = 'no_match' if not rows else 'single_candidate' if len(rows) == 1 else 'multiple_candidates'
        case = dict(clause_id='GR-2.1.1', wrapper='material_index', inputs=asdict(query), catalog_links=[], lookup_dataset='gr_material_index', release=dict(self._app.repositories.release), result={'selection_status': status, 'candidates': rows})
        return ModuleResult(self.name, case_id, ctx, case, pending)

    def allowable_stress(self, request, *, ctx, case_id):
        return self._named(request, {'review_ix1a_stress_by_material'}, ctx=ctx, case_id=case_id)

    def factor(self, request, *, ctx, case_id):
        return self._named(request, {'review_material_performance'}, ctx=ctx, case_id=case_id)

class IpPressureAPI(ModuleAPI):

    def straight_pipe(self, request, *, ctx, case_id):
        return self._named(request, {'review_ip_straight_pipe'}, ctx=ctx, case_id=case_id)

    def branch_reinforcement(self, request, *, ctx, case_id):
        return self._named(request, {'review_ip_branch_reinforcement', 'review_ip_branch_external_pressure'}, ctx=ctx, case_id=case_id)

class PlDesignAPI(ModuleAPI):

    def steel_pipe(self, request, *, ctx, case_id):
        return self._named(request, {'evaluate_pl_pipeline_pressure'}, ctx=ctx, case_id=case_id)

class Application:

    def __init__(self, repositories, *, evidence_store=None, providers=None):
        if not isinstance(repositories, ReadRepositories):
            raise ValueError('Inject ReadRepositories')
        self._repositories = repositories
        self._evidence_store = evidence_store
        self._providers = providers
        self._materials = MaterialsAPI(self, 'materials')
        self._ip_pressure = IpPressureAPI(self, 'ip_pressure')
        self._pl_design = PlDesignAPI(self, 'pl_pressure_installation')

    @property
    def repositories(self):
        return self._repositories

    @property
    def evidence_store(self):
        return self._evidence_store

    @property
    def providers(self):
        return self._providers

    @property
    def materials(self):
        return self._materials

    @property
    def ip_pressure(self):
        return self._ip_pressure

    @property
    def pl_design(self):
        return self._pl_design

    def module(self, name):
        named = {'materials': self.materials, 'ip_pressure': self.ip_pressure, 'pl_pressure_installation': self.pl_design}
        return named[name] if name in named else ModuleAPI(self, name)

    def evaluate_boundary(self, module, request, *, ctx, case_id, quantity_contracts=None):
        """Adapt explicitly declared quantities and retain a typed execution trace."""
        from .boundary import evaluate_boundary
        return evaluate_boundary(self, module, request, ctx=ctx, case_id=case_id, quantity_contracts=quantity_contracts)

    def record_trace(self, trace, *, evidence_id):
        from .boundary import record_trace
        return record_trace(self, trace, evidence_id=evidence_id)

    def load_trace(self, *, ctx, evidence_id):
        from .boundary import load_trace
        return load_trace(self, ctx=ctx, evidence_id=evidence_id)

    def aggregate_scope_project(self, plan, results):
        """Join source-bound module results for the plan's explicit project targets."""
        from .gr_scope_project import ScopeProjectPlan, evaluate_scope_project
        from .gr_scope_contract import validate_stored_case
        if not isinstance(plan, ScopeProjectPlan) or dict(plan.source_release) != dict(self.repositories.release):
            raise ValueError('Scope project plan differs from repository release')
        if not isinstance(results, (tuple, list)):
            raise ValueError('Module results require an explicit inventory')
        assessments = []
        for result in results:
            if not isinstance(result, ModuleResult) or result.context.project_id != plan.project_id:
                raise ValueError('Module result belongs to another project')
            self._context(result.context)
            case = result.case
            assessment = result.value.get('scope_assessment') if isinstance(result.value, Mapping) else None
            if assessment is None or assessment.context is None or assessment.context.target_id != result.context.target_id:
                raise ValueError('Module result has no bound scope assessment')
            validate_stored_case(case, plan.source_release, plan.project_id)
            assessments.append(assessment)
        return evaluate_scope_project(plan, assessments)

    def aggregate_branch_coverage(self, project_id, expected_zone_ids, results):
        """Join captured branch cases after their native stored-case replay."""
        from .branch_binding import evaluate_branch_coverage
        from .ip34_welded_branch import validate_welded_branch_stored_case
        if not isinstance(results, (tuple, list)):
            raise ValueError('Module results require an explicit sequence')
        assessments = []
        for result in results:
            if not isinstance(result, ModuleResult) or result.context.project_id != project_id:
                raise ValueError('Branch result belongs to another project')
            self._context(result.context)
            validate_welded_branch_stored_case(result.case, self.repositories.release, project_id)
            if result.case.get('wrapper') not in ('review_ip_branch_reinforcement', 'review_ip_branch_external_pressure'):
                raise ValueError('Coverage requires an actual branch reinforcement case')
            assessment = result.value.get('branch_assessment')
            if assessment is None:
                raise ValueError('Branch result has no identified assessment')
            assessments.append(assessment)
        return evaluate_branch_coverage(expected_zone_ids, assessments, project_id=project_id, release=self.repositories.release)

    def aggregate_load_coverage(self, project_id, expected_case_ids, results):
        from .pl_load_binding import evaluate_load_coverage, validate_stored_case
        if not isinstance(results, (tuple, list)):
            raise ValueError('Load module results require an explicit sequence')
        assessments = []
        for result in results:
            if not isinstance(result, ModuleResult) or result.context.project_id != project_id:
                raise ValueError('Load result belongs to another project')
            self._context(result.context)
            if result.case.get('wrapper') != 'evaluate_pl_stress':
                raise ValueError('Load coverage requires an actual registered stress case')
            validate_stored_case(result.case, self.repositories.release, project_id)
            a = result.value.get('load_assessment')
            if a is None:
                raise ValueError('Load result has no assessment')
            assessments.append(a)
        return evaluate_load_coverage(expected_case_ids, assessments, project_id=project_id, release=self.repositories.release)

    def aggregate_material_coverage(self, project_id, expected_reviews, results, *, not_applicable_reason=None):
        """Join declared wrapper coverage; preserve native condition outcomes."""
        from .material_runtime import MaterialAssessment, evaluate_material_coverage, validate_stored_case
        if not isinstance(results, (list, tuple)):
            raise ValueError('Module results require an explicit inventory')
        assessments = []
        for result in results:
            if not isinstance(result, ModuleResult) or result.context.project_id != project_id:
                raise ValueError('Material module result belongs to another project')
            self._context(result.context)
            assessment = result.value.get('material_assessment') if isinstance(result.value, Mapping) else None
            if not isinstance(assessment, MaterialAssessment) or assessment.context is None or assessment.context.target_id != result.context.target_id:
                raise ValueError('Material module result lacks a matching target context')
            validate_stored_case(result.case, self.repositories.release, project_id)
            assessments.append(assessment)
        return evaluate_material_coverage(project_id, self.repositories.release, expected_reviews, assessments, not_applicable_reason=not_applicable_reason)

    def _context(self, ctx):
        if not isinstance(ctx, EvalContext):
            raise ValueError('Supply an explicit EvalContext')
        if ctx.release != self.repositories.release:
            raise ValueError('Evaluation context and repository releases differ')
        pending = []
        evidence = {}
        if not ctx.unit_basis:
            pending.append('scalar_unit_basis_not_declared')
        if self.evidence_store is None:
            if ctx.evidence_ids:
                raise ValueError('Evidence IDs require an injected EvidenceStore')
            pending.append('project_snapshot_store_not_supplied')
        else:
            snapshot = self.evidence_store.get_snapshot(ctx.snapshot_id)
            if snapshot.project_id != ctx.project_id or snapshot.snapshot_id != ctx.snapshot_id or snapshot.release != ctx.release:
                raise ValueError('Project snapshot does not match evaluation project/ID/release')
            targets = snapshot.context.get('target_ids')
            if targets is None:
                pending.append('project_target_inventory_missing')
            elif not isinstance(targets, (tuple, list)) or ctx.target_id not in targets:
                raise ValueError('Target is outside the project snapshot inventory')
            unit_system = snapshot.context.get('unit_system')
            if unit_system is None:
                pending.append('project_unit_context_not_declared')
            elif unit_system != ctx.unit_system:
                raise ValueError('Project and evaluation unit systems differ')
            if snapshot.context.get('unit_basis') is not None and snapshot.context['unit_basis'] != ctx.unit_basis:
                raise ValueError('Project and evaluation unit bases differ')
            for identifier in ctx.evidence_ids:
                item = self.evidence_store.get(identifier, snapshot_id=ctx.snapshot_id)
                if not isinstance(item, Evidence) or item.evidence_id != identifier:
                    raise ValueError('Required project evidence is missing or mismatched')
                target = item.payload.get('target_id')
                if target is None:
                    pending.append(f'evidence_target_not_declared:{identifier}')
                elif target != ctx.target_id:
                    raise ValueError('Evidence target does not match the evaluation target')
                evidence[identifier] = item
        return (tuple(pending), evidence)

    def record(self, result, *, evidence_id):
        if not isinstance(result, ModuleResult):
            raise ValueError('record requires ModuleResult')
        required, evidence = self._context(result.context)
        from .dependency_trace import validate_context_trace
        validate_context_trace(result.case, result.context, evidence)
        _validate_module_case(result.module, result.case_id, result.context, result.case)
        if not set((*required, *_native_pending(result.value))) <= set(result.pending):
            raise ValueError('Module result omits current context/native pending reasons')
        if self.evidence_store is None:
            raise ValueError('Recording requires an injected EvidenceStore')
        return self.evidence_store.put(Evidence(evidence_id, 'module_evaluation', {'result': result, 'engineering_approval': 'not_evaluated'}), snapshot_id=result.context.snapshot_id)

def _validate_module_case(module, case_id, ctx, case):
    """See the public API and extraction documentation."""
    from .api import _request_selector
    required = {'result', 'clause_id', 'wrapper', 'inputs', 'catalog_links'}
    if not required <= case.keys() or not isinstance(case['inputs'], Mapping):
        raise ValueError('Module result requires its complete native case envelope')
    if case['wrapper'] == 'material_index':
        if module != 'materials' or case['clause_id'] != 'GR-2.1.1' or case.get('lookup_dataset') != 'gr_material_index' or (case.get('release') != ctx.release):
            raise ValueError('Material lookup result namespace/source differs')
        MaterialQuery(**dict(case['inputs']))
        result = case['result']
        if not isinstance(result, Mapping) or not isinstance(result.get('candidates'), (tuple, list)):
            raise ValueError('Material lookup requires candidate inventory')
        rows = result['candidates']
        expected = 'no_match' if not rows else 'single_candidate' if len(rows) == 1 else 'multiple_candidates'
        if result.get('selection_status') != expected:
            raise ValueError('Material lookup status differs from its candidates')
        return
    selector, value = _request_selector(case_id, case['wrapper'], case['clause_id'], case.get('table_label'))
    special = module == 'materials' and case['wrapper'] in ('review_ix1a_stress_by_material', 'review_material_performance')
    if not special and re.match(MODULE_SCOPES[module], value) is None:
        raise ValueError('Module result case is outside its module namespace')
    links = case['catalog_links']
    if not isinstance(links, list) or not links or any((not isinstance(row, Mapping) or row.get(selector) != value or row.get('wrapper') != case['wrapper'] for row in links)):
        raise ValueError('Module result lacks matching catalog provenance')
    if type(case.get('args')) is not tuple:
        raise ValueError('Module result requires native tuple args')
    request = RuleRequest(case['clause_id'], case['wrapper'], case['inputs'], args=case['args'], table_label=case.get('table_label'))
    _validate_call_context(request, ctx)
    from .dependency_trace import validate_case_trace, validate_context_trace
    validate_case_trace(case, ctx.release, project_id=ctx.project_id)
    validate_context_trace(case, ctx)

def _validate_call_context(prepared, ctx):
    if prepared.wrapper in ('review_consumable_insert', 'review_ip_construction_joining_material'):
        from .insert_figure_geometry import validate_context as validate_insert_context
        validate_insert_context(prepared.inputs.get('insert_geometry'), ctx)
    from .opening_binding import request_binding as opening_request_binding
    opening_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, source_release=ctx.release, context=ctx, resolved=True)
    from .branch_binding import request_binding as branch_request_binding
    branch_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, unit_basis=ctx.unit_basis, context=ctx, resolved=True)
    from .pl_load_binding import request_binding as load_request_binding
    load_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, source_release=ctx.release, context=ctx, resolved=True)
    if prepared.inputs.get('unit_system', ctx.unit_system) != ctx.unit_system:
        raise ValueError('Request and evaluation unit systems differ')
    for name in ('unit', 'length_unit'):
        unit = prepared.inputs.get(name)
        if unit in ('mm', 'in') and unit != ('mm' if ctx.unit_system == 'SI' else 'in'):
            raise ValueError('Request length unit and evaluation unit system differ')
        if unit in ('mm', 'in') and ctx.unit_basis.get('length') not in (None, unit):
            raise ValueError('Request length unit conflicts with the declared evaluation dimension')
    allowance = prepared.inputs.get('allowance_inputs') if prepared.wrapper == 'review_ip_straight_pipe' else None
    if isinstance(allowance, Mapping):
        unit = allowance.get('unit')
        if unit != ('mm' if ctx.unit_system == 'SI' else 'in') or ctx.unit_basis.get('length') not in (None, unit):
            raise ValueError('Structured allowance length unit and evaluation context differ')
    if prepared.wrapper == 'review_ip_expansion_joint':
        if ctx.unit_system != 'US' or ctx.unit_basis.get('length') not in (None, 'in') or ctx.unit_basis.get('velocity') not in (None, 'ft/s', 'ft_per_sec'):
            raise ValueError(_piping_reference_rc3('rc3:b3112.application:423:29'))
    from .ip62_supports import validate_context as validate_support_context
    validate_support_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip913_assembly import validate_context as validate_assembly_context
    validate_assembly_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_system, ctx.unit_basis)
    from .ip10457_survey import validate_context as validate_survey_context
    validate_survey_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip10456_ultrasonic import validate_context as validate_ut_context
    validate_ut_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip105_preparation import validate_context as validate_preparation_context
    validate_preparation_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip106_hydrostatic import validate_context as validate_hydrostatic_context
    validate_hydrostatic_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip107_109_leak_tests import validate_context as validate_pressure_test_context
    validate_pressure_test_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip226_stress_limits import validate_limits_context
    validate_limits_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ix1b_binding import validate_context as validate_ix1b_context
    validate_ix1b_context(prepared.wrapper, prepared.inputs, ctx.unit_basis)
    from .ip229_joint_quality import validate_rt_context
    validate_rt_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_basis)
    from .ip33_miter import validate_miter_context
    validate_miter_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_system, ctx.unit_basis)
    from .gr21_material_pressure import validate_material_pressure_context
    validate_material_pressure_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_system, ctx.unit_basis)
    from .gr21_toughness_table import validate_context as validate_toughness_context
    validate_toughness_context(prepared.wrapper, prepared.inputs, ctx.unit_basis)
    from .material_figure_binding import validate_context as validate_figure_context
    validate_figure_context(prepared.wrapper, prepared.inputs, ctx.unit_basis)
    from .ip34_extruded_outlet import validate_extruded_context
    validate_extruded_context(prepared.wrapper, prepared.inputs, prepared.args, ctx.unit_system, ctx.unit_basis)
    if prepared.wrapper == 'review_ip_flange_bolting':
        from .ip53_selection import FlangeBoltingInput
        data = prepared.inputs.get('evidence') if not prepared.args else prepared.args[0]
        if type(data) is FlangeBoltingInput:
            for dimension, unit in (('stress', data.stress_unit), ('temperature', data.temperature_unit)):
                if ctx.unit_basis.get(dimension) not in (None, unit):
                    raise ValueError(_piping_reference_rc3('rc3:b3112.application:460:37'))
    if prepared.wrapper == 'review_ip_flange_joint' and prepared.inputs.get('temperature') is not None:
        from .ip32_coefficient import TemperatureUnit
        if ctx.unit_basis.get('temperature') not in (None, prepared.inputs.get('unit', TemperatureUnit.CELSIUS)):
            raise ValueError('Flange joint temperature unit conflicts with the evaluation unit context')
    service_kind = prepared.args[0] if prepared.args else prepared.inputs.get('kind')
    if prepared.wrapper == 'review_ip_service_joint' and service_kind == 'taper_threaded':
        unit = prepared.inputs.get('unit')
        compatible = ('psi', 'psig') if unit == 'psig' else ('kPa',) if unit == 'kPa' else ()
        if ctx.unit_basis.get('pressure') is not None and ctx.unit_basis['pressure'] not in compatible or ctx.unit_basis.get('pressure_basis') not in (None, 'gauge'):
            raise ValueError('Taper joint gauge pressure unit/basis conflicts with the evaluation context')
    numeric = prepared.inputs.get('numeric_inputs')
    if numeric is not None:
        from .repair_calculation import PressureReductionInput, GrindingInput
        if isinstance(numeric, GrindingInput):
            if ctx.unit_system != 'US' or ctx.unit_basis.get('length') not in (None, 'in'):
                raise ValueError(_piping_reference_rc3('rc3:b3112.application:477:33'))
        elif isinstance(numeric, PressureReductionInput):
            for dimension, unit in (('pressure', numeric.pressure_unit), ('pressure_basis', numeric.pressure_basis)):
                if ctx.unit_basis.get(dimension) not in (None, unit):
                    raise ValueError('Pressure calculation and evaluation unit/basis differ')
    from .maop_basis import validate_call_scope
    validate_call_scope(prepared.inputs.get('context'), project_id=ctx.project_id, section_id=ctx.target_id, release=ctx.release, unit_basis=ctx.unit_basis)
    from .pipeline_scope_basis import validate_scope_binding
    validate_scope_binding(prepared.inputs.get('scope'), project_id=ctx.project_id, target_id=ctx.target_id, release=ctx.release)
    from .system_analysis import validate_analysis_binding, AnalysisBoundary
    validate_analysis_binding(design=prepared.inputs.get('design'), basis=prepared.inputs.get('basis'), analysis_record=prepared.inputs.get('analysis_record'), project_id=ctx.project_id, system_id=ctx.target_id, release=ctx.release, unit_basis=ctx.unit_basis)
    from .ip61_flexibility_screen import validate_call_scope as validate_flexibility_scope
    validate_flexibility_scope(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, system_id=ctx.target_id, release=ctx.release, unit_basis=ctx.unit_basis, unit_system=ctx.unit_system)
    from .ip61_displacement import validate_call_scope as validate_displacement_scope
    validate_displacement_scope(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, system_id=ctx.target_id, release=ctx.release, unit_basis=ctx.unit_basis, unit_system=ctx.unit_system)
    if prepared.wrapper == 'calculate_ip_thermal_inputs':
        from .ip61_thermal import validate_context as validate_thermal_context
        thermal_design = prepared.args[0] if prepared.args else prepared.inputs.get('design')
        thermal_properties = prepared.args[1] if len(prepared.args) > 1 else prepared.inputs.get('properties')
        validate_thermal_context(thermal_design, thermal_properties, ctx.unit_basis)
    from .proof_records import validate_record_binding, ProofRecordReview
    validate_record_binding(prepared.inputs.get('record'), project_id=ctx.project_id, target_id=ctx.target_id, release=ctx.release, unit_basis=ctx.unit_basis)
    from .case186_validation import validate_application_inputs, qualification_pending
    validate_application_inputs(prepared.wrapper, prepared.inputs, prepared.args, ctx)
    from .gr_scope_project import validate_scope_request, ScopeAssessment
    validate_scope_request(prepared.wrapper, prepared.inputs, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, resolved=True)
    from .charpy_evidence import request_binding, CharpyAssessment
    request_binding(prepared.wrapper, prepared.inputs, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, resolved=True)
    from .material_runtime import request_binding as material_request_binding, MaterialAssessment
    material_request_binding(prepared.wrapper, prepared.inputs, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, resolved=True)
    from .performance_binding import request_binding as performance_request_binding
    performance_request_binding(prepared.wrapper, prepared.inputs, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, unit_basis=ctx.unit_basis, resolved=True)
    from .facility_binding import request_binding as facility_request_binding
    facility_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, unit_basis=ctx.unit_basis, resolved=True)
    from .shutdown_binding import request_binding as shutdown_request_binding
    shutdown_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, resolved=True)
    from .preheat_binding import request_binding as preheat_request_binding
    preheat_request_binding(prepared.wrapper, prepared.inputs, prepared.args, project_id=ctx.project_id, target_id=ctx.target_id, source_release=ctx.release, unit_basis=ctx.unit_basis, unit_system=ctx.unit_system, resolved=True)

def _native_pending(result):
    from .system_analysis import AnalysisBoundary
    from .proof_records import ProofRecordReview
    from .case186_validation import qualification_pending
    from .gr_scope_project import ScopeAssessment
    from .charpy_evidence import CharpyAssessment
    from .material_runtime import MaterialAssessment
    pending = ()
    analysis = result.get('analysis_boundary') if isinstance(result, Mapping) else getattr(result, 'analysis_boundary', None)
    if isinstance(analysis, AnalysisBoundary):
        pending = tuple(dict.fromkeys((*pending, *analysis.pending_checks)))
    records = result.get('record_review') if isinstance(result, Mapping) else None
    if isinstance(records, ProofRecordReview):
        pending = tuple(dict.fromkeys((*pending, *records.pending)))
    from .app_vii_leak_grades import LeakGradeBasis
    leak_basis = result.get('leak_grade_basis') if isinstance(result, Mapping) else None
    if isinstance(leak_basis, LeakGradeBasis):
        pending = tuple(dict.fromkeys((*pending, *leak_basis.pending)))
    pending = tuple(dict.fromkeys((*pending, *qualification_pending(result))))
    scope_assessment = result.get('scope_assessment') if isinstance(result, Mapping) else None
    if isinstance(scope_assessment, ScopeAssessment):
        pending = tuple(dict.fromkeys((*pending, *scope_assessment.pending)))
    charpy_assessment = result.get('charpy_assessment') if isinstance(result, Mapping) else None
    if isinstance(charpy_assessment, CharpyAssessment):
        pending = tuple(dict.fromkeys((*pending, *charpy_assessment.pending)))
    material_assessment = result.get('material_assessment') if isinstance(result, Mapping) else None
    if isinstance(material_assessment, MaterialAssessment):
        pending = tuple(dict.fromkeys((*pending, *material_assessment.pending)))
    from .cladding_binding import pending as cladding_pending
    pending = tuple(dict.fromkeys((*pending, *cladding_pending(result))))
    from .joining_sources import joining_pending
    pending = tuple(dict.fromkeys((*pending, *joining_pending(result))))
    from .performance_binding import performance_pending
    pending = tuple(dict.fromkeys((*pending, *performance_pending(result))))
    from .facility_binding import facility_pending
    pending = tuple(dict.fromkeys((*pending, *facility_pending(result))))
    from .shutdown_binding import shutdown_pending
    pending = tuple(dict.fromkeys((*pending, *shutdown_pending(result))))
    from .preheat_binding import preheat_pending
    pending = tuple(dict.fromkeys((*pending, *preheat_pending(result))))
    from .branch_binding import branch_pending
    pending = tuple(dict.fromkeys((*pending, *branch_pending(result))))
    from .ip227_design_stress import design_stress_pending
    pending = tuple(dict.fromkeys((*pending, *design_stress_pending(result))))
    from .ip10457_survey import survey_pending
    pending = tuple(dict.fromkeys((*pending, *survey_pending(result))))
    from .integrity_binding import integrity_pending
    pending = tuple(dict.fromkeys((*pending, *integrity_pending(result))))
    from .material_assignment import material_assignment_pending
    pending = tuple(dict.fromkeys((*pending, *material_assignment_pending(result))))
    from .bolting_use import use_pending
    pending = tuple(dict.fromkeys((*pending, *use_pending(result))))
    from .ix1b_binding import yield_pending
    pending = tuple(dict.fromkeys((*pending, *yield_pending(result))))
    from .material_fabrication import pending as material_fabrication_pending
    pending = tuple(dict.fromkeys((*pending, *material_fabrication_pending(result))))
    from .opening_binding import opening_pending
    pending = tuple(dict.fromkeys((*pending, *opening_pending(result))))
    from .pl_load_binding import load_pending
    pending = tuple(dict.fromkeys((*pending, *load_pending(result))))
    return pending
