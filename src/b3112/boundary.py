"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from decimal import Decimal
from fractions import Fraction as F
from types import MappingProxyType
from .api import RuleRequest, ExecutionReport, _map_refs
from .application import EvalContext, ModuleResult, EvidenceInput, _native_pending
from .codec import native_codec
from .evidence_store import Evidence
from .exact import decimal_exact
from .provenance import SourceSnapshot, owned_record, provenance_sha256
from .report_store import prepare_execution
from .source_binding import SourceRef
VERSION = 'b3112.boundary/1'
UNIT_PROFILE = 'NIST-SP811-exact-definitions/1'
UNIT_SOURCES = _piping_reference('b3112.boundary:25:13')
_length = {'mm': F(_piping_reference_rc3('rc3:b3112.boundary:28:16'), _piping_reference_rc3('rc3:b3112.boundary:28:18')), 'm': F(_piping_reference_rc3('rc3:b3112.boundary:28:30')), 'in': F(_piping_reference_rc3('rc3:b3112.boundary:28:40'), _piping_reference_rc3('rc3:b3112.boundary:28:44')), 'ft': F(_piping_reference_rc3('rc3:b3112.boundary:28:57'), _piping_reference_rc3('rc3:b3112.boundary:28:61'))}
_lbf = F(_piping_reference_rc3('rc3:b3112.boundary:29:7'), _piping_reference_rc3('rc3:b3112.boundary:29:22') ** _piping_reference_rc3('rc3:b3112.boundary:29:26'))
_force = {'N': F(_piping_reference_rc3('rc3:b3112.boundary:30:14')), 'kN': F(_piping_reference_rc3('rc3:b3112.boundary:30:24')), 'lbf': _lbf, 'kip': _piping_reference_rc3('rc3:b3112.boundary:30:47') * _lbf}
_stress = {'Pa': F(_piping_reference_rc3('rc3:b3112.boundary:31:16')), 'kPa': F(_piping_reference_rc3('rc3:b3112.boundary:31:27')), 'MPa': F(_piping_reference_rc3('rc3:b3112.boundary:31:41') ** _piping_reference_rc3('rc3:b3112.boundary:31:45')), 'psi': _lbf / _length['in'] ** _piping_reference_rc3('rc3:b3112.boundary:32:35'), 'ksi': _piping_reference_rc3('rc3:b3112.boundary:32:43') * _lbf / _length['in'] ** _piping_reference_rc3('rc3:b3112.boundary:32:68')}
_units = {'length': _length, 'area': {u + '^2': v ** _piping_reference_rc3('rc3:b3112.boundary:34:39') for u, v in _length.items()}, 'section_modulus': {u + '^3': v ** _piping_reference_rc3('rc3:b3112.boundary:35:33') for u, v in _length.items()}, 'second_moment': {u + '^4': v ** _piping_reference_rc3('rc3:b3112.boundary:36:31') for u, v in _length.items()}, 'force': _force, 'moment': {f + '*' + l: v * w for f, v in _force.items() for l, w in _length.items()}, 'stress': _stress, 'pressure': _stress, 'duration': {'s': F(_piping_reference_rc3('rc3:b3112.boundary:39:22')), 'min': F(_piping_reference_rc3('rc3:b3112.boundary:39:33')), 'h': F(_piping_reference_rc3('rc3:b3112.boundary:39:43'))}, 'temperature': {'K': F(_piping_reference_rc3('rc3:b3112.boundary:40:25')), 'C': F(_piping_reference_rc3('rc3:b3112.boundary:40:34')), 'F': F(_piping_reference_rc3('rc3:b3112.boundary:40:43'), _piping_reference_rc3('rc3:b3112.boundary:40:45'))}, 'temperature_interval': {'K': F(_piping_reference_rc3('rc3:b3112.boundary:41:34')), 'C': F(_piping_reference_rc3('rc3:b3112.boundary:41:43')), 'F': F(_piping_reference_rc3('rc3:b3112.boundary:41:52'), _piping_reference_rc3('rc3:b3112.boundary:41:54'))}, 'thermal_expansion': {'1/K': F(_piping_reference_rc3('rc3:b3112.boundary:42:33')), '1/C': F(_piping_reference_rc3('rc3:b3112.boundary:42:44')), '1/F': F(_piping_reference_rc3('rc3:b3112.boundary:42:55'), _piping_reference_rc3('rc3:b3112.boundary:42:57'))}, 'dimensionless': {_piping_reference_rc3('rc3:b3112.boundary:43:21'): F(_piping_reference_rc3('rc3:b3112.boundary:43:27'))}, 'strain': {_piping_reference_rc3('rc3:b3112.boundary:43:41'): F(_piping_reference_rc3('rc3:b3112.boundary:43:47'))}, 'cycles': {'cycle': F(_piping_reference_rc3('rc3:b3112.boundary:43:71'))}}
UNITS = MappingProxyType({d: MappingProxyType(v) for d, v in _units.items()})
_temperature_offsets = {'K': F(_piping_reference_rc3('rc3:b3112.boundary:46:28')), 'C': F(_piping_reference_rc3('rc3:b3112.boundary:46:37'), _piping_reference_rc3('rc3:b3112.boundary:46:43')), 'F': F(_piping_reference_rc3('rc3:b3112.boundary:46:54'), _piping_reference_rc3('rc3:b3112.boundary:46:60'))}

