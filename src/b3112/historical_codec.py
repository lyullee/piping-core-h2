"""Read historical data without importing stored names or rerunning constructors.

Typed primitives survive. Domain DTO/Enum symbols remain historical records.
Legacy JSON's erased types, original v1 mapping order, authority and omitted
fields cannot be reconstructed by guessing.
"""

from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass,field,fields,is_dataclass
from datetime import date,datetime
from decimal import Decimal
from fractions import Fraction
import base64,hashlib,json,math
from .provenance import SourceSnapshot

def sha(value):return hashlib.sha256(value).hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def _require_sha256(value,name):
    if type(value) is not str or len(value)!=64 or any(char not in '0123456789abcdef' for char in value):
        raise ValueError(name+' requires a native lowercase SHA-256')

def strict_json(text):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError(f'Duplicate JSON key: {key}')
            result[key]=value
        return result
    def constant(value):raise ValueError(f'Invalid JSON number: {value}')
    try:return json.loads(text,object_pairs_hook=pairs,parse_constant=constant)
    except RecursionError as error:raise ValueError('Historical JSON is excessively nested') from error

@dataclass(frozen=True)
class HistoricalDataclass:
    type_name: str
    fields: Mapping
    source_node_sha256: str
    def __post_init__(self):
        if type(self.type_name) is not str or not self.type_name:raise ValueError('Historical type name is required')
        _require_sha256(self.source_node_sha256,'Historical node identity')
        if not isinstance(self.fields,Mapping) or any(type(key) is not str for key in self.fields):raise ValueError('Historical field names require native text')
        object.__setattr__(self,'fields',SourceSnapshot(self.fields))
    def __hash__(self):return hash((self.type_name,self.source_node_sha256))

@dataclass(frozen=True)
class HistoricalEnum:
    type_name: str
    payload: Mapping
    source_node_sha256: str
    def __post_init__(self):
        if type(self.type_name) is not str or not self.type_name or not isinstance(self.payload,Mapping) or any(type(key) is not str for key in self.payload) or set(self.payload)!={'value'}:raise ValueError('Invalid historical Enum')
        _require_sha256(self.source_node_sha256,'Historical node identity')
        object.__setattr__(self,'payload',SourceSnapshot(self.payload))
    @property
    def value(self):return self.payload['value']
    def __hash__(self):return hash((self.type_name,self.source_node_sha256))

@dataclass(frozen=True)
class HistoricalDocument:
    source_sha256: str
    raw_base64: str
    source_format: str
    payload: Mapping
    source_claims: Mapping = field(default_factory=dict)
    schema_differences: tuple[Mapping,...] = ()
    limitations: tuple[str,...] = ()
    decoder_policy: Mapping = field(default_factory=dict)
    migration_schema: int = 1
    execution_eligibility: str = 'historical_only'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.migration_schema) is not int or self.migration_schema!=1 or type(self.execution_eligibility) is not str or type(self.engineering_approval) is not str or self.execution_eligibility!='historical_only' or self.engineering_approval!='not_evaluated':raise ValueError('Historical data cannot be promoted to a completed execution/approval')
        if type(self.source_format) is not str or self.source_format not in ('legacy-json','typed-v1','typed-v2','quarantined'):raise ValueError('Unknown historical format')
        _require_sha256(self.source_sha256,'Historical source identity')
        if type(self.raw_base64) is not str:raise ValueError('Original historical base64 requires native text')
        try:raw=base64.b64decode(self.raw_base64,validate=True)
        except (ValueError,TypeError) as error:raise ValueError('Invalid original historical bytes') from error
        if sha(raw)!=self.source_sha256:raise ValueError('Historical source checksum mismatch')
        if not isinstance(self.payload,Mapping) or any(type(key) is not str for key in self.payload) or set(self.payload)!={'value'}:raise ValueError('Historical payload requires a value container')
        for name in ('payload','source_claims','decoder_policy'):object.__setattr__(self,name,SourceSnapshot(getattr(self,name)))
        object.__setattr__(self,'schema_differences',tuple(SourceSnapshot(row) for row in self.schema_differences))
        if isinstance(self.limitations,(str,bytes)):raise ValueError('Historical limitations require an inventory')
        limitations=tuple(self.limitations)
        if any(type(value) is not str for value in limitations):raise ValueError('Historical limitations require native text')
        object.__setattr__(self,'limitations',limitations)
    @property
    def value(self):return self.payload['value']
    def original_bytes(self):return base64.b64decode(self.raw_base64,validate=True)

