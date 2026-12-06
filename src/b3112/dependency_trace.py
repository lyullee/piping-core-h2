"""Observed native input consumption, distinct from engineering qualification.

Every leaf retains its native type/value fingerprint and source path. Explicit
unit fields and the caller's context are recorded as declarations; this layer
does not infer units, convert values, authenticate records or replace the
existing model-specific unit checks. Opaque legacy values stay unqualified.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from inspect import signature, Parameter
import hashlib
import json
from .codec import native_codec
from .provenance import SourceSnapshot, provenance_sha256
from .dependency_catalog import DEPENDENCIES, dependency_ids, public_dependency_wrappers
from .repositories import normalized_release
VERSION = 'b3112.dependency-consumption/1'
CONTEXT_VERSION = 'b3112.dependency-context/1'
UNIT_FIELDS = frozenset(_piping_reference('b3112.dependency_trace:26:22'))
UNIT_MAP_FIELDS = frozenset(('unit_basis', 'units'))

def _text(value, name):
    if type(value) is not str or not value.strip():
        raise ValueError(name + ' requires native text')
    return value

def _release(value):
    keys = ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')
    if isinstance(value, Mapping) and value.get('catalog_sha256') is None:
        if set(value) - set(keys) or not {'edition', 'document_sha256', 'catalog_sha256'} <= set(value):
            raise ValueError('Invalid observed source identity fields')
        _text(value['edition'], 'observed source edition')
        for key in ('document_sha256', 'staging_sha256'):
            digest = value.get(key)
            if key == 'staging_sha256' and digest is None:
                continue
            if type(digest) is not str or len(digest) != 64 or set(digest) - set('0123456789abcdef'):
                raise ValueError('Invalid observed source SHA-256: ' + key)
        return {k: value.get(k) for k in keys}
    value = normalized_release(value)
    return {k: value[k] for k in keys}

def _digest(value, codec=None):
    try:
        return hashlib.sha256((native_codec() if codec is None else codec).dumps(value).encode('utf8')).hexdigest()
    except TypeError:
        return None

def _observed_release(value):
    """Preserve a raw protocol's textual identity without admitting it to storage."""
    try:
        return (_release(value), False)
    except ValueError:
        keys = ('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256')
        if not isinstance(value, Mapping) or set(value) - set(keys) or (not {'edition', 'document_sha256', 'catalog_sha256'} <= set(value)):
            raise ValueError('Invalid observed source identity fields')
        for key in keys:
            if key in ('catalog_sha256', 'staging_sha256') and value.get(key) is None:
                continue
            _text(value.get(key), 'observed source ' + key)
        return ({key: value.get(key) for key in keys}, True)

def _same(left, right, codec=None):
    codec = native_codec() if codec is None else codec
    return codec.dumps(left) == codec.dumps(right)

def _json_digest(value):
    from .api import _report_value
    try:
        raw = json.dumps(value, default=_report_value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))
        return hashlib.sha256(raw.encode('utf8')).hexdigest()
    except TypeError:
        return None

def _body(case):
    return dict(wrapper=case['wrapper'], clause_id=case.get('clause_id'), table_label=case.get('table_label'), args=case.get('args', ()), inputs=case.get('inputs', {}), catalog_defaults=case.get('catalog_defaults', {}), input_sources=case.get('input_sources', {}), arg_sources=case.get('arg_sources', {}))

def _key(path):
    return '/'.join((str(k).replace('~', '~0').replace('/', '~1') for k in path))

def _nearest(mapping, path):
    """Use the same escaped target keys as existing ResultRef/EvidenceInput."""
    key = _key(path)
    candidates = [(k, v) for k, v in mapping.items() if type(k) is str and (key == k or key.startswith(k + '/'))]
    return max(candidates, key=lambda item: len(item[0])) if candidates else None