def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(name + ' requires canonical native text')
    return value

def _version(value):
    if type(value) is not str or value != VERSION:
        raise ValueError('Unsupported boundary adapter version')

def _same(left, right):
    codec = native_codec()
    return codec.dumps(left) == codec.dumps(right)

def _owned_native(value):
    """Allowlisted native constructors, exact wire types, no catalog-driven imports."""
    codec = native_codec()
    return codec.loads(codec.dumps(value))

@dataclass(frozen=True)
class Quantity:
    value: F | Decimal
    unit: str
    dimension: str
    role: str
    basis: str | None = None
    adapter_version: str = VERSION

    def __post_init__(self):
        _version(self.adapter_version)
        _text(self.role, 'quantity role')
        if type(self.dimension) is not str or self.dimension not in UNITS:
            raise ValueError('Unsupported quantity dimension')
        if type(self.unit) is not str or self.unit not in UNITS[self.dimension]:
            raise ValueError('Quantity unit does not belong to its dimension')
        if type(self.value) not in (int, F, Decimal) or (isinstance(self.value, Decimal) and (not self.value.is_finite())):
            raise ValueError('Quantity requires a finite exact native number')
        value = F(self.value)
        if self.dimension == 'temperature' and value * UNITS[self.dimension][self.unit] + _temperature_offsets[self.unit] < 0:
            raise ValueError(_piping_reference_rc3('rc3:b3112.boundary:89:29'))
        if self.dimension in ('duration', 'cycles') and value < 0:
            raise ValueError('Duration/cycles cannot be negative')
        if self.dimension == 'cycles' and value.denominator != 1:
            raise ValueError('Cycles must be integral')
        if self.dimension == 'pressure':
            if type(self.basis) is not str or self.basis not in ('gauge', 'absolute', 'differential'):
                raise ValueError('Pressure requires a declared gauge/absolute/differential basis')
            if self.basis == 'absolute' and value < 0:
                raise ValueError('Absolute pressure cannot be negative')
        elif self.basis is not None:
            raise ValueError('Only pressure has a pressure basis')
        if type(self.value) is int:
            object.__setattr__(self, 'value', value)

    def to_core(self, *, unit, dimension, role, basis=None, numeric_type='Fraction'):
        if type(dimension) is not str or dimension != self.dimension or type(role) is not str or (role != self.role):
            raise ValueError('Quantity dimension/role differs from its consuming contract')
        if type(unit) is not str or unit not in UNITS[self.dimension]:
            raise ValueError('Invalid consuming unit')
        if type(basis) is not type(self.basis) or basis != self.basis:
            raise ValueError('Pressure basis conversion is not implicit')
        value = F(self.value) * UNITS[self.dimension][self.unit]
        if self.dimension == 'temperature':
            value += _temperature_offsets[self.unit] - _temperature_offsets[unit]
        value /= UNITS[self.dimension][unit]
        if type(numeric_type) is not str:
            raise ValueError('Declare the native numeric representation')
        if numeric_type == 'Fraction':
            return value
        if numeric_type == 'Decimal':
            return decimal_exact(value)
        if numeric_type == 'int' and value.denominator == 1:
            return value.numerator
        raise ValueError('Conversion is not exact in the requested native representation')

def _native_types():
    return {t.__module__ + '.' + t.__qualname__: t for t in native_codec().registered_types if is_dataclass(t)}

