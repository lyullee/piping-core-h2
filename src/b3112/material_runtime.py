"""Material wrapper invocation ownership and declared evidence boundaries."""

from b3112._reference_data import reference_literal as _piping_reference
from .enum_contracts import coerce_enum
from collections.abc import Mapping
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass,field
from datetime import date
from enum import Enum
from functools import wraps
from inspect import signature,Parameter

from .provenance import SourceSnapshot,ProvenanceIdentity,owned_record,provenance_sha256 as sha
from .report_store import valid_key,validate_release
from .source_binding import SourceRef
from .material_profile import PROFILE

_WRAPPERS={}
_CURRENT=ContextVar('material_wrapper_frame',default=None)


def release_values(value):
    if not isinstance(value,Mapping) or any(type(key) is not str for key in value):raise ValueError('Material release requires native identity keys')
    if any(item is not None and type(item) is not str for item in value.values()):raise ValueError('Material release requires native identity values')
    value=validate_release(value)
    return {name:value.get(name) for name in ('edition','document_sha256','catalog_sha256','staging_sha256')}


def digest_value(value,name):
    if type(value) is not str or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):raise ValueError(f'{name} requires SHA-256')


def _native_text(value,name):
    if type(value) is not str:raise ValueError(f'{name} requires a native string')
    valid_key(value,name)


class MaterialEvidenceRole(str,Enum):
    MATERIAL_IDENTITY='material_identity'
    DESIGN_BASIS='design_basis'
    TEST_DATA='test_data'
    QUALIFICATION='qualification'
    OWNER='owner'
    SERVICE_HISTORY='service_history'


@dataclass(frozen=True)
class MaterialContext(ProvenanceIdentity):
    project_id: str
    target_id: str
    revision: str
    source_release: Mapping
    assessed_on: date

    def __post_init__(self):
        for name in ('project_id','target_id','revision'):_native_text(getattr(self,name),name)
        if type(self.assessed_on) is not date:raise ValueError('Material assessed_on requires native date')
        object.__setattr__(self,'source_release',SourceSnapshot(release_values(self.source_release)))


@dataclass(frozen=True)
class MaterialEvidenceRecord(ProvenanceIdentity):
    record_id: str
    context: MaterialContext
    roles: tuple[MaterialEvidenceRole,...]
    uri: str
    sha256: str
    input_sha256: str
    issued_on: date | None = None
    issuer_id: str | None = None
    metadata: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('record_id','uri'):_native_text(getattr(self,name),name)
        digest_value(self.sha256,'Material record');digest_value(self.input_sha256,'Material input binding')
        if not isinstance(self.context,MaterialContext):raise ValueError('Material evidence requires MaterialContext')
        if not isinstance(self.roles,(tuple,list)) or not self.roles:raise ValueError('Material record requires explicit roles')
        roles=tuple(coerce_enum(MaterialEvidenceRole, role, field='role') for role in self.roles)
        if len(set(roles))!=len(roles):raise ValueError('Duplicate material evidence role')
        if self.issued_on is not None and (type(self.issued_on) is not date or self.issued_on>self.context.assessed_on):raise ValueError('Material record date follows assessment or is invalid')
        if self.issuer_id is not None:_native_text(self.issuer_id,'issuer_id')
        object.__setattr__(self,'roles',roles);object.__setattr__(self,'metadata',SourceSnapshot(self.metadata))


@owned_record
@dataclass(frozen=True)
class MaterialNativeCall(ProvenanceIdentity):
    name: str
    arguments: Mapping
    result: object

    def __post_init__(self):
        _native_text(self.name,'native call name')
        if self.name not in PROFILE['native_modules']:raise ValueError('Unsupported material native call')
        object.__setattr__(self,'arguments',SourceSnapshot(self.arguments))
        object.__setattr__(self,'result',SourceSnapshot(self.result) if isinstance(self.result,Mapping) else deepcopy(self.result))


