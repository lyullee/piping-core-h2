"""Public entry point for opening a published B31.12 SQLite release."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import json
import hashlib
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from copy import deepcopy
from dataclasses import asdict, dataclass, fields, is_dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from inspect import signature
from pathlib import Path
from uuid import uuid4
from traceback import extract_tb
from .snapshot import Snapshot
from .codec import TypedCodec, native_codec
from .providers import ProviderRef, ProviderRegistry, WRAPPER_CONTRACTS, WRAPPER_PROVIDER_SLOTS, bind_engine
from .errors import annotate
from .report_store import ReportReadError, record_execution_report, load_execution_report, list_execution_report_keys, prepare_execution, write_execution, validate_binding, validate_release, valid_key

def open_release(folder: str | Path, *, edition: str, document_sha256: str, catalog_sha256: str, staging_sha256: str | None=None) -> Snapshot:
    """Open the read-only wrapper after checking the published release identity."""
    validate_release(dict(edition=edition, document_sha256=document_sha256, catalog_sha256=catalog_sha256, staging_sha256=staging_sha256))
    return Snapshot(folder, expected_edition=edition, expected_document_sha256=document_sha256, expected_catalog_sha256=catalog_sha256, expected_staging_sha256=staging_sha256)

def release_identity(snapshot):
    """Return the source identities asserted by this read view, including raw None."""
    return {'edition': snapshot.edition, 'document_sha256': snapshot.sha256, 'catalog_sha256': snapshot.verified_catalog_sha256, 'staging_sha256': getattr(snapshot, 'verified_staging_sha256', None)}

@dataclass(frozen=True)
class ResultRef:
    """Reference a top-level field or a tuple of mapping keys in an earlier result."""
    case_id: str
    field: str | tuple[str, ...]

    def __post_init__(self):
        if type(self.case_id) is not str or not self.case_id.strip():
            raise ValueError('ResultRef requires a nonempty case ID')
        path = (self.field,) if isinstance(self.field, str) else self.field
        if not isinstance(path, tuple) or not path or any((type(key) is not str or not key for key in path)):
            raise ValueError('ResultRef requires a nonempty mapping key or tuple of mapping keys')

@dataclass(frozen=True)
class RuleRequest:
    clause_id: str | None
    wrapper: str
    inputs: Mapping[str, object]
    args: tuple[object, ...] = ()
    table_label: str | None = None

def _request_selector(case_id, wrapper, clause_id, table_label):
    """Validate routing tokens identically before execution and execution storage."""
    if type(case_id) is not str or not case_id.strip():
        raise ValueError('Cases require nonempty native string IDs')
    if type(wrapper) is not str or not wrapper.strip():
        raise ValueError(f'Case {case_id!r} requires a native wrapper name')
    for name, value in (('clause_id', clause_id), ('table_label', table_label)):
        if value is not None and (type(value) is not str or not value.strip()):
            raise ValueError(f'Case {case_id!r} requires a nonempty native {name} or None')
    if (clause_id is None) == (table_label is None):
        raise ValueError(f'Case {case_id!r} requires exactly one clause ID or table label')
    return ('clause_id', clause_id) if clause_id is not None else ('table_label', table_label)

class ExecutionReport(dict):
    """Dict-compatible report with an owned confirmed snapshot.

    Editing the returned mapping is detectable at serialization/storage. Use
    confirmed_json() to retrieve the original payload after such an edit.
    This is an integrity boundary, not an engineering approval or signature.
    """

    def __init__(self, values):
        super().__init__(values)
        self._confirmed = deepcopy(dict(values))

    def confirmed_json(self, *, codec=None):
        return _report_payload(self._confirmed, codec=codec)

    @property
    def confirmed_sha256(self):
        return self.confirmed_hash()

    def confirmed_hash(self, *, codec=None):
        """Digest the selected wire format; use a typed codec for type identity."""
        return hashlib.sha256(self.confirmed_json(codec=codec).encode('utf8')).hexdigest()

def _same_report_values(left, right):
    if isinstance(left, Mapping) and isinstance(right, Mapping):
        return len(left) == len(right) and all((_same_report_values(key, other_key) and _same_report_values(value, other_value) for (key, value), (other_key, other_value) in zip(left.items(), right.items())))
    if type(left) is not type(right):
        return False
    if is_dataclass(left) and (not isinstance(left, type)):
        return all((_same_report_values(getattr(left, f.name), getattr(right, f.name)) for f in fields(left)))
    if isinstance(left, (tuple, list)):
        return len(left) == len(right) and all((_same_report_values(a, b) for a, b in zip(left, right)))
    if isinstance(left, Decimal):
        return left.as_tuple() == right.as_tuple()
    return left == right

def _map_refs(value, visit, *, path=(), rebuild=True, active=None, depth=0, reference_type=ResultRef):
    """Walk only supported data containers, with stable target paths and cycles checked."""
    if depth > 128:
        raise ValueError('ResultRef container nesting exceeds 128 levels')
    if isinstance(value, reference_type):
        return visit(value, path)
    dto = is_dataclass(value) and (not isinstance(value, type))
    if not isinstance(value, (Mapping, list, tuple)) and (not dto):
        return deepcopy(value) if rebuild else value
    active = set() if active is None else active
    ident = id(value)
    if ident in active:
        raise ValueError('Cyclic ResultRef input container')
    active.add(ident)

    def nested(item, key):
        return _map_refs(item, visit, path=(*path, key), rebuild=rebuild, active=active, depth=depth + 1, reference_type=reference_type)
    try:
        if isinstance(value, Mapping):
            if any((isinstance(key, ResultRef) for key in value)):
                raise ValueError('ResultRef belongs in mapping values, not keys')
            output = {key: nested(item, key) for key, item in value.items()}
        elif dto:
            if any((not field.init for field in fields(value))):
                raise ValueError('ResultRef DTO containers require constructor fields')
            output = {field.name: nested(getattr(value, field.name), field.name) for field in fields(value)}
            if rebuild:
                output = type(value)(**output)
        else:
            output = [nested(item, index) for index, item in enumerate(value)]
            if isinstance(value, tuple):
                output = tuple(output)
        return output if rebuild else value
    finally:
        active.remove(ident)

def _source_key(path):
    return '/'.join((str(key).replace('~', '~0').replace('/', '~1') for key in path))

def run_rules(snapshot: Snapshot, requests: Mapping[str, RuleRequest], *, providers=None, project_id=None) -> dict:
    """Run catalog-linked wrappers keyed by caller-supplied case IDs."""
    state = {'phase': 'input_validation'}
    try:
        return _run_rules(snapshot, requests, providers=providers, trace_state=state, project_id=project_id)
    except Exception as error:
        annotate(error, state=state)
        raise

def _prepare_rules(snapshot, requests, *, on_provider=None, providers=None, trace_state=None, project_id=None):
    trace_state = {} if trace_state is None else trace_state

    def phase(name, case_id=None, request=None):
        trace_state.update(phase=name, case_id=case_id, **{key: getattr(request, key, None) for key in ('clause_id', 'table_label', 'wrapper')})
    phase('input_validation')
    requests = deepcopy(dict(requests))
    if providers is not None:
        if not isinstance(providers, ProviderRegistry):
            raise ValueError('providers must be an injected ProviderRegistry')
        providers = providers.freeze()
    phase('source_integrity')
    integrity = getattr(snapshot, 'validate_integrity', None)
    if integrity is not None:
        integrity()
    identity = release_identity(snapshot)
    phase('catalog_read')
    routes = {}
    route_rows = snapshot.rule_api_links()
    from .direct_routes import execution_links, ADAPTER, prepare_call
    for row in execution_links(route_rows):
        if row.get('wrapper'):
            for selector in ('clause_id', 'table_label'):
                if row.get(selector):
                    key = (selector, row[selector], row['wrapper'])
                    routes.setdefault(key, []).append(row)
    wrappers = {}
    route_evidence = {}
    configured_inputs = {}
    catalog_defaults = {}
    for case_id, request in requests.items():
        phase('input_validation', case_id, request)
        if type(case_id) is not str or not case_id.strip() or (not isinstance(request, RuleRequest)):
            raise ValueError('Cases require nonempty string IDs and RuleRequest values')
        if not isinstance(request.inputs, Mapping) or type(request.args) is not tuple:
            raise ValueError(f'Case {case_id!r} requires mapping inputs and tuple args')
        selector, source = _request_selector(case_id, request.wrapper, request.clause_id, request.table_label)
        phase('route_binding', case_id, request)
        links = routes.get((selector, source, request.wrapper))
        if not links or request.wrapper.startswith('_'):
            raise ValueError(f'Unregistered wrapper {request.wrapper!r} for {source}')
        operations = {link.get('operation') for link in links}
        operation = request.args[0] if request.args else request.inputs.get('operation')
        if None not in operations:
            if not isinstance(operation, str) or operation not in operations:
                raise ValueError(f'Unregistered operation {operation!r} for {source}')
        route_evidence[case_id] = [link for link in links if link.get('operation') is None or link['operation'] == operation]
        presets = [link.get('wrapper_inputs', {}) for link in route_evidence[case_id]]
        defaults = presets[0] if not request.args and all((p == presets[0] for p in presets)) else {}
        if request.wrapper == ADAPTER and (not request.args):
            defaults = {key: value for key, value in presets[0].items() if all((p.get(key) == value for p in presets))}
        configured_inputs[case_id] = {**defaults, **request.inputs}
        if project_id is not None:
            from .maop_basis import validate_call_scope
            validate_call_scope(configured_inputs[case_id].get('context'), project_id=project_id)
            from .pipeline_scope_basis import validate_scope_binding
            validate_scope_binding(configured_inputs[case_id].get('scope'), project_id=project_id)
            from .system_analysis import validate_analysis_binding
            validate_analysis_binding(design=configured_inputs[case_id].get('design'), basis=configured_inputs[case_id].get('basis'), analysis_record=configured_inputs[case_id].get('analysis_record'), project_id=project_id)
            from .ip61_flexibility_screen import validate_call_scope as validate_flexibility_scope
            validate_flexibility_scope(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, release=release_identity(snapshot))
            from .ip61_displacement import validate_call_scope as validate_displacement_scope
            validate_displacement_scope(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, release=release_identity(snapshot))
            from .proof_records import validate_record_binding
            validate_record_binding(configured_inputs[case_id].get('record'), project_id=project_id)
            from .case186_validation import validate_project_inputs
            validate_project_inputs(request.wrapper, configured_inputs[case_id], project_id)
            from .gr_scope_project import validate_scope_request
            validate_scope_request(request.wrapper, configured_inputs[case_id], project_id=project_id)
            from .charpy_evidence import request_binding
            request_binding(request.wrapper, configured_inputs[case_id], project_id=project_id)
            from .material_runtime import request_binding as material_request_binding
            material_request_binding(request.wrapper, configured_inputs[case_id], project_id=project_id)
            from .performance_binding import request_binding as performance_request_binding
            performance_request_binding(request.wrapper, configured_inputs[case_id], project_id=project_id)
            from .facility_binding import request_binding as facility_request_binding
            facility_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=release_identity(snapshot))
            from .shutdown_binding import request_binding as shutdown_request_binding
            shutdown_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=release_identity(snapshot))
            from .preheat_binding import request_binding as preheat_request_binding
            preheat_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=release_identity(snapshot))
        from .branch_binding import request_binding as branch_request_binding
        from .opening_binding import request_binding as opening_request_binding
        opening_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=identity)
        branch_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=identity)
        from .pl_load_binding import request_binding as load_request_binding
        load_request_binding(request.wrapper, configured_inputs[case_id], request.args, project_id=project_id, source_release=identity)
        catalog_defaults[case_id] = {key: value for key, value in defaults.items() if key not in request.inputs}
        wrapper = getattr(snapshot, request.wrapper)
        try:
            bound_request = signature(wrapper).bind(*request.args, **configured_inputs[case_id])
        except TypeError as exc:
            raise ValueError(f'Invalid arguments for case {case_id!r}: {exc}') from exc
        if 'entry_point' in bound_request.arguments:
            selected = bound_request.arguments['entry_point']
            allowed = {link.get('entry_point') for link in route_evidence[case_id]}
            if not isinstance(selected, str) or selected not in allowed:
                raise ValueError(f'Entry point {selected!r} is not registered for {source}')
            route_evidence[case_id] = [link for link in route_evidence[case_id] if link.get('entry_point') == selected]
        effective = {**configured_inputs[case_id], **bound_request.arguments}

        def possible(link):
            expected = {**{key: link[key] for key in ('kind', 'role') if key in link}, **link.get('wrapper_inputs', {})}
            return all((isinstance(effective.get(key), ResultRef) or effective.get(key) == value for key, value in expected.items()))
        if not any((possible(link) for link in route_evidence[case_id])):
            raise ValueError(f'Inputs for case {case_id!r} do not match its catalog link')
        if request.wrapper == ADAPTER:
            deferred = []
            _map_refs(bound_request.arguments, lambda ref, path: deferred.append(ref), rebuild=False)
            if not deferred:
                prepare_call(**bound_request.arguments)
        if request.wrapper == 'review_appendix_vi_technical_inquiry':
            from b3112.app_vi_inquiries import _ROUTES
            kind = request.inputs.get('kind')
            if not isinstance(kind, str) or kind not in _ROUTES:
                raise ValueError('Unknown Appendix VI inquiry type')
            selected_section = _ROUTES[kind][0][1].split('.')[0]
            requested_section = source.split('.')[0]
            if requested_section in {'VI-3', 'VI-4', 'VI-5'} and requested_section != selected_section:
                raise ValueError(f'Inquiry kind {kind!r} is not registered for {source}')

        def validate_reference(value, path):
            if value.case_id not in wrappers:
                raise ValueError(f"Case {case_id!r}{_piping_reference_rc3('rc3:b3112.api:302:51:f2')}{value.case_id!r}")
            return value
        _map_refs(request.args, validate_reference, rebuild=False)
        _map_refs(request.inputs, validate_reference, rebuild=False)

        def validate_provider(reference, path):
            phase('provider_binding', case_id, request)
            contract = WRAPPER_CONTRACTS.get(request.wrapper)
            slot = WRAPPER_PROVIDER_SLOTS.get(request.wrapper, 'engine')
            if path != (slot,) or contract is None:
                raise ValueError('ProviderRef is supported only in a registered wrapper provider keyword slot')
            if on_provider is not None:
                on_provider(case_id, {slot: {'reference': reference, 'state': 'binding'}})
            if providers is None:
                raise ValueError('ProviderRef requires an injected ProviderRegistry')
            descriptor, backend = providers.resolve(reference, contract)
            if on_provider is not None:
                on_provider(case_id, {slot: dict(reference=reference, descriptor=descriptor, qualification_status='not_evaluated', calls=[])})
            return reference
        _map_refs(request.args, lambda ref, path: validate_provider(ref, ('args', *path)), rebuild=False, reference_type=ProviderRef)
        _map_refs(configured_inputs[case_id], validate_provider, rebuild=False, reference_type=ProviderRef)
        wrappers[case_id] = wrapper
    return dict(requests=requests, providers=providers, wrappers=wrappers, route_evidence=route_evidence, configured_inputs=configured_inputs, catalog_defaults=catalog_defaults, release=identity, route_rows=route_rows, project_id=project_id)

def _run_rules(snapshot, requests, *, on_case=None, on_provider=None, providers=None, trace_state=None, prepared=None, execution_identity=None, run_token=None, project_id=None):
    trace_state = {} if trace_state is None else trace_state

    def phase(name, case_id=None, request=None):
        trace_state.update(phase=name, case_id=case_id, **{key: getattr(request, key, None) for key in ('clause_id', 'table_label', 'wrapper')})
    plan = _prepare_rules(snapshot, requests, on_provider=on_provider, providers=providers, trace_state=trace_state, project_id=project_id) if prepared is None else prepared
    requests = plan['requests']
    providers = plan['providers']
    wrappers = plan['wrappers']
    identity = plan['release']
    route_evidence = plan['route_evidence']
    configured_inputs = plan['configured_inputs']
    catalog_defaults = plan['catalog_defaults']
    integrity = getattr(snapshot, 'validate_integrity', None)
    if execution_identity is None:
        phase('engine_identity')
        from .execution_identity import build_identity
        execution_identity, _ = build_identity(snapshot, requests, wrappers, plan['route_rows'], providers=providers, typed=False)
    results = {}
    for case_id, request in requests.items():
        phase('input_resolution', case_id, request)
        if on_case is not None:
            on_case(case_id, None)
        input_sources = {}
        arg_sources = {}

        def resolve(value, path, sources):
            if isinstance(value, ResultRef):
                upstream = results[value.case_id]['result']
                source_path = (value.field,) if isinstance(value.field, str) else value.field
                for field in source_path:
                    if isinstance(upstream, Mapping) and field in upstream:
                        upstream = upstream[field]
                    elif is_dataclass(upstream) and (not isinstance(upstream, type)) and any((member.name == field for member in fields(upstream))):
                        upstream = getattr(upstream, field)
                    else:
                        raise ValueError(f'Case {case_id!r} input {_source_key(path)!r} requires missing field {value.field!r} from case {value.case_id!r}')
                target_key = _source_key(path)
                if target_key in sources:
                    raise ValueError(f'Ambiguous ResultRef target path {target_key!r}; use distinct string mapping keys')
                sources[target_key] = {'case_id': value.case_id, 'field': value.field}
                return deepcopy(upstream)
            return value
        args = _map_refs(request.args, lambda value, path: resolve(value, path, arg_sources))
        inputs = _map_refs(configured_inputs[case_id], lambda value, path: resolve(value, path, input_sources))
        from .pl262_longitudinal import validate_component_display_binding
        validate_component_display_binding(dict(wrapper=request.wrapper, args=args, inputs=inputs, input_sources=input_sources), results)
        if plan.get('project_id') is not None:
            from .maop_basis import validate_call_scope
            validate_call_scope(inputs.get('context'), project_id=plan['project_id'])
            from .pipeline_scope_basis import validate_scope_binding
            validate_scope_binding(inputs.get('scope'), project_id=plan['project_id'])
            from .system_analysis import validate_analysis_binding
            validate_analysis_binding(design=inputs.get('design'), basis=inputs.get('basis'), analysis_record=inputs.get('analysis_record'), project_id=plan['project_id'])
            from .ip61_flexibility_screen import validate_call_scope as validate_flexibility_scope
            validate_flexibility_scope(request.wrapper, inputs, args, project_id=plan['project_id'], release=release_identity(snapshot))
            from .ip61_displacement import validate_call_scope as validate_displacement_scope
            validate_displacement_scope(request.wrapper, inputs, args, project_id=plan['project_id'], release=release_identity(snapshot))
            from .proof_records import validate_record_binding
            validate_record_binding(inputs.get('record'), project_id=plan['project_id'])
            from .case186_validation import validate_project_inputs
            validate_project_inputs(request.wrapper, inputs, plan['project_id'], resolved=True)
            from .gr_scope_project import validate_scope_request
            validate_scope_request(request.wrapper, inputs, project_id=plan['project_id'], resolved=True)
            from .charpy_evidence import request_binding
            request_binding(request.wrapper, inputs, project_id=plan['project_id'], resolved=True)
            from .material_runtime import request_binding as material_request_binding
            material_request_binding(request.wrapper, inputs, project_id=plan['project_id'], resolved=True)
            from .performance_binding import request_binding as performance_request_binding
            performance_request_binding(request.wrapper, inputs, project_id=plan['project_id'], resolved=True)
            from .facility_binding import request_binding as facility_request_binding
            facility_request_binding(request.wrapper, inputs, args, project_id=plan['project_id'], resolved=True, source_release=release_identity(snapshot))
            from .shutdown_binding import request_binding as shutdown_request_binding
            shutdown_request_binding(request.wrapper, inputs, args, project_id=plan['project_id'], resolved=True, source_release=release_identity(snapshot))
            from .preheat_binding import request_binding as preheat_request_binding
            preheat_request_binding(request.wrapper, inputs, args, project_id=plan['project_id'], resolved=True, source_release=release_identity(snapshot))
        bound = signature(wrappers[case_id]).bind(*args, **inputs)
        from .branch_binding import request_binding as branch_request_binding
        from .opening_binding import request_binding as opening_request_binding
        opening_request_binding(request.wrapper, inputs, args, project_id=plan.get('project_id'), source_release=identity, resolved=True)
        branch_request_binding(request.wrapper, inputs, args, project_id=plan.get('project_id'), source_release=identity, resolved=True)
        from .pl_load_binding import request_binding as load_request_binding
        load_request_binding(request.wrapper, inputs, args, project_id=plan.get('project_id'), source_release=identity, resolved=True)
        effective_inputs = {**inputs, **bound.arguments}
        matched_links = [link for link in route_evidence[case_id] if all((key not in link or effective_inputs.get(key) == link[key] for key in ('kind', 'role'))) and all((effective_inputs.get(key) == value for key, value in link.get('wrapper_inputs', {}).items()))]
        if not matched_links:
            raise ValueError(f'Inputs for case {case_id!r} do not match its catalog link')

        def provider_progress(audit):
            phase('provider' if audit.get('calls') and audit['calls'][-1]['state'] != 'completed' else 'calculation', case_id, request)
            if on_provider is not None:
                on_provider(case_id, {WRAPPER_PROVIDER_SLOTS[request.wrapper]: audit})
        phase('provider_binding', case_id, request)
        call_inputs, provider_bindings = bind_engine(providers, request.wrapper, deepcopy(inputs), design=bound.arguments.get('design'), notify=provider_progress, invocation_token=hashlib.sha256((run_token + '|' + case_id).encode('utf8')).hexdigest() if run_token else None)
        if provider_bindings and on_provider is not None:
            on_provider(case_id, deepcopy(provider_bindings))
        phase('calculation', case_id, request)
        try:
            result = wrappers[case_id](*deepcopy(args), **call_inputs)
        except Exception as exc:
            source = f'clause {request.clause_id}' if request.clause_id else f'table {request.table_label}'
            exc.add_note(f'B31.12 case {case_id!r}, {source}, wrapper {request.wrapper}')
            raise
        phase('result_snapshot', case_id, request)
        from .leak_sources import execution_source_selection
        source_selection = execution_source_selection(request, result)
        if request.wrapper == 'review_ip_external_pressure':
            if inputs.get('engine') is None or isinstance(inputs.get('engine'), ProviderRef):
                from .branch_binding import capture_external_pressure
                captured = dict(wrapper=request.wrapper, inputs=inputs, args=args, result=deepcopy(result), **{'provider_bindings': deepcopy(provider_bindings)} if provider_bindings else {})
                result = {**result, 'external_pressure_evidence': capture_external_pressure(captured, project_id=plan.get('project_id'), release=identity)}
            else:
                result = {**result, 'external_pressure_capture_status': 'unqualified_raw_engine_without_provider_audit'}
        results[case_id] = {'clause_id': request.clause_id, **({'table_label': request.table_label} if request.table_label else {}), 'wrapper': request.wrapper, 'catalog_links': matched_links, 'args': args, 'arg_sources': arg_sources, 'inputs': inputs, 'catalog_defaults': catalog_defaults[case_id], 'input_sources': input_sources, 'result': deepcopy(result), **({'source_selection': source_selection} if source_selection is not None else {}), **({'provider_bindings': deepcopy(provider_bindings)} if provider_bindings else {})}
        from .dependency_trace import build_case_trace
        results[case_id]['dependency_trace'] = build_case_trace(results[case_id], identity, project_id=plan.get('project_id'))
        if on_case is not None:
            on_case(case_id, results[case_id])
    phase('source_integrity')
    if integrity is not None:
        integrity()
    phase('engine_identity')
    from .execution_identity import engine_identity
    if engine_identity() != execution_identity['engine']:
        raise ValueError('Declared engine build/context changed during execution')
    return ExecutionReport({**identity, 'execution_identity': execution_identity, 'execution_schema': _piping_reference_rc3('rc3:b3112.api:473:27'), 'execution_state': 'completed', 'engineering_approval': 'not_evaluated', 'case_order': list(results), 'results': results})

def run_project(snapshot: Snapshot, requests: Mapping[str, RuleRequest], *, database: str | Path, project_id: str, request_key: str, codec=None, storage_mode='archive', namespace='execution', providers=None) -> dict:
    """Reserve exact request identity before effects, reuse confirmed completion.

    Failed/interrupted reserved keys require explicit reconciliation/recovery.
    Preflight failures without a reservation can be corrected normally.
    """
    from . import execution_requests as reservations
    from .execution_identity import build_identity, sha, canonical, validate_identity
    try:
        valid_key(project_id, 'project_id')
        valid_key(request_key, 'request_key')
        if storage_mode not in ('archive', 'execution'):
            raise ValueError('storage_mode must be archive or execution')
        expected = release_identity(snapshot)
    except Exception as error:
        annotate(error, phase='input_validation', context={'project_id': project_id, 'request_key': request_key})
        raise
    attempt_id = uuid4().hex
    state = {'stage': 'preflight', 'case_id': None, 'completed_cases': {}, 'provider_bindings': {}}
    trace_state = {'phase': 'input_validation'}
    reservation = None
    scope = (storage_mode, namespace if storage_mode == 'execution' else 'archive', project_id, request_key)
    try:
        _start_attempt(database, project_id, request_key, attempt_id, snapshot)
    except Exception as exc:
        exc.add_note(f'B31.12 attempt audit unavailable before execution ({attempt_id}); no cases executed')
        annotate(exc, phase='audit_start', context=dict(database=str(database), project_id=project_id, request_key=request_key, attempt_id=attempt_id))
        raise

    def progress(case_id, result):
        state.update(stage='execution', case_id=case_id)
        if result is not None:
            state['completed_cases'][case_id] = deepcopy(result)
            _finish_attempt(database, attempt_id, 'running', state)

    def provider_progress(case_id, binding):
        state.update(case_id=case_id)
        state['provider_bindings'][case_id] = deepcopy(binding)
        _finish_attempt(database, attempt_id, 'running', state)
        for audit in binding.values():
            if isinstance(audit, Mapping) and audit.get('calls') and (audit['calls'][-1]['state'] == 'running'):
                reservations.provider_started(database, scope, attempt_id, reservation['revision'], keyed=audit['descriptor'].idempotency_mode == 'keyed')
    try:
        if storage_mode == 'execution':
            validate_release(expected)
            valid_key(namespace, 'namespace')
        plan = _prepare_rules(snapshot, requests, providers=providers, trace_state=trace_state, on_provider=provider_progress, project_id=project_id)
        trace_state.update(phase='request_identity', case_id=None, clause_id=None, table_label=None, wrapper=None)
        identity, cache_codec = build_identity(snapshot, plan['requests'], plan['wrappers'], plan['route_rows'], codec=codec, providers=plan['providers'])
        identity['storage_scope'] = {'storage_mode': storage_mode, 'namespace': scope[_piping_reference_rc3('rc3:b3112.api:538:81')], 'project_id': project_id, 'request_key': request_key}
        identity['sha256'] = sha(canonical({key: value for key, value in identity.items() if key != 'sha256'}))
        trace_state.update(phase='request_reservation')
        state['stage'] = 'request_reservation'
        reservation = reservations.claim(database, scope, identity, attempt_id)
        state.update(execution_identity=identity, reservation_revision=reservation.get('revision'), request_sha256=identity['sha256'])
        if reservation['reused']:
            state['stage'] = 'request_replay'
            trace_state.update(phase='request_replay')
            cached = ExecutionReport(cache_codec.loads(reservation['row']['report_packet']))
            validate_binding(cached, project_id, request_key, expected, namespace=namespace if storage_mode == 'execution' else None)
            validate_identity(cached['execution_identity'])
            if cached['execution_identity'] != identity:
                raise ValueError('Cached request identity differs')
            stored = load_execution_report(database, project_id=project_id, request_key=request_key, expected_release=expected, namespace=namespace, codec=codec) if storage_mode == 'execution' else load_report(database, project_id=project_id, request_key=request_key, codec=codec, expected_release=expected)
            if stored is None or _report_payload(stored, codec=codec) != _report_payload(cached, codec=codec):
                raise ValueError('Published report and replay cache differ')
            integrity = getattr(snapshot, 'validate_integrity', None)
            if integrity is not None:
                integrity()
            state.update(completed_cases=dict(cached['results']), reused_from_attempt_id=reservation['row']['owner'])
            _finish_attempt(database, attempt_id, 'reused', state)
            return cached
        state['stage'] = 'preflight'
        report = ExecutionReport({'project_id': project_id, 'request_key': request_key, **({'namespace': namespace} if storage_mode == 'execution' else {}), **_run_rules(snapshot, requests, on_case=progress, on_provider=provider_progress, providers=providers, trace_state=trace_state, prepared=plan, execution_identity=identity, run_token=identity['sha256'])})
        state['stage'] = 'serialization'
        trace_state.update(phase='serialization')
        packet = cache_codec.dumps(dict(report))
        if storage_mode == 'execution':
            prepared = prepare_execution(report, project_id=project_id, request_key=request_key, expected_release=expected, namespace=namespace, codec=codec)
        else:
            validate_binding(report, project_id, request_key, expected)
            payload = _report_payload(report, codec=codec)
        state['stage'] = 'report_storage'
        trace_state.update(phase='report_storage')
        with closing(sqlite3.connect(database)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            reservations.owned(db, scope, attempt_id, reservation['revision'])
            if storage_mode == 'execution':
                write_execution(db, prepared)
            else:
                _write_report(db, payload, project_id, request_key)
            _finish_attempt(database, attempt_id, 'completed', {**state, 'stage': 'completed', 'publication_state': 'committed'}, db=db)
            reservations.publish(db, scope, attempt_id, reservation['revision'], packet)
        return report
    except BaseException as exc:
        status = 'failed'
        if state['stage'] == 'report_storage' and reservation is not None and (not reservation.get('reused')):
            state['publication_state'] = 'unknown'
            try:
                row = reservations.inspect_request(database, storage_mode=storage_mode, namespace=namespace, project_id=project_id, request_key=request_key)
                if row is not None and row['owner'] == attempt_id and (row['revision'] == reservation['revision']) and (row['request_sha256'] == identity['sha256']):
                    stored = load_execution_report(database, project_id=project_id, request_key=request_key, expected_release=expected, namespace=namespace, codec=codec) if storage_mode == 'execution' else load_report(database, project_id=project_id, request_key=request_key, codec=codec, expected_release=expected)
                    if row['state'] == 'completed' and row['report_packet'] == packet and (stored is not None) and (_report_payload(stored, codec=codec) == _report_payload(report, codec=codec)):
                        state.update(stage='completed', publication_state='committed')
                        status = 'completed'
                        exc.add_note('B31.12 report committed and verified despite delivery error; retry the identical request key to reuse it')
                    elif row['state'] == 'running' and stored is None:
                        state['publication_state'] = 'not_committed'
            except Exception as verification_error:
                exc.add_note(f'B31.12 publication verification unavailable: {type(verification_error).__name__}')
            if state['publication_state'] == 'unknown':
                status = 'publication_unknown'
                exc.add_note('B31.12 publication state unknown; inspect the durable report and reservation before recovery')
        annotate(exc, state=trace_state, context=dict(database=str(database), project_id=project_id, request_key=request_key, attempt_id=attempt_id, **{'publication_state': state['publication_state']} if 'publication_state' in state else {}))
        try:
            _finish_attempt(database, attempt_id, status, state, exc)
        except Exception as audit_exc:
            exc.add_note(f'B31.12 could not persist attempt failure {attempt_id}: {type(audit_exc).__name__}')
        if status == 'failed' and reservation is not None and (not reservation.get('reused')):
            try:
                reservations.fail(database, scope, attempt_id, reservation['revision'])
            except Exception as recovery_error:
                exc.add_note(f'Reservation failure state unavailable: {type(recovery_error).__name__}; inspect the running owner before recovery')
        exc.add_note(f"B31.12 attempt {attempt_id}, stage {state['stage']}, case {state['case_id']!r}")
        raise

def report_json(report: Mapping[str, object], *, codec=None) -> str:
    """Serialize an execution report, preserving exact numbers as strings."""
    return _report_payload(report, codec=codec)

def record_report(database: str | Path, report: Mapping[str, object], *, project_id: str, request_key: str, codec=None, expected_release=None) -> bool:
    """Persist a report once. Return False for an identical retry."""
    validate_binding(report, project_id, request_key, expected_release)
    from .pl_load_binding import validate_archive
    validate_archive(report, project_id, typed=codec is not None)
    from .dependency_trace import validate_archive as validate_dependency_archive
    validate_dependency_archive(report, project_id, allow_public_packets=codec is not None)
    payload = _report_payload(report, codec=codec)
    with closing(sqlite3.connect(database)) as db, db:
        return _write_report(db, payload, project_id, request_key)

def _report_payload(report, *, codec=None):
    payload = codec.dumps(dict(report)) if codec is not None else json.dumps(dict(report), default=_report_value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))
    if isinstance(report, ExecutionReport):
        if payload != report.confirmed_json(codec=codec) or not _same_report_values(dict(report), report._confirmed):
            raise ValueError('Execution report was modified after confirmation; use confirmed_json for its original payload')
    return payload

def _write_report(db, payload, project_id, request_key):
    db.execute('CREATE TABLE IF NOT EXISTS execution_report (\n        project_id TEXT NOT NULL, request_key TEXT NOT NULL, payload TEXT NOT NULL,\n        PRIMARY KEY (project_id, request_key)\n    )')
    inserted = db.execute('INSERT INTO execution_report VALUES (?, ?, ?)\n           ON CONFLICT (project_id, request_key) DO NOTHING', (project_id, request_key, payload)).rowcount
    if inserted:
        return True
    stored, = db.execute('SELECT payload FROM execution_report WHERE project_id=? AND request_key=?', (project_id, request_key)).fetchone()
    if stored != payload:
        raise ValueError('Request key already records a different report for this project')
    return False

def load_report(database: str | Path, *, project_id: str, request_key: str, codec=None, expected_release=None) -> dict | None:
    """See the public API and extraction documentation."""
    valid_key(project_id, 'project_id')
    valid_key(request_key, 'request_key')
    path = Path(database).resolve()
    if not path.exists():
        return None
    phase = 'database'
    try:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='execution_report'").fetchone()
            if table is None:
                return None
            row = db.execute('SELECT payload FROM execution_report WHERE project_id=? AND request_key=?', (project_id, request_key)).fetchone()
        if row is None:
            return None
        phase = 'decode'
        report = codec.loads(row[0]) if codec is not None else json.loads(row[0])
        if codec is None and isinstance(report, dict) and (report.get('codec') == 'b3112.typed'):
            raise ValueError('A typed report requires its explicitly registered codec')
        phase = 'binding'
        validate_binding(report, project_id, request_key, expected_release)
        from .pl_load_binding import validate_archive
        validate_archive(report, project_id, typed=codec is not None)
        from .dependency_trace import validate_archive as validate_dependency_archive
        validate_dependency_archive(report, project_id, typed=codec is not None)
        return report
    except (ValueError, TypeError, sqlite3.Error, UnicodeError) as exc:
        raise ReportReadError(path, project_id, request_key, phase, exc) from exc

def list_report_keys(database: str | Path, *, project_id: str) -> list[str]:
    """List stored request keys for one project in key order."""
    path = Path(database).resolve()
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        table = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='execution_report'").fetchone()
        if table is None:
            return []
        return [key for key, in db.execute('SELECT request_key FROM execution_report WHERE project_id=? ORDER BY request_key', (project_id,))]

def _report_value(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (Decimal, Fraction)):
        if isinstance(value, Decimal) and (not value.is_finite()):
            raise ValueError(_piping_reference_rc3('rc3:b3112.api:737:29'))
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if is_dataclass(value) and (not isinstance(value, type)):
        return asdict(value)
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError(f'Unsupported report value: {type(value).__name__}; inject live engines using ProviderRef and providers=')

def _start_attempt(database, project_id, request_key, attempt_id, snapshot):
    with closing(sqlite3.connect(database)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS execution_attempt (\n            attempt_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, request_key TEXT NOT NULL,\n            started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL,\n            details TEXT NOT NULL\n        )')
        details = json.dumps(dict(edition=snapshot.edition, document_sha256=snapshot.sha256, catalog_sha256=snapshot.verified_catalog_sha256, staging_sha256=getattr(snapshot, 'verified_staging_sha256', None)), ensure_ascii=False)
        db.execute("INSERT INTO execution_attempt VALUES (?,?,?,?,NULL,'running',?)", (attempt_id, project_id, request_key, datetime.now(timezone.utc).isoformat(), details))

def _finish_attempt(database, attempt_id, status, state, error=None, *, db=None):
    completed = {}
    incomplete = []
    packets = {}
    unavailable = {}
    for case_id, case in state['completed_cases'].items():
        try:
            completed[case_id] = json.loads(report_json(case))
        except (TypeError, ValueError, RecursionError):
            completed[case_id] = {'serialization_failed': True}
            incomplete.append(case_id)
            try:
                packets[case_id] = native_codec().dumps(case)
            except (TypeError, ValueError, RecursionError) as serialization_error:
                unavailable[case_id] = dict(type=type(serialization_error).__name__, message=str(serialization_error))
    details = dict(stage=state['stage'], case_id=state['case_id'], completed_case_order=list(completed), completed_cases=completed, case_payloads_unavailable=incomplete)
    if packets:
        details['completed_case_packets'] = packets
    if unavailable:
        details['case_packets_unavailable'] = unavailable
    for name in _piping_reference('b3112.api:781:16'):
        if name in state:
            details[name] = state[name]
    if state.get('provider_bindings'):
        try:
            details['provider_bindings_packet'] = native_codec().dumps(state['provider_bindings'])
        except (TypeError, ValueError, RecursionError) as serialization_error:
            details['provider_bindings_unavailable'] = dict(type=type(serialization_error).__name__, message=str(serialization_error))
    if error is not None:
        details['error'] = {'type': type(error).__name__, 'message': str(error), 'notes': list(getattr(error, '__notes__', ())), 'traceback': [{'file': frame.filename, 'line': frame.lineno, 'function': frame.name} for frame in extract_tb(error.__traceback__)]}
        if getattr(error, 'b3112_error', None) is not None:
            details['error']['envelope_packet'] = native_codec().dumps(error.b3112_error)

    def write(connection):
        row = connection.execute('SELECT details FROM execution_attempt WHERE attempt_id=?', (attempt_id,)).fetchone()
        if row is None:
            raise ValueError('Unknown execution attempt')
        original = json.loads(row[0])
        original.update(details)
        connection.execute('UPDATE execution_attempt SET finished_at=?,status=?,details=? WHERE attempt_id=?', (None if status == 'running' else datetime.now(timezone.utc).isoformat(), status, json.dumps(original, ensure_ascii=False, allow_nan=False), attempt_id))
    if db is not None:
        write(db)
    else:
        with closing(sqlite3.connect(database)) as connection, connection:
            write(connection)

def list_attempts(database: str | Path, *, project_id: str, request_key: str | None=None) -> list[dict]:
    """See the public API and extraction documentation."""
    path = Path(database).resolve()
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='execution_attempt' AND type='table'").fetchone() is None:
            return []
        query = 'SELECT * FROM execution_attempt WHERE project_id=?'
        params = [project_id]
        if request_key is not None:
            query += ' AND request_key=?'
            params.append(request_key)
        return [{**dict(row), 'details': json.loads(row['details'])} for row in db.execute(query + ' ORDER BY started_at,attempt_id', params)]