@owned_record
@dataclass(frozen=True)
class DTOInput:
    """Constructor fields for an allowlisted core DTO, before quantity adaptation."""
    qualified_type: str
    values: Mapping
    adapter_version: str = VERSION

    def __post_init__(self):
        _version(self.adapter_version)
        _text(self.qualified_type, 'native DTO type')
        if self.qualified_type.startswith(__name__ + '.'):
            raise ValueError('DTOInput must select a core DTO')
        target = _native_types().get(self.qualified_type)
        if target is None:
            raise ValueError(_piping_reference_rc3('rc3:b3112.boundary:131:43'))
        if not isinstance(self.values, Mapping) or any((type(k) is not str for k in self.values)):
            raise ValueError('DTOInput requires native named constructor fields')
        if set(self.values) - {f.name for f in fields(target) if f.init}:
            raise ValueError('Unknown core DTO constructor field')
        object.__setattr__(self, 'values', SourceSnapshot(self.values))

def _contracts(values, ctx):
    if not isinstance(values, Mapping):
        raise ValueError('Quantity contracts require a path mapping')
    result = {}
    for path, contract in values.items():
        if type(path) is not tuple or not path or path[0] not in ('inputs', 'args') or any((type(k) not in (str, int) or (type(k) is int and k < 0) or (type(k) is str and (not k)) for k in path)):
            raise ValueError('Quantity contract paths require explicit native tuples')
        if not isinstance(contract, Mapping) or set(contract) != {'unit', 'dimension', 'role', 'basis', 'numeric_type'}:
            raise ValueError('Quantity contract requires unit/dimension/role/basis/numeric_type')
        sample = Quantity(F(_piping_reference_rc3('rc3:b3112.boundary:148:26')), contract['unit'], contract['dimension'], contract['role'], contract['basis'])
        sample.to_core(**dict(contract))
        if ctx.unit_basis.get(contract['dimension']) != contract['unit']:
            raise ValueError('Quantity contract unit differs from the declared evaluation frame')
        result[path] = dict(contract)
    return result

def _consumer_contract(request, path, owner, field, contract):
    """Checked consumer meanings, never supplied/redefined by incoming data.

    The initial published quantity consumers are deliberately enumerated.
    An unlisted consumer retains its native API, but cannot silently strip a
    Quantity into a scalar using a caller-invented physical contract.
    """
    rule = None
    fixed_unit = None
    if owner == 'b3112.pl267_cyclic_stress.StressCycleBin':
        rule = {'stress_range': ('stress', 'range'), 'cycles': ('cycles', 'cycles')}.get(field)
    elif owner is None:
        operation = request.args[0] if request.args else request.inputs.get('operation')
        if request.wrapper == 'evaluate_pl_stress' and operation == 'pressure' and (path in (('inputs', 'hoop_stress'), ('args', _piping_reference_rc3('rc3:b3112.boundary:168:121')))):
            rule = ('stress', 'hoop')
        elif request.wrapper == 'evaluate_pl_stress' and operation == 'cyclic' or request.wrapper == 'review_ip_displacement_stress':
            if path in tuple((('inputs', name) for name in ('cold_allowable', 'hot_allowable', 'sustained_longitudinal_stress'))):
                rule = ('stress', path[-_piping_reference_rc3('rc3:b3112.boundary:172:37')])
        elif request.wrapper == 'weld_end_envelope_limits' and path == ('inputs', 'minimum_ordered_wall'):
            rule = ('length', 'wall')
            fixed_unit = request.inputs.get('unit')
    if rule is None:
        raise ValueError('Quantity consumer has no checked physical contract: ' + repr(path))
    if (contract['dimension'], contract['role']) != rule:
        raise ValueError('Quantity contract differs from the actual consumer dimension/role')
    if fixed_unit is not None and (type(fixed_unit) is not str or fixed_unit != contract['unit']):
        raise ValueError('Quantity output unit differs from the native consumer unit')
    if rule[0] == 'cycles' and contract['numeric_type'] != 'int':
        raise ValueError('Cycle count consumer requires native int')