def _leaves(value, path=(), owner=None, active=None, depth=0):
    if depth > 128:
        raise ValueError('Dependency input nesting exceeds128')
    active = set() if active is None else active
    scalar = value is None or isinstance(value, (str, int, float, Decimal, Fraction, Enum, date, datetime))
    if scalar:
        yield (path, value, owner)
        return
    if isinstance(value, Mapping) or isinstance(value, (tuple, list)) or (is_dataclass(value) and (not isinstance(value, type))):
        if isinstance(value, (Mapping, tuple, list)) and (not value):
            yield (path, value, owner)
            return
        identifier = id(value)
        if identifier in active:
            raise ValueError('Cyclic dependency input')
        active.add(identifier)
        try:
            if is_dataclass(value):
                qualified = type(value).__module__ + '.' + type(value).__qualname__
                for field in fields(value):
                    yield from _leaves(getattr(value, field.name), (*path, field.name), (qualified, field.name), active, depth + 1)
            elif isinstance(value, Mapping):
                for key, item in value.items():
                    yield from _leaves(item, (*path, key), owner, active, depth + 1)
            else:
                for index, item in enumerate(value):
                    yield from _leaves(item, (*path, index), owner, active, depth + 1)
        finally:
            active.remove(identifier)
    else:
        yield (path, value, owner)

def _kind(value):
    if value is None:
        return 'not_supplied'
    if type(value) is bool:
        return 'assertion'
    if isinstance(value, Enum):
        return 'selector'
    if type(value) in (int, float, Decimal, Fraction):
        return 'numeric'
    if type(value) is str:
        return 'text'
    if isinstance(value, (date, datetime)):
        return 'date'
    if isinstance(value, Mapping) and (not value):
        return 'empty_mapping'
    if isinstance(value, (tuple, list)) and (not value):
        return 'empty_sequence'
    return 'opaque_legacy_value'

def _defaults(case):
    from .snapshot import Snapshot
    wrapper = case['wrapper']
    target = getattr(Snapshot, wrapper, None)
    if target is None:
        return {}
    bound = signature(target).bind(None, *case.get('args', ()), **case.get('inputs', {}))
    provided = set(bound.arguments)
    bound.apply_defaults()
    return {k: v for k, v in bound.arguments.items() if k not in provided and k != 'self' and (signature(target).parameters[k].kind not in (Parameter.VAR_POSITIONAL, Parameter.VAR_KEYWORD))}

def _unit_fields(inputs, args, defaults):
    result = []
    for path, value, _ in _leaves(dict(inputs=inputs, args=args, defaults=defaults)):
        if path[-1] in UNIT_FIELDS and isinstance(value, (str, Enum)):
            result.append(dict(path=path, value=value))

    def maps(value, path=(), active=None):
        active = set() if active is None else active
        if not isinstance(value, (Mapping, list, tuple)) and (not is_dataclass(value)):
            return
        if id(value) in active:
            raise ValueError('Cyclic unit declarations')
        active.add(id(value))
        try:
            items = ((f.name, getattr(value, f.name)) for f in fields(value)) if is_dataclass(value) else value.items() if isinstance(value, Mapping) else enumerate(value)
            for key, item in items:
                if key in UNIT_MAP_FIELDS and isinstance(item, Mapping):
                    result.append(dict(path=(*path, key), value=item))
                maps(item, (*path, key), active)
        finally:
            active.remove(id(value))
    maps(dict(inputs=inputs, args=args, defaults=defaults))
    return tuple(result)