def decode_historical(payload,*,source_claims=None,expected_sha256=None,max_bytes=64*1024*1024,max_depth=128,
                      source_format='auto',quarantine_invalid=False):
    raw=payload.encode('utf8') if isinstance(payload,str) else payload
    if not isinstance(raw,bytes) or type(max_bytes) is not int or not 0<len(raw)<=max_bytes:raise ValueError('Historical payload size/type is outside the supported range')
    if type(max_depth) is not int or max_depth<1 or type(quarantine_invalid) is not bool:raise ValueError('Invalid historical decoder options')
    if expected_sha256 is not None:
        _require_sha256(expected_sha256,'Expected historical identity')
        if sha(raw)!=expected_sha256:raise ValueError('Historical source checksum differs from the expected SHA-256')
    if type(source_format) is not str or source_format not in ('auto','legacy-json','typed'):raise ValueError('Unknown requested historical format')
    claims={} if source_claims is None else source_claims
    differences=[];limitations=['historical_domain_semantics_not_revalidated','source_authority_not_authenticated','no_execution_or_approval_promoted']
    try:
        envelope=strict_json(raw.decode('utf-8-sig'))
        typed=source_format=='typed' or source_format=='auto' and isinstance(envelope,dict) and str(envelope.get('codec','')).startswith('b3112.')
        if typed:
            if not isinstance(envelope,dict) or set(envelope)!={'codec','version','payload'} or envelope['codec']!='b3112.typed' or type(envelope['version']) is not int or envelope['version'] not in _piping_reference('b3112.historical_codec:107:199'):raise ValueError('Unsupported historical typed codec/version')
            version=envelope['version'];format_name=f'typed-v{version}'
            if version==1:limitations.append('original_mapping_order_before_v1_sort_is_unrecoverable')
            
            
            from .codec import native_codec
            current={f'{cls.__module__}:{cls.__qualname__}':cls for cls in native_codec().registered_types}
            def decode(node,depth):
                if depth>max_depth:raise ValueError('Historical typed nesting is excessive')
                if node is None or type(node) in (str,int,bool):return node
                if type(node) is float and math.isfinite(node):return node
                if not isinstance(node,dict):raise ValueError('Expected a historical tagged value')
                kind=node.get('type')
                def shape(*names):
                    if set(node)!={'type',*names}:raise ValueError(f'Invalid historical {kind} shape')
                def sub(value):return decode(value,depth+1)
                if kind in ('mapping','list','tuple'):
                    shape('items')
                    if not isinstance(node['items'],list):raise ValueError('Historical items must be a list')
                    if kind!='mapping':
                        values=[sub(value) for value in node['items']];return tuple(values) if kind=='tuple' else values
                    result={}
                    for pair in node['items']:
                        if not isinstance(pair,list) or len(pair)!=2:raise ValueError('Invalid historical mapping entry')
                        key,value=map(sub,pair)
                        try:
                            if key in result:raise ValueError('Duplicate historical mapping key')
                            result[key]=value
                        except TypeError as error:raise ValueError('Unhashable historical mapping key') from error
                    return result
                if kind in ('decimal','date','datetime'):
                    shape('value')
                    if not isinstance(node['value'],str):raise ValueError('Historical primitive requires text')
                    value=Decimal(node['value']) if kind=='decimal' else (date if kind=='date' else datetime).fromisoformat(node['value'])
                    if kind=='decimal' and not value.is_finite():raise ValueError('Nonfinite historical Decimal')
                    return value
                if kind=='fraction':
                    shape('numerator','denominator')
                    if type(node['numerator']) is not int or type(node['denominator']) is not int or node['denominator']<=0:raise ValueError('Invalid historical fraction')
                    return Fraction(node['numerator'],node['denominator'])
                if kind in ('dataclass','enum'):
                    shape('name','fields' if kind=='dataclass' else 'value')
                    name=node['name']
                    if not isinstance(name,str) or not name:raise ValueError('Historical type name must be text')
                    digest=sha(canonical(node).encode('utf8'));cls=current.get(name)
                    if kind=='enum':
                        if cls is None:differences.append(dict(type_name=name,status='unknown_historical_enum'))
                        return HistoricalEnum(name,{'value':sub(node['value'])},digest)
                    if not isinstance(node['fields'],dict):raise ValueError('Historical DTO fields must be a mapping')
                    declared=set(node['fields']);expected={item.name for item in fields(cls)} if cls is not None and is_dataclass(cls) else None
                    if expected is None or declared!=expected:
                        differences.append(dict(type_name=name,status='unknown_historical_dto' if expected is None else 'field_set_changed',
                            historical_fields=sorted(declared),current_fields=sorted(expected) if expected is not None else None))
                    return HistoricalDataclass(name,{key:sub(value) for key,value in node['fields'].items()},digest)
                raise ValueError(f'Unknown historical tag: {kind!r}')
            value=decode(envelope['payload'],0)
        else:
            format_name='legacy-json';value=envelope
            limitations+=['erased_decimal_fraction_date_enum_dto_types_are_not_inferred','original_mapping_order_may_have_been_sorted_by_legacy_writer']
            def depth_check(value,depth=0):
                if depth>max_depth:raise ValueError('Historical JSON nesting is excessive')
                if isinstance(value,dict):
                    for item in value.values():depth_check(item,depth+1)
                elif isinstance(value,list):
                    for item in value:depth_check(item,depth+1)
                elif type(value) is float and not math.isfinite(value):raise ValueError('Nonfinite historical JSON number')
            depth_check(value)
    except (ValueError,TypeError,UnicodeError,RecursionError) as error:
        if not quarantine_invalid:raise
        value=None;format_name='quarantined';differences=[dict(status='decode_failed',error_type=type(error).__name__,detail=str(error))]
        limitations+=['quarantined_original_bytes_not_decoded']
    policy=dict(decoder='b3112.history/1',max_bytes=max_bytes,max_depth=max_depth,source_format=source_format,quarantine_invalid=quarantine_invalid)
    return HistoricalDocument(sha(raw),base64.b64encode(raw).decode('ascii'),format_name,{'value':value},claims,tuple(differences),tuple(limitations),policy)

