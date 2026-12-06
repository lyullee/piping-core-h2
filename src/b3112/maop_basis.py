"""Declared section/release/unit identity for MAOP calculations, not authority."""
from collections.abc import Mapping
from dataclasses import dataclass,field
from fractions import Fraction
from enum import Enum
import re
from .pl231_reinforcement import _dimension
from .provenance import SourceSnapshot,provenance_sha256
from .report_store import validate_release,valid_key as _store_key

UNITS=frozenset(('Pa','kPa','MPa','bar','psi','ksi'))
ROLES=frozenset(('fallback_design_pressure','code_maop_limit','deadline_maop','current_maop'))


def valid_key(value,name):
    if type(value) is not str:raise ValueError(name+' requires native text')
    _store_key(value,name)

def release_values(values):
    if isinstance(values,Mapping):
        if any(type(key) is not str for key in values):raise ValueError('MAOP release keys require native text')
        if any(value is not None and type(value) is not str for value in values.values()):raise ValueError('MAOP release values require native text or optional None')
    result=validate_release(values);result.setdefault('staging_sha256',None);return result

def record_references(values):
    result=[]
    for value in values:
        if not isinstance(value,Mapping):raise ValueError('Pressure record reference must be a mapping')
        valid_key(value.get('uri'),'record uri')
        if type(value.get('sha256')) is not str or re.fullmatch('[0-9a-f]{64}',value['sha256']) is None:raise ValueError('Pressure record reference requires a declared SHA256')
        result.append(SourceSnapshot(value))
    return tuple(result)

@dataclass(frozen=True)
class MaopContext:
    project_id: str
    section_id: str
    design_revision: str
    pressure_unit: str
    stress_unit: str
    pressure_basis: str
    source_release: Mapping
    material_reference: Mapping = field(default_factory=dict)
    geometry_reference: Mapping = field(default_factory=dict)

    def __post_init__(self):
        for name in ('project_id','section_id','design_revision'):valid_key(getattr(self,name),name)
        if type(self.pressure_unit) is not str or type(self.stress_unit) is not str or self.pressure_unit not in UNITS or self.stress_unit not in UNITS:raise ValueError('Declare supported common pressure/stress units')
        if type(self.pressure_basis) is not str or self.pressure_basis not in ('gauge','absolute'):raise ValueError('Declare a gauge or absolute pressure basis')
        object.__setattr__(self,'source_release',SourceSnapshot(release_values(self.source_release)))
        for name in ('material_reference','geometry_reference'):object.__setattr__(self,name,SourceSnapshot(getattr(self,name)))

    @property
    def binding_sha256(self):return provenance_sha256(self)

@dataclass(frozen=True)
class MaopPressure:
    value: Fraction
    role: str
    context: MaopContext
    record_refs: tuple[Mapping,...] = ()

    def __post_init__(self):
        if type(self.role) is not str or self.role not in ROLES or not isinstance(self.context,MaopContext):raise ValueError('Expected a named MAOP pressure and context')
        if isinstance(self.value,Enum):raise ValueError('MAOP pressure requires a native exact number')
        object.__setattr__(self,'value',_dimension(self.value,self.role))
        object.__setattr__(self,'record_refs',record_references(self.record_refs))

def source_release(source):
    values=dict(edition=getattr(source,'edition',None),document_sha256=getattr(source,'sha256',None),
        catalog_sha256=getattr(source,'verified_catalog_sha256',None),staging_sha256=getattr(source,'verified_staging_sha256',None))
    if any(values[key] is None for key in ('edition','document_sha256','catalog_sha256')):return {}
    return release_values(values)

def require_context(value,expected,name):
    if not isinstance(value,MaopContext) or value.binding_sha256!=expected.binding_sha256:
        raise ValueError(f'{name} has a different or missing MAOP section/revision/unit/release basis')

def validate_context_source(context,source):
    if not isinstance(context,MaopContext):raise ValueError('context must be MaopContext')
    if dict(context.source_release)!=source_release(source):raise ValueError('MAOP context release conflicts with the selected source snapshot')
    if context.pressure_basis!='gauge':raise ValueError('The native location-change pressure calculation requires a gauge pressure basis; no absolute datum conversion is supplied')

def validate_call_scope(context,*,project_id=None,section_id=None,release=None,unit_basis=None):
    if not isinstance(context,MaopContext):return
    if project_id is not None:valid_key(project_id,'execution project_id')
    if section_id is not None:valid_key(section_id,'evaluation section_id')
    if project_id is not None and context.project_id!=project_id:raise ValueError('MAOP context belongs to another execution project')
    if section_id is not None and context.section_id!=section_id:raise ValueError('MAOP context belongs to another evaluation target')
    if release is not None and dict(context.source_release)!=release_values(release):raise ValueError('MAOP context release differs from evaluation release')
    if unit_basis is not None:
        if not isinstance(unit_basis,Mapping) or any(type(key) is not str for key in unit_basis):raise ValueError('MAOP unit basis requires native dimension keys')
        for key,value in (('pressure',context.pressure_unit),('stress',context.stress_unit),('pressure_basis',context.pressure_basis)):
            supplied=unit_basis.get(key)
            if supplied is not None and (type(supplied) is not str or supplied!=value):raise ValueError('MAOP context unit/basis differs from evaluation units')