def build_case_trace(case, release, *, project_id=None):
    """Observe a completed actual case without altering its native result."""
    _text(case.get('wrapper'), 'wrapper')
    args = case.get('args', ())
    inputs = case.get('inputs', {})
    if not isinstance(args, tuple) or not isinstance(inputs, Mapping):
        raise ValueError('Dependency case requires native args/inputs')
    defaults = _defaults(case)
    entries = []
    codec = native_codec()
    for path, value, owner in _leaves(dict(inputs=inputs, args=args, defaults=defaults)):
        reference = None
        if path[0] in ('inputs', 'args'):
            reference = _nearest(case.get('input_sources' if path[0] == 'inputs' else 'arg_sources', {}), path[1:])
        origin = 'result_ref' if reference else 'wrapper_default' if path[0] == 'defaults' else 'catalog_default' if path[0] == 'inputs' and len(path) > 1 and (path[1] in case.get('catalog_defaults', {})) else 'caller_supplied'
        entries.append(dict(path=path, kind=_kind(value), native_type=type(value).__module__ + '.' + type(value).__qualname__, value_sha256=_digest(value, codec), owner_field=owner, origin=origin, reference=reference[1] if reference else None))
    domains = dependency_ids(case['wrapper'])
    units = _unit_fields(inputs, args, defaults)
    pending = []
    observed_release, unqualified_release = _observed_release(release)
    if observed_release['catalog_sha256'] is None:
        pending.append('dependency_source_catalog_not_pinned')
    if unqualified_release:
        pending.append('dependency_source_identity_not_execution_qualified')
    if domains:
        pending.append('dependency_technical_qualification_not_evaluated')
    if domains and any((r['kind'] == 'numeric' for r in entries)) and (not units):
        pending.append('dependency_unit_declaration_not_recorded')
    if any((r['value_sha256'] is None for r in entries)):
        pending.append('opaque_dependency_input_identity_not_serializable')
    body = _body(case)
    result_units = tuple(({**r, 'path': ('result', *r['path'][_piping_reference_rc3('rc3:b3112.dependency_trace:196:56'):])} for r in _unit_fields(case.get('result'), (), {}) if r['path'][0] == 'inputs'))
    return SourceSnapshot(dict(schema=VERSION, wrapper=case['wrapper'], project_id=project_id, source_release=observed_release, dependency_ids=domains, scope='observed_native_inputs_not_engine_qualification', domain_association_scope='possible_source_domain_not_observed_engine_invocation', input_sha256=_digest(body, codec), result_sha256=_digest(case.get('result'), codec), provider_bindings_sha256=_digest(case.get('provider_bindings', {}), codec), json_input_sha256=_json_digest(body), json_result_sha256=_json_digest(case.get('result')), json_provider_bindings_sha256=_json_digest(case.get('provider_bindings', {})), archive_verification_scopes=dict(native='reconstructed_typed_trace', json='projected_input_result_identity_only'), entries=tuple(entries), native_unit_declarations=units, result_unit_declarations=result_units, unit_compatibility='existing_native_consumer_checks_only_not_qualified_by_trace', pending=tuple(pending), engineering_approval='not_evaluated'))

def validate_case_trace(case, release, *, project_id=None):
    trace = case.get('dependency_trace')
    if 'dependency_trace' not in case:
        return
    if not isinstance(trace, Mapping):
        raise ValueError('Dependency trace requires a versioned mapping')
    declared = trace.get('project_id')
    if project_id is not None and declared is not None and (project_id != declared):
        raise ValueError('Dependency trace belongs to another project')
    expected = build_case_trace(case, release, project_id=declared)
    if not _same(trace, expected):
        raise ValueError('Dependency trace contradicts actual native inputs/results/defaults/source links')

def _select(value, path):
    for key in path:
        if isinstance(value, Mapping):
            value = value[key]
        elif is_dataclass(value) and type(key) is str:
            value = getattr(value, key)
        elif isinstance(value, (tuple, list)) and type(key) is int:
            value = value[key]
        else:
            raise ValueError('Invalid dependency evidence target path')
    return value

