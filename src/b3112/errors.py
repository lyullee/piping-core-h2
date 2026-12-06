"""Data-only error envelopes and opt-in outcome APIs; native exceptions stay native."""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass,field,replace
from traceback import extract_tb
from .provenance import SourceSnapshot

PHASE_CODES=_piping_reference('b3112.errors:7:12')


def _safe_context(value,depth=0):
    if depth>16:return {'unavailable':'context_depth_limit'}
    if value is None or type(value) in (str,bool,int):return value
    if isinstance(value,Mapping):
        return {key if isinstance(key,str) else f'nontext_key_{index}':_safe_context(item,depth+1)
                for index,(key,item) in enumerate(value.items())}
    if isinstance(value,(tuple,list)):return tuple(_safe_context(item,depth+1) for item in value)
    return {'unavailable_type':f'{type(value).__module__}.{type(value).__qualname__}'}


def _message(error):
    try:return str(error)
    except Exception:return f'Unprintable {type(error).__name__}'


@dataclass(frozen=True)
class NativeTableFailure:
    """Exact native lookup failure data, separate from phase-based envelope codes."""
    code: str
    reason: str
    table_label: str
    result_status: str
    inputs: Mapping = field(default_factory=dict)
    source: Mapping = field(default_factory=dict)
    bounds: Mapping = field(default_factory=dict)
    retryable: bool = False
    retry_policy: str = 'same_request_requires_changed_inputs_or_validated_source'

    def __post_init__(self):
        statuses=_piping_reference('b3112.errors:51:17')
        if type(self.code) is not str or type(self.result_status) is not str or self.code not in statuses or self.result_status!=statuses[self.code]:raise ValueError('Native table code/status mismatch')
        if any(type(value) is not str or not value for value in (self.reason,self.table_label)):raise ValueError('Native table reason/identity is required')
        if self.retryable is not False or type(self.retry_policy) is not str or self.retry_policy!='same_request_requires_changed_inputs_or_validated_source':raise ValueError('Table failures cannot request an automatic unchanged retry')
        for name in ('inputs','source','bounds'):object.__setattr__(self,name,SourceSnapshot(getattr(self,name)))


def _native_table_failure(error):
    from .pl371_pressure import PerformanceTableRangeError,PerformanceTableValueError,PerformanceTableSchemaError
    if isinstance(error,(PerformanceTableRangeError,PerformanceTableValueError,PerformanceTableSchemaError)):
        return NativeTableFailure(**dict(error.context))
    return None


@dataclass(frozen=True)
class ErrorEnvelope:
    code: str
    phase: str
    exception_type: str
    message: str
    case_id: str | None = None
    clause_id: str | None = None
    table_label: str | None = None
    wrapper: str | None = None
    notes: tuple[str,...] = ()
    cause_chain: tuple[Mapping,...] = ()
    traceback: tuple[Mapping,...] = ()
    context: Mapping = field(default_factory=dict)

    def __post_init__(self):
        if type(self.phase) is not str or type(self.code) is not str or self.phase not in PHASE_CODES or self.code!=PHASE_CODES[self.phase]:
            raise ValueError('Error code/phase do not match the supported error schema')
        for name in ('exception_type','message'):
            if type(getattr(self,name)) is not str:raise ValueError('Error type/message must be text')
        for name in ('case_id','clause_id','table_label','wrapper'):
            value=getattr(self,name)
            if value is not None and type(value) is not str:raise ValueError('Error identity must be text or None')
        notes=tuple(self.notes)
        if any(type(note) is not str for note in notes):raise ValueError('Error notes must be text')
        object.__setattr__(self,'notes',notes)
        for name in ('cause_chain','traceback'):
            object.__setattr__(self,name,tuple(SourceSnapshot(row) for row in getattr(self,name)))
        object.__setattr__(self,'context',SourceSnapshot(self.context))


@dataclass(frozen=True)
class OperationOutcome:
    succeeded: bool
    payload: Mapping
    error: ErrorEnvelope | None = None

    def __post_init__(self):
        if type(self.succeeded) is not bool:raise ValueError('Outcome succeeded requires bool')
        payload=SourceSnapshot(self.payload)
        if self.succeeded:
            if self.error is not None or set(payload)!={'value'}:raise ValueError('Successful outcome requires a value payload only')
        elif not isinstance(self.error,ErrorEnvelope) or payload:
            raise ValueError('Failed outcome requires an error and an empty payload')
        object.__setattr__(self,'payload',payload)

    @property
    def value(self):return self.payload.get('value')