def verify_historical_view(document):
    if not isinstance(document,HistoricalDocument):raise ValueError('Expected HistoricalDocument')
    policy=dict(document.decoder_policy)
    if policy.pop('decoder',None)!='b3112.history/1' or set(policy)!={'max_bytes','max_depth','source_format','quarantine_invalid'}:
        raise ValueError('Unknown historical decoder policy')
    derived=decode_historical(document.original_bytes(),source_claims=document.source_claims,**policy)
    from .codec import native_codec
    codec=native_codec()
    
    
    
    if derived.source_format!=document.source_format or derived.limitations!=document.limitations or codec.dumps(derived.payload)!=codec.dumps(document.payload):
        raise ValueError('Historical decoded view does not match its original bytes/policy')
    return document

def project_current(document,*,expected_source_sha256,codec=None):
    """Explicit schema projection only; never execute a report or fill new fields."""
    _require_sha256(expected_source_sha256,'Expected projection identity')
    if not isinstance(document,HistoricalDocument) or document.source_sha256!=expected_source_sha256:raise ValueError('Projection requires the exact historical source digest')
    verify_historical_view(document)
    if document.source_format not in ('typed-v1','typed-v2'):raise ValueError('Untyped/quarantined history has no lossless current type projection')
    from .codec import native_codec,TypedCodec
    codec=native_codec() if codec is None else codec
    if not isinstance(codec,TypedCodec):raise ValueError('Projection requires an explicit TypedCodec registry')
    envelope=strict_json(document.original_bytes().decode('utf-8-sig'));envelope['version']=codec.version
    value=codec.loads(canonical(envelope))
    return SourceSnapshot(dict(value=value,source_sha256=document.source_sha256,projection='current_schema_only',
        execution_eligibility='requires_new_request_and_current_release_validation',engineering_approval='not_evaluated'))