def evidence_unit_binding(record, reference, ctx):
    """Check an explicit per-supplied-value unit declaration, without inference.

    Existing arbitrary Evidence payload unit fields remain declarations. New
    dependency_units entries bind a specific EvidenceInput field to the units
    of the native values supplied there; conversions belong upstream.
    """
    from .application import EvidenceInput
    from .evidence_store import Evidence
    if type(record) is not Evidence or type(reference) is not EvidenceInput:
        raise ValueError('Native evidence/unit reference required')
    entries = record.payload.get('dependency_units')
    if entries is None:
        return dict(status='not_declared_for_reference', field=reference.field, unit_basis={})
    if not isinstance(entries, (tuple, list)):
        raise ValueError('dependency_units requires an explicit field inventory')
    declarations = {}
    for row in entries:
        if not isinstance(row, Mapping) or set(row) != {'field', 'unit_basis'}:
            raise ValueError('Invalid dependency unit declaration')
        path = row['field']
        if not isinstance(path, (tuple, list)) or any((type(k) is not str or not k for k in path)):
            raise ValueError('Dependency unit field requires native path tokens')
        path = tuple(path)
        if path in declarations:
            raise ValueError('Duplicate supplied-value unit field')
        units = row['unit_basis']
        if not isinstance(units, Mapping) or not units:
            raise ValueError('Supplied-value unit basis must be explicit and nonempty')
        for name, unit in units.items():
            _text(name, 'unit dimension')
            _text(unit, 'source unit')
        declarations[path] = dict(units)
    declared = declarations.get(reference.field)
    if declared is None:
        return dict(status='not_declared_for_reference', field=reference.field, unit_basis={})
    missing = []
    for dimension, unit in declared.items():
        expected = ctx.unit_basis.get(dimension)
        if expected is None:
            missing.append(dimension)
        elif expected != unit:
            raise ValueError('Supplied native value unit differs from consuming context: ' + dimension)
    return dict(status='context_unit_not_declared' if missing else 'declared_units_matched_to_context', field=reference.field, unit_basis=declared, missing_dimensions=tuple(missing))

def build_context_trace(case, ctx, evidence):
    """See the public API and extraction documentation."""
    from .application import EvalContext, EvidenceInput
    from .evidence_store import Evidence
    if type(ctx) is not EvalContext or not isinstance(evidence, Mapping):
        raise ValueError('Dependency context requires native context/evidence inventory')
    validate_case_trace(case, ctx.release, project_id=ctx.project_id)
    execution = case.get('dependency_trace')
    if execution is None:
        raise ValueError('Context trace requires its actual case consumption trace')
    bindings = case.get('evidence_sources', {})
    entries = []
    used = {}
    codec = native_codec()
    evidence_hashes = {}
    evidence_units = {}
    unit_states = set()
    body = dict(inputs=case['inputs'], args=case['args'], defaults=_defaults(case))
    for entry in execution['entries']:
        path = entry['path']
        ref = _nearest(bindings, path)
        row = dict(entry)
        if ref is not None:
            name, reference = ref
            if type(reference) is not EvidenceInput or reference.evidence_id not in ctx.evidence_ids:
                raise ValueError('Dependency evidence source is outside declared context')
            record = evidence.get(reference.evidence_id)
            if type(record) is not Evidence or record.evidence_id != reference.evidence_id:
                raise ValueError('Dependency evidence inventory differs from its binding')
            for field, expected in (('project_id', ctx.project_id), ('snapshot_id', ctx.snapshot_id), ('target_id', ctx.target_id)):
                if record.payload.get(field) is not None and record.payload[field] != expected:
                    raise ValueError('Dependency evidence differs in ' + field)
            if record.payload.get('source_release') is not None and _release(record.payload['source_release']) != _release(ctx.release):
                raise ValueError('Dependency evidence uses another native source release')
            value = _select(record.payload, reference.field)
            unit_binding = evidence_unit_binding(record, reference, ctx)
            unit_states.add(unit_binding['status'])
            prefix = next((i for i in range(len(path), 0, -1) if _key(path[:i]) == name), None)
            if prefix is None or not _same(_select(value, path[prefix:]), _select(body, path), codec):
                raise ValueError('Dependency evidence no longer matches the consumed native value')
            if record.evidence_id not in evidence_hashes:
                evidence_hashes[record.evidence_id] = _digest(record, codec)
            if record.evidence_id not in evidence_units:
                evidence_units[record.evidence_id] = _unit_fields(record.payload, (), {})
            row.update(origin='declared_evidence', reference=reference, evidence_sha256=evidence_hashes[record.evidence_id], source_unit_declarations=evidence_units[record.evidence_id], unit_compatibility='declared_not_qualified_by_trace', supplied_value_unit_binding=unit_binding)
            used[record.evidence_id] = record
        entries.append(row)
    if set(bindings) - {name for entry in execution['entries'] for name in bindings if _nearest({name: bindings[name]}, entry['path']) is not None}:
        raise ValueError('Unused dependency evidence source target')
    pending = ['dependency_source_authority_not_authenticated'] if execution['dependency_ids'] else []
    if 'opaque_dependency_input_identity_not_serializable' in execution['pending']:
        pending.append('opaque_dependency_input_identity_not_serializable')
    if execution['dependency_ids'] and 'not_declared_for_reference' in unit_states:
        pending.append('dependency_supplied_value_unit_binding_missing')
    if 'context_unit_not_declared' in unit_states:
        pending.append('dependency_source_units_not_comparable_to_context')
    if execution['dependency_ids'] and any((r['kind'] == 'numeric' for r in entries)) and (not ctx.unit_basis) and (not execution['native_unit_declarations']):
        pending.append('dependency_unit_declaration_not_recorded')
    return SourceSnapshot(dict(schema=CONTEXT_VERSION, execution_trace_sha256=provenance_sha256(execution), context_sha256=provenance_sha256(ctx), project_id=ctx.project_id, snapshot_id=ctx.snapshot_id, target_id=ctx.target_id, source_release=_release(ctx.release), declared_unit_basis=ctx.unit_basis, entries=tuple(entries), consumed_evidence=used, pending=tuple(pending), engineering_approval='not_evaluated'))