def adapt_request(request, ctx, quantity_contracts):
    """Return native core request and exact conversions; never infer field roles."""
    if type(request) is not RuleRequest or type(ctx) is not EvalContext:
        raise ValueError('Supply native RuleRequest and EvalContext')
    contracts = _contracts(quantity_contracts, ctx)
    used = set()
    conversions = []
    active = set()
    natives = _native_types()

    def walk(value, path, depth=0, owner=None, field=None):
        if depth > 128:
            raise ValueError('Boundary input nesting exceeds128')
        if type(value) is Quantity:
            contract = contracts.get(path)
            if contract is None:
                raise ValueError('Quantity has no explicit consuming contract: ' + repr(path))
            _consumer_contract(request, path, owner, field, contract)
            core = value.to_core(**contract)
            used.add(path)
            conversions.append(dict(path=path, quantity=value, contract=contract, core_value=core, unit_profile=UNIT_PROFILE))
            return core
        if isinstance(value, (EvidenceInput,)):
            raise ValueError('Resolve evidence before quantity adaptation')
        structured = isinstance(value, (Mapping, list, tuple)) or (is_dataclass(value) and (not isinstance(value, type)))
        if not structured:
            return value
        if id(value) in active:
            raise ValueError('Cyclic boundary input')
        active.add(id(value))
        try:
            if type(value) is DTOInput:
                target = natives[value.qualified_type]
                return target(**{k: walk(v, (*path, k), depth + 1, value.qualified_type, k) for k, v in value.values.items()})
            if is_dataclass(value):
                if type(value) not in natives.values():
                    raise ValueError('Unregistered native DTO at boundary')
                qualified = type(value).__module__ + '.' + type(value).__qualname__
                return type(value)(**{f.name: walk(getattr(value, f.name), (*path, f.name), depth + 1, qualified, f.name) for f in fields(value)})
            if isinstance(value, Mapping):
                return {k: walk(v, (*path, k), depth + 1) for k, v in value.items()}
            items = [walk(v, (*path, i), depth + 1) for i, v in enumerate(value)]
            return tuple(items) if type(value) is tuple else items
        finally:
            active.remove(id(value))
    inputs = walk(request.inputs, ('inputs',))
    args = walk(request.args, ('args',))
    if used != set(contracts):
        raise ValueError('Unused quantity contract path')
    core = _owned_native(RuleRequest(request.clause_id, request.wrapper, inputs, args=args, table_label=request.table_label))
    return (core, tuple(conversions))

def _select(value, path):
    for key in path:
        if isinstance(value, Mapping):
            value = value[key]
        elif is_dataclass(value):
            value = getattr(value, key)
        else:
            raise ValueError('Evidence path requires declared mapping/DTO fields')
    return value

def _resolve(request, evidence):
    if type(request) is not RuleRequest:
        raise ValueError('Supply a native RuleRequest')
    used = set()

    def resolve(ref, path):
        if ref.evidence_id not in evidence:
            raise ValueError('EvidenceInput is outside the declared context evidence inventory')
        used.add(ref.evidence_id)
        try:
            return _select(evidence[ref.evidence_id].payload, ref.field)
        except (KeyError, AttributeError, TypeError) as error:
            raise ValueError(_piping_reference_rc3('rc3:b3112.boundary:235:77')) from error
    inputs = _map_refs(request.inputs, resolve, reference_type=EvidenceInput)
    args = _map_refs(request.args, resolve, reference_type=EvidenceInput)
    return (RuleRequest(request.clause_id, request.wrapper, inputs, args=args, table_label=request.table_label), used)

def _source_refs(value):
    found = []

    def visit(v):
        if type(v) is SourceRef:
            found.append(v)
        elif isinstance(v, Mapping):
            for x in v.values():
                visit(x)
        elif isinstance(v, (tuple, list)):
            for x in v:
                visit(x)
        elif is_dataclass(v):
            for f in fields(v):
                visit(getattr(v, f.name))
    visit(value)
    unique = {}
    for ref in found:
        unique.setdefault(provenance_sha256(ref), ref)
    return tuple(unique.values())