@owned_record
@dataclass(frozen=True)
class MaterialAssemblyFailure(ProvenanceIdentity):
    operation: str
    phase: str
    arguments: Mapping
    context: MaterialContext | None
    records: tuple[MaterialEvidenceRecord,...]
    native_calls: tuple[MaterialNativeCall,...]
    completed_subreviews: tuple[Mapping,...]
    acquired_sources: tuple[SourceRef,...]
    partial_result: Mapping
    nested_failure: object = None
    execution_state: str = 'incomplete'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in ('operation','phase','execution_state','engineering_approval'):_native_text(getattr(self,name),name)
        if self.operation not in PROFILE['plans']:raise ValueError('Material failure requires operation/phase')
        if self.execution_state!='incomplete' or self.engineering_approval!='not_evaluated':raise ValueError('Material assembly failure cannot establish completion')
        validate_binding(self.context,self.records,operation=self.operation,arguments=self.arguments)
        calls=tuple(self.native_calls)
        if any(not isinstance(row,MaterialNativeCall) for row in calls):raise ValueError('Material failure requires native call records')
        object.__setattr__(self,'native_calls',calls)
        refs=tuple(self.acquired_sources)
        if any(not isinstance(row,SourceRef) for row in refs):raise ValueError('Material failure requires positioned sources')
        if self.context is not None and any(dict(row.release)!=dict(self.context.source_release) for row in refs):raise ValueError('Material failure source release differs')
        object.__setattr__(self,'acquired_sources',refs)
        for name in ('arguments','partial_result'):object.__setattr__(self,name,SourceSnapshot(getattr(self,name)))
        for name in ('records','native_calls','acquired_sources'):object.__setattr__(self,name,tuple(getattr(self,name)))
        object.__setattr__(self,'completed_subreviews',tuple(SourceSnapshot(row) for row in self.completed_subreviews))


@dataclass(frozen=True)
class MaterialAssessment(ProvenanceIdentity):
    operation: str
    context: MaterialContext | None
    arguments: Mapping
    records: tuple[MaterialEvidenceRecord,...]
    native_calls: tuple[MaterialNativeCall,...]
    outputs: Mapping
    source_refs: tuple[SourceRef,...]
    source_manifest: tuple[Mapping,...]
    record_authority: str = 'not_authenticated'
    full_material_compliance: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in ('operation','record_authority','full_material_compliance','engineering_approval'):_native_text(getattr(self,name),name)
        if self.operation not in PROFILE['plans']:raise ValueError('Unknown material assessment operation')
        arguments=SourceSnapshot(self.arguments);records=tuple(self.records);calls=tuple(self.native_calls);refs=tuple(self.source_refs)
        validate_binding(self.context,records,operation=self.operation,arguments=arguments)
        if not calls or any(not isinstance(row,MaterialNativeCall) for row in calls):raise ValueError('Material assessment requires actual native calls')
        if not refs or any(not isinstance(row,SourceRef) for row in refs):raise ValueError('Material assessment requires positioned sources')
        if self.context is not None and any(dict(row.release)!=dict(self.context.source_release) for row in refs):raise ValueError('Material assessment source release differs')
        if self.record_authority!='not_authenticated' or self.full_material_compliance!='not_evaluated' or self.engineering_approval!='not_evaluated':raise ValueError('Material declarations cannot establish approval')
        object.__setattr__(self,'arguments',arguments);object.__setattr__(self,'outputs',SourceSnapshot(self.outputs))
        object.__setattr__(self,'records',records);object.__setattr__(self,'native_calls',calls);object.__setattr__(self,'source_refs',refs)
        object.__setattr__(self,'source_manifest',tuple(SourceSnapshot(row) for row in self.source_manifest))

    @property
    def supplied_roles(self):return tuple(role for role in MaterialEvidenceRole if any(role in row.roles for row in self.records))

    @property
    def pending(self):
        result=['material_record_authority_not_authenticated','all_atomic_material_requirements_not_evaluated','owner_adoption_and_qualification_not_authenticated']
        table = self.outputs.get('toughness_table_assessment')
        if isinstance(table, Mapping) and table.get('status') != 'met':
            result.append('material_toughness_table:' + str(table.get('status')))
        figure = self.outputs.get('figure_impact_assessment')
        if isinstance(figure, Mapping) and figure.get('status') not in ('met', 'not_applicable'):
            result.append('material_figure_note4:' + str(figure.get('status')))
        cautions = self.outputs.get('piping_temperature_cautions_assessment')
        if isinstance(cautions, Mapping) and cautions.get('status') not in ('met', 'not_applicable'):
            result.append('material_temperature_cautions:' + str(cautions.get('status')))
        if self.context is None:result.append('material_project_context_missing')
        result.extend('material_evidence_role_not_supplied:'+role.value for role in MaterialEvidenceRole if role not in self.supplied_roles)
        from .charpy_evidence import CharpyAssessment
        def visit(value,path):
            if isinstance(value,(MaterialAssessment,CharpyAssessment)):
                result.extend('subreview:'+path+':'+reason for reason in value.pending);return
            if isinstance(value,Mapping):
                for key,item in value.items():
                    if key not in _piping_reference('b3112.material_runtime:181:34'):visit(item,path+'/'+str(key))
            elif isinstance(value,(list,tuple)):
                for index,item in enumerate(value):visit(item,path+'/'+str(index))
        visit(self.outputs,'outputs')
        return tuple(dict.fromkeys(result))

    def coverage(self):
        return dict(scope='declared_material_wrapper_and_evidence_axes_not_atomic_code_obligations',
            operation=self.operation,input_sha256=argument_digest(self.operation,self.arguments),
            supplied_roles=tuple(role.value for role in self.supplied_roles),pending=self.pending,
            record_authority=self.record_authority,full_material_compliance=self.full_material_compliance,engineering_approval=self.engineering_approval)