def validate_context_trace(case, ctx, evidence=None):
    trace = case.get('dependency_context_trace')
    if trace is None:
        return
    if not isinstance(trace, Mapping):
        raise ValueError('Invalid dependency context trace')
    inventory = trace.get('consumed_evidence') if evidence is None else evidence
    expected = build_context_trace(case, ctx, inventory)
    if not _same(trace, expected):
        raise ValueError('Dependency context trace contradicts actual native case/context/evidence')

def case_pending(case):
    trace = case.get('dependency_context_trace')
    return tuple(trace['pending']) if isinstance(trace, Mapping) else ()

def trace_public_call(snapshot, method, /, *args, context=None, evidence_sources=None, evidence_inventory=None, **inputs):
    """See the public API and extraction documentation."""
    from .snapshot import Snapshot
    from .api import release_identity
    from .application import _validate_call_context
    from .api import RuleRequest
    allowed = public_dependency_wrappers()
    if not isinstance(snapshot, Snapshot) or type(method) is not str or method not in allowed:
        raise ValueError('Select an existing declared dependency Snapshot wrapper')
    args = deepcopy(args)
    inputs = deepcopy(inputs)
    if _digest(dict(args=args, inputs=inputs)) is None:
        raise ValueError('Persistable public calls require native inputs; use registered ProviderRef bindings for engines')
    identity = release_identity(snapshot)
    normalized_release(identity)
    from .providers import ProviderRef, WRAPPER_PROVIDER_SLOTS
    slot = WRAPPER_PROVIDER_SLOTS.get(method)
    if slot is not None and isinstance(inputs.get(slot), ProviderRef):
        raise ValueError('ProviderRef calls require the actual registered API and injected ProviderRegistry')
    if context is not None:
        if _release(context.release) != _release(identity):
            raise ValueError('Public dependency call source release differs from context')
        _validate_call_context(RuleRequest('dependency-public-call', method, inputs, args=args), context)
        if evidence_sources is not None:
            inventory = {} if evidence_inventory is None else evidence_inventory
            for reference in evidence_sources.values():
                record = inventory.get(reference.evidence_id)
                evidence_unit_binding(record, reference, context)
    integrity = getattr(snapshot, 'validate_integrity', None)
    if integrity:
        integrity()
    result = getattr(snapshot, method)(*deepcopy(args), **deepcopy(inputs))
    if integrity:
        integrity()
    case = dict(wrapper=method, args=args, inputs=inputs, catalog_defaults={}, arg_sources={}, input_sources={}, result=result)
    case['dependency_trace'] = build_case_trace(case, identity, project_id=getattr(context, 'project_id', None))
    if context is not None:
        case['evidence_sources'] = {} if evidence_sources is None else evidence_sources
        case['dependency_context_trace'] = build_context_trace(case, context, {} if evidence_inventory is None else evidence_inventory)
    return SourceSnapshot(dict(schema='b3112.public-dependency-call/1', kind='declared_public_snapshot_call', source_release=_release(identity), context=context, case=case, engineering_approval='not_evaluated'))