@owned_record
@dataclass(frozen=True)
class TraceStep:
    trace_id: str
    input_snapshot: Mapping
    core_request: RuleRequest
    result: ModuleResult
    execution_report: Mapping
    conversions: tuple[Mapping, ...]
    source_refs: tuple[SourceRef, ...] = ()
    adapter_version: str = VERSION
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        _text(self.trace_id, 'trace ID')
        _version(self.adapter_version)
        if type(self.engineering_approval) is not str or self.engineering_approval != 'not_evaluated':
            raise ValueError('A boundary trace cannot grant engineering approval')
        if type(self.result) is not ModuleResult or type(self.core_request) is not RuleRequest:
            raise ValueError('Trace requires native core request and module result')
        if type(self.conversions) is not tuple or type(self.source_refs) is not tuple or any((type(ref) is not SourceRef for ref in self.source_refs)):
            raise ValueError('Trace conversions/source references require typed tuple inventories')
        snapshot = self.input_snapshot
        if not isinstance(snapshot, Mapping) or set(snapshot) != {'request', 'quantity_contracts', 'evidence_inventory'}:
            raise ValueError('Incomplete trace input snapshot')
        if not isinstance(snapshot['evidence_inventory'], Mapping) or any((type(k) is not str or type(v) is not Evidence or k != v.evidence_id for k, v in snapshot['evidence_inventory'].items())):
            raise ValueError('Trace evidence inventory is invalid')
        resolved, used = _resolve(snapshot['request'], snapshot['evidence_inventory'])
        if used != set(snapshot['evidence_inventory']):
            raise ValueError('Unused trace evidence inventory')
        core, conversions = adapt_request(resolved, self.result.context, snapshot['quantity_contracts'])
        if not _same(core, self.core_request) or not _same(conversions, self.conversions):
            raise ValueError('Trace adaptation differs from owned inputs')
        report = dict(self.execution_report)
        if report.get('case_order') != [self.result.case_id] or not isinstance(report.get('results'), Mapping):
            raise ValueError('Trace execution case inventory differs')
        case = report['results'].get(self.result.case_id)
        expected = dict(self.result.case)
        expected.pop('evidence_sources', None)
        expected.pop('dependency_context_trace', None)
        if not _same(case, expected):
            raise ValueError('Trace result differs from its actual execution envelope')
        if case['wrapper'] != core.wrapper or case['clause_id'] != core.clause_id or case.get('table_label') != core.table_label or (not _same(case['args'], core.args)) or (not _same(case['inputs'], {**case.get('catalog_defaults', {}), **core.inputs})):
            raise ValueError(_piping_reference_rc3('rc3:b3112.boundary:289:29'))
        if not _same(tuple(self.source_refs), _source_refs(self.result.value)):
            raise ValueError('Trace source references differ from native output')
        prepare_execution(ExecutionReport(report), project_id=self.result.context.project_id, request_key=self.trace_id, expected_release=self.result.context.release, namespace='boundary', codec=native_codec())
        object.__setattr__(self, 'input_snapshot', SourceSnapshot(snapshot))
        object.__setattr__(self, 'execution_report', SourceSnapshot(report))

    @property
    def pending(self):
        return tuple(dict.fromkeys((*self.result.pending, *(['quantity_contracts_are_caller_declarations'] if self.conversions else []))))

def evaluate_boundary(application, module, request, *, ctx, case_id, quantity_contracts=None):
    _, evidence = application._context(ctx)
    resolved, used = _resolve(request, evidence)
    contracts = {} if quantity_contracts is None else quantity_contracts
    core, conversions = adapt_request(resolved, ctx, contracts)
    result, report = application.module(module).evaluate_with_report(core, ctx=ctx, case_id=case_id)
    bound = dict(report, project_id=ctx.project_id, request_key=case_id, namespace='boundary')
    snapshot = dict(request=request, quantity_contracts=contracts, evidence_inventory={k: evidence[k] for k in sorted(used)})
    return TraceStep(case_id, snapshot, core, result, bound, conversions, _source_refs(result.value))

def _live(application, trace):
    if type(trace) is not TraceStep:
        raise ValueError('Supply a native TraceStep')
    trace = _owned_native(trace)
    pending, evidence = application._context(trace.result.context)
    if not set((*pending, *_native_pending(trace.result.value))) <= set(trace.result.pending):
        raise ValueError('Trace omits current context/native pending')
    for key, expected in trace.input_snapshot['evidence_inventory'].items():
        if key not in evidence or not _same(evidence[key], expected):
            raise ValueError('Trace evidence source differs from the selected snapshot')
    return trace

def record_trace(application, trace, *, evidence_id):
    trace = _live(application, trace)
    if application.evidence_store is None:
        raise ValueError('Recording requires an injected EvidenceStore')
    return application.evidence_store.put(Evidence(evidence_id, 'boundary_trace', {'trace': trace, 'engineering_approval': 'not_evaluated'}), snapshot_id=trace.result.context.snapshot_id)

def load_trace(application, *, ctx, evidence_id):
    application._context(ctx)
    if application.evidence_store is None:
        raise ValueError('Loading requires an injected EvidenceStore')
    evidence = application.evidence_store.get(evidence_id, snapshot_id=ctx.snapshot_id)
    if evidence is None:
        return None
    if evidence.kind != 'boundary_trace' or evidence.payload.get('engineering_approval') != 'not_evaluated':
        raise ValueError('Not a boundary trace record')
    trace = _live(application, evidence.payload.get('trace'))
    if not _same(trace.result.context, ctx):
        raise ValueError('Stored trace context differs from the requested context')
    return trace