def argument_digest(operation,arguments):return sha({'operation':operation,'arguments':arguments})


def call_frame(operation,args,inputs):
    if operation not in _WRAPPERS:
        from .snapshot import Snapshot
    function=_WRAPPERS[operation];values=dict(inputs);context=values.pop('material_context',None);records=values.pop('material_records',())
    bound=signature(function).bind(None,*args,**values);bound.apply_defaults()
    
    
    for name,parameter in signature(function).parameters.items():
        if parameter.kind is Parameter.VAR_KEYWORD:bound.arguments[name]={key:bound.arguments[name][key] for key in sorted(bound.arguments[name])}
    return SourceSnapshot({name:value for name,value in bound.arguments.items() if name!='self'}),context,records


def material_input_digest(operation,*,args=(),inputs=None):return argument_digest(operation,call_frame(operation,args,{} if inputs is None else inputs)[0])


def validate_binding(context,records=(),*,source_release=None,project_id=None,target_id=None,operation=None,arguments=None):
    if context is not None:
        if not isinstance(context,MaterialContext):raise ValueError('material_context requires MaterialContext')
        if source_release is not None and dict(context.source_release)!=dict(source_release):raise ValueError('Material context release differs')
        if project_id is not None and context.project_id!=project_id:raise ValueError('Material context project differs')
        if target_id is not None and context.target_id!=target_id:raise ValueError('Material context target differs')
    if not isinstance(records,(tuple,list)):raise ValueError('material_records requires an explicit inventory')
    seen=set()
    for row in records:
        if not isinstance(row,MaterialEvidenceRecord) or context is None or not row.context.same_provenance(context):raise ValueError('Material record context differs or is missing')
        if row.record_id in seen:raise ValueError('Duplicate material record ID')
        seen.add(row.record_id)
        if operation is not None and row.input_sha256!=argument_digest(operation,arguments):raise ValueError('Material record input binding is stale or foreign')


def request_binding(wrapper,inputs,*,project_id=None,target_id=None,source_release=None,resolved=False):
    if wrapper not in PROFILE['plans']:return
    from .api import ResultRef
    def visit(values):
        if not isinstance(values,Mapping):return
        context=values.get('material_context');records=values.get('material_records',())
        deferred=not resolved and (isinstance(context,ResultRef) or isinstance(records,ResultRef) or isinstance(records,(tuple,list)) and any(isinstance(row,ResultRef) for row in records))
        if not deferred:validate_binding(context,records,source_release=source_release,project_id=project_id,target_id=target_id)
        for name in ('note2_inputs','note3_inputs','note_5_evidence','stress_ratio_inputs'):
            value=values.get(name)
            if isinstance(value,Mapping):visit(value)
    visit(inputs)


_COMMON_RESULT_KEYS=_piping_reference('b3112.material_runtime:241:20')