def envelope(error,phase='calculation',*,state=None,context=None):
    joining=getattr(error,'b3112_joining_failure',None)
    if joining is not None:
        from .joining_sources import JoiningAssemblyFailure
        if not isinstance(joining,JoiningAssemblyFailure):joining=None
    material=getattr(error,'b3112_material_failure',None)
    if material is not None:
        from .material_runtime import MaterialAssemblyFailure
        if not isinstance(material,MaterialAssemblyFailure):material=None
    assembly=getattr(error,'b3112_case186_failure',None)
    if assembly is not None:
        from .case186_validation import Case186AssemblyFailure
        if not isinstance(assembly,Case186AssemblyFailure):assembly=None
    if isinstance(getattr(error,'b3112_error',None),ErrorEnvelope):
        previous=error.b3112_error
        extra={}
        if assembly is not None:extra['case186_assembly_failure']=assembly
        if material is not None:extra['material_assembly_failure']=material
        if joining is not None:extra['joining_assembly_failure']=joining
        return previous if not extra else replace(previous,context={**dict(previous.context),**extra})
    state={} if state is None else state
    phase=state.get('phase',phase)
    metadata=_safe_context(dict(context or {}))
    if assembly is not None:metadata['case186_assembly_failure']=assembly
    if material is not None:metadata['material_assembly_failure']=material
    if joining is not None:metadata['joining_assembly_failure']=joining
    provider_id=getattr(error,'b3112_provider_id',None)
    if provider_id is not None:phase='provider';metadata['provider_id']=provider_id
    native_context=getattr(error,'context',None)
    if isinstance(native_context,Mapping):metadata['native_context']=_safe_context(native_context)
    native_table=_native_table_failure(error)
    if native_table is not None:metadata['native_table_failure']=native_table
    from .source_binding import SourceBindingError
    if isinstance(error,SourceBindingError):
        phase='source_binding';metadata['source_binding_failure']=error.failure
    causes=[];seen={id(error)};current=error
    for _ in range(16):
        cause=current.__cause__ or (None if current.__suppress_context__ else current.__context__)
        if cause is None or id(cause) in seen:break
        seen.add(id(cause));row=dict(type=f'{type(cause).__module__}.{type(cause).__qualname__}',message=_message(cause))
        native_cause=_native_table_failure(cause)
        if native_cause is not None:row['native_table_failure']=native_cause
        causes.append(row)
        current=cause
    def identity(name):
        value=state.get(name,metadata.get(name))
        return value if type(value) is str else None
    return ErrorEnvelope(PHASE_CODES[phase],phase,f'{type(error).__module__}.{type(error).__qualname__}',_message(error),
                         **{name:identity(name) for name in ('case_id','clause_id','table_label','wrapper')},
                         notes=tuple(note for note in getattr(error,'__notes__',()) if type(note) is str),cause_chain=tuple(causes),
                         traceback=tuple(dict(file=frame.filename,line=frame.lineno,function=frame.name) for frame in extract_tb(error.__traceback__)),
                         context=metadata)


def annotate(error,*,state=None,phase='calculation',context=None):
    try:value=envelope(error,phase,state=state,context=context)
    except Exception as capture_error:
        fallback=state.get('phase',phase) if isinstance(state,Mapping) else phase
        if type(fallback) is not str or fallback not in PHASE_CODES:fallback='calculation'
        value=ErrorEnvelope(PHASE_CODES[fallback],fallback,type(error).__name__,_message(error),
                            context={'envelope_capture_failed':type(capture_error).__name__},
                            traceback=tuple(dict(file=frame.filename,line=frame.lineno,function=frame.name)
                                            for frame in extract_tb(error.__traceback__)))
    try:error.b3112_error=value
    except (AttributeError,TypeError):pass
    return value


def capture_operation(phase,operation,/,*args,context=None,**kwargs):
    """Run an explicitly supplied local callable; do not catch process control signals."""
    if type(phase) is not str or phase not in PHASE_CODES:raise ValueError('Unknown operation phase')
    try:value=operation(*args,**kwargs)
    except Exception as error:return OperationOutcome(False,{},annotate(error,phase=phase,context=context))
    try:return OperationOutcome(True,{'value':value})
    except Exception as error:return OperationOutcome(False,{},annotate(error,phase='result_snapshot',context=context))


def try_run_rules(*args,**kwargs):
    from .api import run_rules
    return capture_operation('input_validation',run_rules,*args,**kwargs)


def try_run_project(*args,**kwargs):
    from .api import run_project
    return capture_operation('input_validation',run_project,*args,**kwargs)


def try_report_json(*args,**kwargs):
    from .api import report_json
    return capture_operation('serialization',report_json,*args,**kwargs)


def try_record_report(*args,**kwargs):
    from .api import record_report
    return capture_operation('report_storage',record_report,*args,**kwargs)


def try_load_report(*args,**kwargs):
    from .api import load_report
    return capture_operation('report_read',load_report,*args,**kwargs)