def validate_archive(report, project_id, *, typed=True, allow_public_packets=True):
    """Check trace identities in declared archives; never authenticate execution."""
    from .report_store import RELEASE_FIELDS
    release = {k: report.get(k) for k in RELEASE_FIELDS}
    active = set()

    def visit(value, depth=0, current_release=None):
        current_release = release if current_release is None else current_release
        if depth > 128:
            raise ValueError('Dependency archive nesting exceeds128')
        if not isinstance(value, (Mapping, tuple, list)) and (not is_dataclass(value)):
            return
        identifier = id(value)
        if identifier in active:
            raise ValueError('Cyclic dependency archive')
        active.add(identifier)
        try:
            if isinstance(value, Mapping):
                marker = value.get('schema')
                if type(marker) is str and marker.startswith('b3112.public-dependency-call/'):
                    if not typed or not allow_public_packets:
                        raise ValueError('Public dependency packets require an explicit native typed codec')
                    if marker != 'b3112.public-dependency-call/1' or value.get('kind') != 'declared_public_snapshot_call' or value.get('engineering_approval') != 'not_evaluated':
                        raise ValueError('Unsupported public dependency trace/claim')
                    case = value.get('case')
                    ctx = value.get('context')
                    if not isinstance(case, Mapping) or 'dependency_trace' not in case:
                        raise ValueError('Public dependency call lacks its trace')
                    validate_case_trace(case, value['source_release'], project_id=project_id)
                    if current_release.get('edition') is not None and _release(current_release) != _release(value['source_release']):
                        raise ValueError('Public dependency source differs from archive release')
                    current_release = value['source_release']
                    if ctx is not None:
                        if ctx.project_id != project_id:
                            raise ValueError('Public dependency context belongs to another project')
                        validate_context_trace(case, ctx)
                    elif case.get('dependency_context_trace') is not None:
                        raise ValueError('Public trace has no actual declared context')
                elif 'dependency_trace' in value and {'wrapper', 'args', 'inputs', 'result'} <= value.keys():
                    if typed:
                        validate_case_trace(value, current_release, project_id=project_id)
                    else:
                        validate_json_projection(value, current_release, project_id)
                for key, item in value.items():
                    if key not in ('dependency_trace', 'dependency_context_trace'):
                        visit(item, depth + 1, current_release)
            elif is_dataclass(value):
                if type(value).__module__ == 'b3112.application' and type(value).__name__ == 'ModuleResult':
                    validate_context_trace(value.case, value.context)
                    current_release = value.context.release
                for field in fields(value):
                    visit(getattr(value, field.name), depth + 1, current_release)
            else:
                for item in value:
                    visit(item, depth + 1, current_release)
        finally:
            active.remove(identifier)
    visit(report)

def validate_json_projection(case, release, project_id):
    """JSON archives erase DTO/Enum/Fraction types. Verify the retained JSON
    input/result projection, never claim native trace reconstruction.
    """
    trace = case['dependency_trace']
    if not isinstance(trace, Mapping) or trace.get('schema') != VERSION or trace.get('engineering_approval') != 'not_evaluated':
        raise ValueError('Unsupported JSON dependency trace')
    observed, unqualified = _observed_release(release)
    if _observed_release(trace['source_release'])[0] != observed:
        raise ValueError('JSON dependency source release differs')
    if unqualified and 'dependency_source_identity_not_execution_qualified' not in trace.get('pending', ()):
        raise ValueError('JSON dependency trace lost its unqualified source identity boundary')
    if trace.get('project_id') is not None and trace['project_id'] != project_id:
        raise ValueError('JSON dependency project differs')
    for name, value in (('json_input_sha256', _body(case)), ('json_result_sha256', case['result']), ('json_provider_bindings_sha256', case.get('provider_bindings', {}))):
        if _json_digest(value) != trace.get(name):
            raise ValueError('JSON dependency input/result projection changed')