def original_outputs(result):return {key:value for key,value in result.items() if key not in _COMMON_RESULT_KEYS}


def validate_stored_case(case,release,project_id):
    result=case.get('result')
    if case.get('wrapper')=='review_listed_material':
        from .gr21_material_pressure import validate_material_pressure_stored_result
        validate_material_pressure_stored_result(case)
        from .gr21_material_use import validate_material_use_stored_result
        validate_material_use_stored_result(case)
    from .gr21_serviceability import validate_serviceability_stored_result
    validate_serviceability_stored_result(case)
    from .gr21_stress_ratio import validate_stress_ratio_stored_result
    validate_stress_ratio_stored_result(case)
    from .gr21_stress_ratio import validate_reduced_temperature_stored_result
    validate_reduced_temperature_stored_result(case)
    from .gr21_stress_ratio import validate_low_temperature_stored_result
    validate_low_temperature_stored_result(case, release, project_id)
    from .gr21_weld_impact import validate_weld_impact_stored_result
    validate_weld_impact_stored_result(case)
    from .material_column_binding import validate_stored_case as validate_column_binding
    validate_column_binding(case,release,project_id)
    if not isinstance(result,Mapping) or not isinstance(result.get('material_assessment'),MaterialAssessment):return
    operation=case['wrapper'];arguments,context,records=call_frame(operation,case['args'],case['inputs'])
    validate_binding(context,records,source_release=release,project_id=project_id,operation=operation,arguments=arguments)
    rebuilt=MaterialAssessment(operation,context,arguments,tuple(records),tuple(result['native_calls']),original_outputs(result),tuple(result['source_refs']),tuple(result['material_source_manifest']))
    if rebuilt.provenance_sha256!=result['material_assessment'].provenance_sha256:raise ValueError('Stored material assessment differs from inputs, native calls, outputs or sources')
    if (sha(result['material_context'])!=sha(context) or sha(result['material_arguments'])!=sha(arguments)
            or sha(result['material_records'])!=sha(tuple(records)) or sha(result['material_evidence_coverage'])!=sha(rebuilt.coverage())):raise ValueError('Stored material invocation/coverage differs')
    from .material_sources import validate_result
    validate_result(operation,result,release)
    from .gr21_toughness_table import validate_stored_case as validate_toughness_table
    validate_toughness_table(case)


def _coverage(project_id,source_release,expected_reviews,assessments,reason=None):
    from .evaluation import CheckResult,Evaluation
    _native_text(project_id,'project_id');release=release_values(source_release)
    if not isinstance(expected_reviews,(tuple,list)) or not isinstance(assessments,(tuple,list)):raise ValueError('Material coverage requires explicit expected/actual inventories')
    expected=[]
    for row in expected_reviews:
        if not isinstance(row,(tuple,list)) or len(row)!=3:raise ValueError('Expected material review requires target/operation/revision')
        target,operation,revision=row
        for name,value in (('target_id',target),('operation',operation),('revision',revision)):_native_text(value,name)
        if operation not in PROFILE['plans']:raise ValueError('Unknown expected material wrapper')
        expected.append((target,operation,revision))
    if len(set(expected))!=len(expected):raise ValueError('Duplicate expected material review')
    if len({row[:2] for row in expected})!=len(expected):raise ValueError('Expected material target/operation requires a single current revision')
    actual={}
    for assessment in assessments:
        if not isinstance(assessment,MaterialAssessment) or assessment.context is None:raise ValueError('Material project coverage requires scoped assessments')
        context=assessment.context
        validate_binding(context,assessment.records,source_release=release,project_id=project_id)
        key=(context.target_id,assessment.operation,context.revision)
        if key in actual:raise ValueError('Duplicate actual material review')
        if any(target==key[0] and operation==key[1] and revision!=key[2] for target,operation,revision in expected):raise ValueError('Material review revision differs from expected inventory')
        actual[key]=assessment
    checks=tuple(CheckResult(target,operation+':'+revision,'met' if (target,operation,revision) in actual else 'needs_evidence',
        'Registered wrapper execution/source coverage only; native condition truth is retained separately',
        {'assessment_sha256':actual[(target,operation,revision)].provenance_sha256 if (target,operation,revision) in actual else None}) for target,operation,revision in expected)
    evaluation=Evaluation('declared_material_wrapper_execution_coverage',tuple(dict.fromkeys(row[0] for row in expected)),checks,reason)
    pending=['all_atomic_material_requirements_not_evaluated','material_record_authority_not_authenticated','full_material_compliance_not_evaluated']
    if evaluation.status not in ('met','not_applicable'):pending.append('expected_material_wrapper_coverage_incomplete')
    pending.extend('unused_material_assessment:'+':'.join(key) for key in actual if key not in expected)
    return tuple(expected),evaluation,tuple(pending)


