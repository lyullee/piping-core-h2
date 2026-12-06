"""Actual joining calls and required local sources; qualification is not approved.

This contract covers the 21 published joining wrappers. Project/personnel/WPS
record authority and an atomic obligation registry remain separate work.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass, fields
from functools import wraps
from importlib import import_module
from inspect import signature, Parameter
from .joining_profile import PROFILE as P
from .provenance import SourceSnapshot, ProvenanceIdentity, provenance_sha256 as sha, owned_record
from .source_binding import SourceBinding, SourceRef
_CURRENT = ContextVar('joining_source_frame', default=None)
_WRAPPERS = {}
META = frozenset(_piping_reference('b3112.joining_sources:20:15'))
LEGACY_PROOF = frozenset(_piping_reference('b3112.joining_sources:23:23'))
IP_ROUTES = _piping_reference('b3112.joining_sources:27:10')
MATERIAL_ROUTES = {kind: (label, operation) for kind, label, operation in _piping_reference('b3112.joining_sources:41:68')}

def base_result(result):
    return {key: value for key, value in result.items() if key not in META}

def same_fields(left, right):
    return isinstance(left, Mapping) and isinstance(right, Mapping) and (set(left) == set(right)) and all((sha(left[key]) == sha(right[key]) for key in left))

def normalize_values(values):
    values = dict(values)
    for key in ('processes', 'sample_results'):
        item = values.get(key)
        if item is not None and (not isinstance(item, (str, bytes, list, tuple, Mapping))):
            try:
                values[key] = tuple(item)
            except TypeError:
                pass
    return values

def call_arguments(operation, args, inputs):
    if operation not in _WRAPPERS:
        from .snapshot import Snapshot
    inputs = normalize_values(inputs)
    parameters = signature(_WRAPPERS[operation])
    bound = parameters.bind(None, *args, **inputs)
    bound.apply_defaults()
    result = {key: {name: value[name] for name in sorted(value)} if parameters.parameters[key].kind is Parameter.VAR_KEYWORD and isinstance(value, Mapping) else value for key, value in bound.arguments.items() if key != 'self'}
    return (result, inputs)

def flat_arguments(arguments, operation=None):
    values = {}
    for name, value in arguments.items():
        if name == 'evidence' and operation != 'review_fabrication_test' and isinstance(value, Mapping):
            values.update(value)
        else:
            values[name] = value
    return values

@owned_record
@dataclass(frozen=True)
class JoiningNativeCall(ProvenanceIdentity):
    name: str
    arguments: Mapping
    result: object

    def __post_init__(self):
        if type(self.name) is not str or self.name not in P['native_modules']:
            raise ValueError('Unsupported joining native function')
        if not isinstance(self.arguments, Mapping) or any((type(key) is not str for key in self.arguments)):
            raise ValueError('Joining native argument names require native text')
        object.__setattr__(self, 'arguments', SourceSnapshot(self.arguments))
        object.__setattr__(self, 'result', SourceSnapshot(self.result) if isinstance(self.result, Mapping) else deepcopy(self.result))

@owned_record
@dataclass(frozen=True)
class JoiningAssemblyFailure(ProvenanceIdentity):
    operation: str
    phase: str
    arguments: Mapping
    native_calls: tuple[JoiningNativeCall, ...]
    completed_subreviews: tuple[Mapping, ...]
    acquired_sources: tuple[SourceRef, ...]
    partial_result: Mapping
    nested_failure: object = None
    execution_state: str = 'incomplete'
    engineering_approval: str = 'not_evaluated'

    def __post_init__(self):
        if type(self.operation) is not str or self.operation not in P['plans'] or type(self.phase) is not str or (not self.phase):
            raise ValueError('Joining failure requires an operation/phase')
        if any((type(value) is not str for value in (self.execution_state, self.engineering_approval))) or self.execution_state != 'incomplete' or self.engineering_approval != 'not_evaluated':
            raise ValueError('Joining failure cannot approve qualification')
        if not isinstance(self.arguments, Mapping) or any((type(key) is not str for key in self.arguments)):
            raise ValueError('Joining failure argument names require native text')
        if any((not isinstance(getattr(self, name), (tuple, list)) for name in ('native_calls', 'acquired_sources', 'completed_subreviews'))):
            raise ValueError('Joining failure traces require explicit native inventories')
        if any((not isinstance(row, JoiningNativeCall) for row in self.native_calls)):
            raise ValueError('Invalid joining native call')
        if any((not isinstance(row, SourceRef) for row in self.acquired_sources)):
            raise ValueError('Invalid joining source reference')
        for name in ('arguments', 'partial_result'):
            object.__setattr__(self, name, SourceSnapshot(getattr(self, name)))
        for name in ('native_calls', 'acquired_sources'):
            object.__setattr__(self, name, tuple(getattr(self, name)))
        object.__setattr__(self, 'completed_subreviews', tuple((SourceSnapshot(row) for row in self.completed_subreviews)))

def proof_rows(links, result, inputs, *, handler=None, candidate_ids=None, include_review_values=True, review_clause=None, legacy=False):
    """Bind the actual check/field, retaining inactive and unknown conditions."""
    rows = {}
    for link in links:
        if handler is not None and link['entry_point'] != handler:
            continue
        if candidate_ids is not None and link['id'] not in candidate_ids:
            continue
        if link.get('kind', inputs.get('kind')) != inputs.get('kind'):
            continue
        if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
            continue
        group = link['result_group']
        names = link['result_fields']
        matched = None
        calculated = None
        if group in ('checks', 'findings', 'check'):
            if group == 'check':
                if legacy:
                    continue
                items = () if result.get('check') is None else (result['check'],)
            else:
                items = result.get(group, ())
            eligible = tuple((item for item in items if link.get('check_clause') is None or getattr(item, 'clause_id', getattr(item, 'clause', None)) == link['check_clause']))
            matched = tuple((item for field in names for item in eligible if getattr(item, 'field', getattr(item, 'requirement', None)) == field)) if names else eligible
            if not matched:
                continue
        elif group == 'review' and include_review_values and (result.get('review') is not None) and (link.get('check_clause') is None or link['check_clause'] == review_clause):
            review = result['review']
            calculated = {name: review[name] if isinstance(review, Mapping) else getattr(review, name) for name in names} if names else {'review': review}
        else:
            continue
        row = rows.setdefault(link['id'], {'requirement': deepcopy(P['candidate_rows'][link['id']])})
        if matched is not None:
            if group == 'check':
                row[group] = matched[0]
            else:
                row[group] = (*row.get(group, ()), *matched)
        if calculated is not None:
            row.setdefault('calculated_values', {}).update(calculated)
    return list(rows.values())

def proof_projection(result):
    return {key: value for key, value in result.items() if key in ('checks', 'findings', 'check', 'review', 'source_lines')}

class JoiningFrame:

    def __init__(self, backend, operation, arguments):
        self.backend = backend
        self.operation = operation
        self.arguments = arguments
        self.binding = SourceBinding(backend, operation)
        self.calls = []
        self.children = []
        self.manifest = []
        self.proofs = []
        self.seen = set()
        self.partial = {}
        self.phase = 'wrapper_input_validation'
        if backend.edition != P['edition'] or backend.sha256 != P['document_sha256']:
            self.fail('JOINING_RELEASE_UNSUPPORTED', 'Only the explicit B31.12-2014 source profile is supported', 'document', str(backend.edition))

    @property
    def primary_handler_name(self):
        name = P['plans'][self.operation]['native']
        if name is None:
            raise ValueError('A joining parent has no direct native handler')
        return name

    def sync(self):
        if self.calls or self.children:
            self.binding.calculated({**self.partial, 'joining_native_calls': tuple(self.calls), 'joining_completed_subreviews': tuple(self.children)})

    def fail(self, code, detail, dataset, scope):
        self.sync()
        self.binding.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)

    def read(self, function, dataset, scope):
        self.phase = 'source_lookup:' + dataset + ':' + scope
        self.sync()
        return self.binding.read(function, stage='source_lookup', dataset=dataset, scope=scope)

    def checked(self, kind, scope, payload, expected, lines=None):
        self.phase = 'source_validation:' + kind + ':' + scope
        if sha(payload) != expected:
            self.fail('JOINING_SOURCE_PROFILE', 'Required source is missing, changed or incomplete', kind, scope)
        key = (kind, scope)
        if key not in self.seen:
            ref = None
            if lines is not None:
                self.binding.lines(lines, dataset=kind, scope=scope)
                ref = self.binding.refs[-1]
            self.manifest.append(dict(dataset=kind, scope=scope, source_payload_sha256=expected, source_ref=ref))
            self.seen.add(key)
        self.sync()
        return deepcopy(payload)

    def clause(self, label):
        if label not in P['clause_sha256']:
            self.fail('JOINING_CLAUSE_UNSUPPORTED', 'Clause is outside the joining profile', 'clause_spans', label)
        value = self.read(lambda: self.backend.clause(label), 'clause_spans', label)
        return self.checked('clause_spans', label, value, P['clause_sha256'][label], value.get('lines') if isinstance(value, Mapping) else None)

    def candidate(self, identifier):
        if identifier not in P['candidate_rows']:
            self.fail('JOINING_CANDIDATE_UNSUPPORTED', 'Candidate is outside the joining profile', 'requirements', identifier)
        self.phase = 'source_lookup:requirements:' + identifier
        self.sync()
        row = self.binding.unique(lambda: self.backend.requirements(candidate_id=identifier), dataset='requirements', scope=identifier)
        if sha(row) != sha(P['candidate_rows'][identifier]):
            self.fail('JOINING_CANDIDATE_PROFILE', 'Candidate payload differs', 'requirements', identifier)
        lines = [{**position, 'clause_label': row['clause_id'], 'search_text': row['raw_text']} for position in row['sources']]
        return self.checked('requirements', identifier, row, sha(P['candidate_rows'][identifier]), lines)

    def links(self):
        rows = self.read(lambda: list(self.backend._records('requirement_rule_links')), 'requirement_rule_links', self.operation)
        selected = [row for row in rows if isinstance(row, Mapping) and row.get('wrapper') == self.operation]
        expected = P['rule_links'][self.operation]
        if sorted(map(sha, selected)) != sorted(map(sha, expected)):
            self.fail('JOINING_REQUIRED_LINKS', 'Required link inventory/selectors differ', 'requirement_rule_links', self.operation)
        self.checked('requirement_rule_links', self.operation, expected, sha(expected))
        for identifier in sorted({row['id'] for row in expected}):
            self.candidate(identifier)
        return selected

    def native(self, name, function, *args, **kwargs):
        self.phase = 'native_input_validation:' + name
        self.sync()
        bound = signature(function).bind(*args, **kwargs)
        bound.apply_defaults()
        self.phase = 'native_calculation:' + name
        result = function(*args, **kwargs)
        self.calls.append(JoiningNativeCall(name, bound.arguments, result))
        self.partial['last_native_result'] = self.calls[-1].result
        self.phase = 'wrapper_assembly'
        self.sync()
        return result

    def source(self, name, *args, **kwargs):
        if name == 'clause':
            return self.clause(*args, **kwargs)
        if name == 'fabrication_test_routes':
            kind = args[0] if args else kwargs.get('test_kind')
            expected = [row for row in P['routes'] if kind is None or row['test_kind'] == kind]
            rows = self.read(lambda: self.backend.fabrication_test_routes(*args, **kwargs), 'gr310_test_routes', str(kind))
            if sha(rows) != sha(expected):
                self.fail('JOINING_TEST_ROUTES', 'Selected route inventory or payload differs', 'gr310_test_routes', str(kind))
            for row in rows:
                self.checked('gr310_test_routes', row['test_kind'], row, sha(row), row['source_lines'])
            return rows
        if name == 'requirements':
            if args or set(kwargs) != {'clause_id'} or kwargs['clause_id'] not in P['query_candidates']:
                self.fail('JOINING_REQUIREMENT_QUERY', 'Unsupported joining candidate query', 'requirements', str(kwargs))
            label = kwargs['clause_id']
            rows = self.read(lambda: self.backend.requirements(**kwargs), 'requirements', label)
            expected = [self.candidate(identifier) for identifier in P['query_candidates'][label]]
            if sha(rows) != sha(expected):
                self.fail('JOINING_REQUIREMENT_QUERY', 'Candidate query inventory differs', 'requirements', label)
            return rows
        if name == '_linked_rule_evidence':
            return self.proof(*args, **kwargs)
        if name in P['plans']:
            return self.child(getattr(self.backend, name), *args, **kwargs)
        self.fail('JOINING_SOURCE_QUERY', 'Unsupported joining source query', 'joining_sources', name)

    def child(self, function, *args, **kwargs):
        name = getattr(function, '__name__', 'selected_joining_child')
        self.phase = 'subreview:' + name
        self.sync()
        result = function(*args, **kwargs)
        if not isinstance(result, Mapping) or result.get('joining_operation') not in P['plans']:
            self.fail('JOINING_CHILD_RESULT', 'Child returned no joining execution contract', 'joining_sources', name)
        name = result['joining_operation']
        self.children.append(deepcopy(result))
        self.binding.refs.extend(result['source_refs'])
        self.manifest.append(dict(dataset='completed_subreview', scope=name, source_payload_sha256=sha(result), source_refs=result['source_refs']))
        self.partial['last_completed_subreview'] = result
        self.sync()
        return result

    def proof(self, wrapper, handler, result, inputs, **options):
        if wrapper != self.operation:
            self.fail('JOINING_PROOF_WRAPPER', 'Proof wrapper differs from actual execution', 'requirement_rule_links', wrapper)
        inputs = {name: inputs[name] for name in sorted(inputs)}
        links = self.links()
        projection = proof_projection(result)
        normalized = dict(options)
        if normalized.get('candidate_ids') is not None:
            normalized['candidate_ids'] = tuple(sorted(normalized['candidate_ids']))
        expected = proof_rows(links, projection, inputs, handler=handler, legacy=True, **normalized)
        actual = self.read(lambda: self.backend._linked_rule_evidence(wrapper, handler, base_result(result), inputs, **options), 'bound_rule_evidence', wrapper)
        if sha(actual) != sha(expected):
            self.fail('JOINING_BOUND_PROOF', 'Bound findings/candidates differ from acquired inventory', 'bound_rule_evidence', wrapper)
        self.proofs.append(dict(handler=handler, result=deepcopy(projection), inputs=deepcopy(inputs), options=normalized, rows=deepcopy(actual)))
        return actual

    def finish(self, result):
        self.partial = base_result(result)
        self.sync()
        self.phase = 'required_source_inventory'
        self.clause(P['plans'][self.operation]['clause'])
        self.links()
        rows = self.read(lambda: [row for row in self.backend.rule_api_links() if row.get('wrapper') == self.operation], 'published_api_links', self.operation)
        if sorted(map(sha, rows)) != sorted(map(sha, P['published_links'][self.operation])):
            self.fail('JOINING_PUBLISHED_LINKS', 'Published API/selector inventory differs', 'published_api_links', self.operation)
        self.checked('published_api_links', self.operation, P['published_links'][self.operation], sha(P['published_links'][self.operation]))
        inherited = [row for child in self.children for row in child['rule_evidence']]
        legacy = [row for proof in self.proofs for row in proof['rows']]
        if 'rule_evidence' in self.partial and sha(self.partial['rule_evidence']) != sha([*inherited, *legacy]):
            self.fail('JOINING_RESULT_PROOF', 'Returned proof differs from executed helper/subreview', 'bound_rule_evidence', self.operation)
        inputs = flat_arguments(self.arguments, self.operation)
        handler = self.calls[-1].name if self.calls else self.children[-1]['joining_native_calls'][-1].name if self.children else None
        own = proof_rows(P['rule_links'][self.operation], self.partial, inputs, handler=handler, candidate_ids=P['query_candidates']['IP-9.6.2'] if self.operation == 'review_ip_construction_joining_material' else None)
        self.partial['rule_evidence'] = [*inherited, *own]
        value = {**self.partial, 'joining_operation': self.operation, 'joining_arguments': deepcopy(self.arguments), 'joining_native_calls': tuple(self.calls), 'joining_completed_subreviews': tuple(self.children), 'joining_source_manifest': tuple(self.manifest), 'joining_proof_bindings': tuple(self.proofs), 'source_refs': tuple(self.binding.refs), 'joining_evaluation_scope': 'actual_wrapper_execution_and_sources', 'joining_record_authority': 'not_authenticated', 'full_joining_qualification': 'not_evaluated'}
        self.phase = 'result_validation'
        validate_result(self.operation, value, self.binding.release)
        return value

    def failure(self, nested):
        self.sync()
        return JoiningAssemblyFailure(self.operation, self.phase, self.arguments, tuple(self.calls), tuple(self.children), tuple(self.binding.refs), self.partial, nested)

def current_joining():
    return _CURRENT.get()

def joining_review(function):
    operation = function.__name__
    _WRAPPERS[operation] = function

    @wraps(function)
    def evaluate(self, *args, **kwargs):
        arguments, values = call_arguments(operation, args, kwargs)
        frame = JoiningFrame(self, operation, arguments)
        token = _CURRENT.set(frame)
        try:
            return frame.finish(function(self, *deepcopy(args), **deepcopy(values)))
        except Exception as error:
            previous = getattr(error, 'b3112_joining_failure', getattr(error, 'failure', None))
            error.b3112_joining_failure = frame.failure(previous)
            raise
        finally:
            _CURRENT.reset(token)
    return evaluate

def selected_child(operation, arguments):
    values = flat_arguments(arguments, operation)
    if operation == 'review_ip_construction_joining':
        return ('GR-3.2', 'review_joining_construction_basis', dict(values, part='IP'))
    if operation == 'evaluate_ip_construction_joining':
        selector = values.pop('operation')
        label, child = IP_ROUTES[selector]
        if selector == 'qualification':
            values['part'] = 'IP'
        return (label, child, values)
    if operation == 'review_ip_construction_joining_material':
        kind = values.pop('kind')
        label, child = MATERIAL_ROUTES[kind]
        return (label, child, values)
    return None

def validate_result(operation, result, release):
    """Rebuild the exact native/proof/source projection without running I/O."""
    if operation not in P['plans'] or not isinstance(result, Mapping) or (not META <= result.keys()):
        raise ValueError('Joining execution metadata is missing')
    if result['joining_operation'] != operation or result['joining_evaluation_scope'] != 'actual_wrapper_execution_and_sources' or result['joining_record_authority'] != 'not_authenticated' or (result['full_joining_qualification'] != 'not_evaluated'):
        raise ValueError('Joining result cannot approve record authority or full qualification')
    arguments = result['joining_arguments']
    values = flat_arguments(arguments, operation)
    plan = P['plans'][operation]
    calls = result['joining_native_calls']
    children = result['joining_completed_subreviews']
    actual = base_result(result)
    if not isinstance(calls, tuple) or not isinstance(children, tuple):
        raise ValueError('Joining call/subreview inventory requires tuples')
    if any((not isinstance(row, JoiningNativeCall) for row in calls)) or any((not isinstance(row, Mapping) for row in children)):
        raise ValueError('Joining call/subreview inventory has invalid entry types')
    child = selected_child(operation, arguments)
    if child:
        label, child_operation, child_inputs = child
        if calls or len(children) != 1:
            raise ValueError('Joining parent must contain exactly its selected child')
        validate_result(child_operation, children[0], release)
        child_args, _ = call_arguments(child_operation, (), child_inputs)
        if sha(child_args) != sha(children[0]['joining_arguments']):
            raise ValueError('Joining child arguments differ from selected route')
        child_base = base_result(children[0])
        if operation == 'review_ip_construction_joining':
            from .ip34_design_evidence import Finding
            finding = next((row for row in child_base['findings'] if row.field == 'gr_requirements_applied'))
            expected = {'findings': child_base['findings'], 'construction_findings': (Finding('gr_requirements_applied', 'IP-9.6.1', finding.status, _piping_reference_rc3('rc3:b3112.joining_sources:344:141')),)}
        else:
            expected = {key: value for key, value in child_base.items() if key not in ('source_lines', 'rule_evidence')}
        sources = actual['source_lines']
        if not isinstance(sources, Mapping) or set(sources) != {plan['clause'], label} or sha(sources[label]) != sha(child_base['source_lines']) or (sha(sources[plan['clause']]) != P['selected_line_sha256'][operation]):
            raise ValueError('Joining referral source projection differs from selected child')
        expected['source_lines'] = sources
    else:
        if children:
            raise ValueError('A joining leaf cannot claim unrelated subreviews')
        expected_names = [plan['native']] if operation != 'review_backing_ring' or values.get('material') != 'ferrous' else ['review_backing_ring_sulfur', plan['native']]
        if [row.name for row in calls] != expected_names:
            raise ValueError('Joining actual native function/cardinality differs')
        rebuilt = []
        for call in calls:
            if not isinstance(call, JoiningNativeCall):
                raise ValueError('Invalid joining native call')
            function = getattr(import_module(P['native_modules'][call.name]), call.name)
            native_inputs = dict(values)
            if operation == 'review_consumable_insert':
                native_inputs.pop('insert_geometry', None)
            if call.name == 'review_backing_ring_sulfur':
                native_inputs = {'sulfur_percent': values.get('sulfur_percent')}
            if operation == 'review_brazing_filler_material':
                native_inputs['brazing'] = True
            if operation == 'review_fabrication_test':
                route = next((row for row in P['routes'] if row['test_kind'] == values['test_kind']))
                native_inputs = {'test_kind': values['test_kind'], 'evidence': values.get('evidence'), 'route': route}
            bound = signature(function).bind(**native_inputs)
            bound.apply_defaults()
            if sha(bound.arguments) != sha(call.arguments):
                raise ValueError('Joining native input differs from invocation')
            native = function(**dict(call.arguments))
            rebuilt.append(native)
            if sha(native) != sha(call.result):
                raise ValueError('Joining native result differs from its inputs')
        expected = dict(rebuilt[-1]) if plan['field'] is None else {plan['field']: rebuilt[-_piping_reference_rc3('rc3:b3112.joining_sources:369:89')]}
        if operation == 'review_backing_ring' and len(rebuilt) == 2:
            expected['review'] = rebuilt[0]
        if operation == 'review_mechanized_welding_variables':
            expected['guidance_reference'] = 'A-3.1.2'
        if operation == 'review_fabrication_test':
            expected['route_evidence'] = next((row for row in P['routes'] if row['test_kind'] == values['test_kind']))
            expected_source = sha(expected['route_evidence']['source_lines'])
        else:
            expected_source = P['selected_line_sha256'][operation]
        if sha(actual['source_lines']) != expected_source:
            raise ValueError('Joining positioned output source differs')
        expected['source_lines'] = actual['source_lines']
        if operation == 'review_consumable_insert' and values.get('insert_geometry') is not None:
            from .insert_figure_geometry import KEY, stored_review
            expected[KEY] = stored_review(values['insert_geometry'], release)
    inherited = [row for item in children for row in item['rule_evidence']]
    expected['rule_evidence'] = [*inherited, *proof_rows(P['rule_links'][operation], expected, values, handler=P['plans'][child[_piping_reference_rc3('rc3:b3112.joining_sources:383:33')]]['native'] if child else plan['native'], candidate_ids=P['query_candidates']['IP-9.6.2'] if operation == 'review_ip_construction_joining_material' else None)]
    if not same_fields(expected, actual):
        raise ValueError('Joining output differs from native/subreview projection')
    proofs = result['joining_proof_bindings']
    if not isinstance(proofs, tuple) or len(proofs) != (1 if operation in LEGACY_PROOF else 0):
        raise ValueError('Joining executed proof helper inventory differs')
    for proof in proofs:
        handler = P['plans'][child[1] if child else operation]['native']
        positioned = dict(proof_projection(expected))
        if not child:
            positioned['source_lines'] = {plan['clause']: expected['source_lines']}
        if proof['handler'] != handler or not same_fields(proof['result'], positioned):
            raise ValueError('Joining bound proof projection differs')
        proof_inputs = dict(values)
        if operation == 'review_brazing_filler_material':
            proof_inputs['brazing'] = True
        if operation == 'review_fabrication_test':
            proof_inputs = {'test_kind': values['test_kind']}
        if not same_fields(proof_inputs, proof['inputs']):
            raise ValueError('Joining bound proof selectors differ')
        options = proof['options']
        allowed = {'include_review_values', 'review_clause', 'candidate_ids'}
        if not set(options) <= allowed or options.get('review_clause') is not None:
            raise ValueError('Joining proof options differ')
        expected_review = operation == 'review_backing_ring' and values.get('material') == 'ferrous'
        if options.get('include_review_values', False) is not expected_review:
            raise ValueError('Joining proof review mode differs')
        ids = tuple(P['query_candidates']['IP-9.6.2']) if operation == 'review_ip_construction_joining_material' else None
        if options.get('candidate_ids') != ids:
            raise ValueError('Joining proof candidate restriction differs')
        if sha(proof['rows']) != sha(proof_rows(P['rule_links'][operation], positioned, proof_inputs, handler=handler, legacy=True, **options)):
            raise ValueError('Joining bound proof rows differ')
    seen = set()
    refs = []
    for entry in result['joining_source_manifest']:
        kind = entry['dataset']
        scope = entry['scope']
        key = (kind, scope)
        if key in seen:
            raise ValueError('Duplicate joining source manifest entry')
        seen.add(key)
        if kind == 'completed_subreview':
            if not child or scope != child[1] or entry['source_payload_sha256'] != sha(children[0]) or (sha(entry['source_refs']) != sha(children[0]['source_refs'])):
                raise ValueError('Joining subreview manifest differs')
            refs.extend(entry['source_refs'])
            continue
        if kind == 'clause_spans':
            pinned = P['clause_sha256'][scope]
        elif kind == 'requirements':
            pinned = sha(P['candidate_rows'][scope])
        elif kind == 'requirement_rule_links':
            pinned = sha(P['rule_links'][operation])
        elif kind == 'published_api_links':
            pinned = sha(P['published_links'][operation])
        elif kind == 'gr310_test_routes':
            pinned = sha(next((row for row in P['routes'] if row['test_kind'] == scope)))
        else:
            raise ValueError('Unknown joining source manifest dataset')
        if entry['source_payload_sha256'] != pinned:
            raise ValueError('Joining source manifest payload differs')
        ref = entry['source_ref']
        positioned_kind = kind in ('clause_spans', 'requirements', 'gr310_test_routes')
        if positioned_kind:
            if not isinstance(ref, SourceRef) or dict(ref.release) != dict(release):
                raise ValueError('Joining source reference release differs')
            shape = sha({member.name: getattr(ref, member.name) for member in fields(ref) if member.name != 'release'})
            if shape != P['source_ref_shapes'].get(kind + ':' + scope):
                raise ValueError('Joining source reference position differs')
            refs.append(ref)
        elif ref is not None:
            raise ValueError('Unpositioned joining inventory claimed a source reference')
    required = {('clause_spans', plan['clause']), ('requirement_rule_links', operation), ('published_api_links', operation)}
    required.update((('requirements', row['id']) for row in P['rule_links'][operation]))
    if child:
        required.add(('completed_subreview', child[_piping_reference_rc3('rc3:b3112.joining_sources:430:55')]))
    if operation == 'review_fabrication_test':
        required.add(('gr310_test_routes', values['test_kind']))
    if operation == 'review_ip_construction_joining_material':
        required.update((('requirements', identifier) for identifier in P['query_candidates']['IP-9.6.2']))
    if required != seen or sha(tuple(refs)) != sha(result['source_refs']):
        raise ValueError('Joining required source manifest/reference inventory is incomplete or extraneous')

def validate_stored_case(case, release, project_id=None):
    operation = case.get('wrapper')
    if operation not in P['plans']:
        return
    result = case.get('result')
    arguments, _ = call_arguments(operation, case['args'], case['inputs'])
    if not isinstance(result, Mapping) or sha(arguments) != sha(result.get('joining_arguments')):
        raise ValueError('Stored joining invocation differs')
    validate_result(operation, result, release)

def joining_pending(result):
    if not isinstance(result, Mapping) or result.get('joining_operation') not in P['plans']:
        return ()
    pending = ('joining_record_authority_not_authenticated', 'full_joining_qualification_not_evaluated', 'project_qualification_evidence_not_bound', 'all_atomic_joining_requirements_not_evaluated')
    geometry = result.get('insert_geometry_review')
    if isinstance(geometry, Mapping):
        pending = tuple(dict.fromkeys((*pending, *geometry.get('pending', ()))))
    return pending