@dataclass(frozen=True)
class MaterialProjectReview(ProvenanceIdentity):
    project_id: str
    source_release: Mapping
    expected_reviews: tuple[tuple[str,str,str],...]
    assessments: tuple[MaterialAssessment,...]
    coverage: object
    pending: tuple[str,...]
    not_applicable_reason: str | None = None
    full_material_compliance: str = 'not_evaluated'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        for name in ('full_material_compliance','engineering_approval'):_native_text(getattr(self,name),name)
        expected,coverage,pending=_coverage(self.project_id,self.source_release,self.expected_reviews,self.assessments,self.not_applicable_reason)
        if sha(coverage)!=sha(self.coverage) or tuple(self.pending)!=pending:raise ValueError('Material project coverage summary differs from its inventories')
        if self.full_material_compliance!='not_evaluated' or self.engineering_approval!='not_evaluated':raise ValueError('Wrapper coverage cannot approve a material/project')
        object.__setattr__(self,'source_release',SourceSnapshot(release_values(self.source_release)))
        object.__setattr__(self,'expected_reviews',expected);object.__setattr__(self,'assessments',tuple(self.assessments));object.__setattr__(self,'pending',pending)

    def as_dict(self):
        return dict(project_id=self.project_id,source_release=self.source_release,expected_reviews=self.expected_reviews,
            assessments=self.assessments,coverage=self.coverage.as_dict(),pending=self.pending,
            full_material_compliance=self.full_material_compliance,engineering_approval=self.engineering_approval)


def evaluate_material_coverage(project_id,source_release,expected_reviews,assessments,*,not_applicable_reason=None):
    expected,coverage,pending=_coverage(project_id,source_release,expected_reviews,assessments,not_applicable_reason)
    return MaterialProjectReview(project_id,source_release,expected,tuple(assessments),coverage,pending,not_applicable_reason)


def current_material():
    frame=_CURRENT.get()
    if frame is None:raise RuntimeError('Material assembly has no active wrapper frame')
    return frame


def material_review(function):
    operation=function.__name__;_WRAPPERS[operation]=function
    @wraps(function)
    def evaluate(self,*args,**kwargs):
        arguments,context,records=call_frame(operation,args,kwargs)
        parent=_CURRENT.get()
        if context is None and parent is not None:context=parent.context
        release=dict(edition=self.edition,document_sha256=self.sha256,catalog_sha256=self.verified_catalog_sha256,staging_sha256=self.verified_staging_sha256)
        validate_binding(context,records,source_release=release,operation=operation,arguments=arguments)
        values=dict(kwargs);values.pop('material_context',None);values.pop('material_records',None)
        from .material_sources import MaterialFrame
        frame=MaterialFrame(self,operation,arguments,context,records);token=_CURRENT.set(frame)
        try:
            result=function(self,*deepcopy(args),**deepcopy(values))
            return frame.finish(result)
        except Exception as error:
            previous=getattr(error,'b3112_material_failure',getattr(error,'failure',None))
            error.b3112_material_failure=frame.failure(previous)
            raise
        finally:_CURRENT.reset(token)
    parameters=list(signature(function).parameters.values());index=next((i for i,p in enumerate(parameters) if p.kind is Parameter.VAR_KEYWORD),len(parameters))
    parameters[index:index]=[Parameter('material_context',Parameter.KEYWORD_ONLY,default=None),Parameter('material_records',Parameter.KEYWORD_ONLY,default=())]
    evaluate.__signature__=signature(function).replace(parameters=parameters)
    return evaluate
