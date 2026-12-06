"""Staged material source reads and actual native-call capture for 19 wrappers."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import fields
from inspect import signature
from types import SimpleNamespace
from .material_profile import PROFILE as P
from .material_runtime import MaterialNativeCall, MaterialAssessment, MaterialAssemblyFailure
from .provenance import provenance_sha256 as sha
from .source_binding import SourceBinding
from .source_binding import SourceRef
from .charpy_sources import positioned_table_lines

def proof_rows(links, candidates, result, inputs, *, include_review_values=False, review_clause=None):
    evidence = {}
    for link in links:
        if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
            continue
        if 'kind' in link and inputs.get('kind') != link['kind']:
            continue
        identifier = link['id']
        group = link['result_group']
        fields = link['result_fields']
        matched = ()
        values = None
        if group in ('checks', 'findings'):
            eligible = tuple((row for row in result.get(group, ()) if link.get('check_clause') is None or getattr(row, 'clause_id', getattr(row, 'clause', None)) == link['check_clause']))
            matched = tuple((row for field in fields for row in eligible if getattr(row, 'field', getattr(row, 'requirement', None)) == field)) if fields else eligible
            if not matched:
                continue
        elif group == 'review' and include_review_values and (link.get('check_clause') is None or link['check_clause'] == review_clause):
            values = {field: getattr(result['review'], field) for field in fields} if fields else {'review': result['review']}
        elif group == 'limits' and group in result:
            value = {field: result[group][field] for field in fields if field in result[group]} if fields else result[group]
            if fields and (not value):
                continue
            values = {group: value}
        else:
            continue
        row = evidence.setdefault(identifier, {'requirement': candidates[identifier]})
        if matched:
            row[group] = (*row.get(group, ()), *matched)
        if values is not None:
            row.setdefault('calculated_values', {}).update(values)
    return list(evidence.values())

class MaterialFrame:

    def __init__(self, source, operation, arguments, context, records):
        self.backend = source
        self.operation = operation
        self.arguments = arguments
        self.context = context
        self.records = tuple(records)
        self.binding = SourceBinding(source, operation)
        self.phase = 'wrapper_input_validation'
        self.calls = []
        self.subreviews = []
        self.partial = {}
        self.manifest = []
        self.cache = {}
        self.proofs = []
        if source.edition != 'B31.12-2014':
            self.fail('MATERIAL_EDITION_UNSUPPORTED', 'Only the explicit 2014 profile is supported', 'material_sources', str(source.edition))

    def sync(self):
        self.partial.update(material_context=self.context, material_arguments=self.arguments, material_records=self.records, native_calls=tuple(self.calls), completed_subreviews=tuple(self.subreviews), source_refs=tuple(self.binding.refs), material_source_manifest=tuple(self.manifest))
        if self.calls or self.subreviews:
            self.binding.calculated(self.partial)

    def fail(self, code, detail, dataset, scope):
        self.sync()
        self.binding.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)

    def read(self, operation, *, dataset, scope):
        self.phase = 'source_lookup:' + dataset + ':' + scope
        self.sync()
        return self.binding.read(operation, stage='source_lookup', dataset=dataset, scope=scope)

    def checked(self, kind, scope, payload, expected, *, filters=None, lines=None):
        self.phase = 'source_validation:' + kind + ':' + scope
        actual = self.binding.read(lambda: sha(payload), stage='source_validation', dataset=kind, scope=scope)
        if actual != expected:
            self.fail('MATERIAL_SOURCE_PROFILE', 'Required source is empty, changed or incomplete', kind, scope)
        key = (kind, scope, sha({} if filters is None else filters))
        if key not in self.cache:
            if lines is not None:
                self.binding.lines(lines, dataset=kind, scope=scope)
            self.manifest.append(dict(dataset=kind, scope=scope, filters={} if filters is None else deepcopy(filters), source_payload_sha256=actual, source_ref=self.binding.refs[-1] if lines is not None else None, qualification='local_extraction_profile_not_engineering_approval'))
        self.cache[key] = deepcopy(payload)
        self.sync()
        return deepcopy(payload)

    def clause(self, label):
        row = self.read(lambda: self.backend.clause(label), dataset='clause_spans', scope=label)
        if label not in P['clause_full_sha256']:
            self.fail('MATERIAL_CLAUSE_UNSUPPORTED', 'Clause is outside this material profile', 'clause_spans', label)
        if not isinstance(row, Mapping):
            self.fail('MATERIAL_CLAUSE_SHAPE', 'Clause must be a mapping', 'clause_spans', label)
        lines = row.get('lines')
        if not isinstance(lines, (list, tuple)):
            self.fail('MATERIAL_CLAUSE_SHAPE', 'Clause requires positioned lines', 'clause_spans', label)
        selected = [line for line in lines if label != 'GR-2.1' or line.get('clause_label') == label]
        return self.checked('clause_spans', label, row, P['clause_full_sha256'][label], lines=selected)

    def candidate(self, identifier):
        if identifier not in P['candidates']:
            self.fail('MATERIAL_CANDIDATE_UNSUPPORTED', 'Candidate is outside the material profile', 'requirements', identifier)
        self.phase = 'source_lookup:requirements:' + identifier
        self.sync()
        row = self.binding.unique(lambda: self.backend.requirements(candidate_id=identifier), dataset='requirements', scope=identifier)
        if not isinstance(row.get('sources'), (tuple, list)) or any((not isinstance(position, Mapping) for position in row['sources'])):
            self.fail('MATERIAL_CANDIDATE_SHAPE', 'Required candidate positions are invalid', 'requirements', identifier)
        lines = [{**position, 'clause_label': row.get('clause_id'), 'search_text': row.get('raw_text')} for position in row.get('sources', ())] if isinstance(row, Mapping) else []
        return self.checked('requirements', identifier, row, sha(P['candidates'][identifier]), lines=lines)

    def table(self, label):
        rows = self.read(lambda: self.backend.table(label), dataset='table_fragments', scope=label)
        self.checked('table_fragments', label, rows, P['tables'][label])
        key = ('positioned_table', label)
        if key not in self.cache:
            self.binding.lines(positioned_table_lines(rows, label), dataset='table_fragments', scope=label, required_labels=(label,))
            self.cache[key] = self.binding.refs[-1]
            self.manifest.append(dict(dataset='positioned_table', scope=label, filters={}, source_payload_sha256=P['tables'][label], source_ref=self.binding.refs[-1], qualification='positioned_table_only'))
            self.sync()
        return rows

    def dataset(self, name, **filters):
        expected = [row for row in P['datasets'][name] if all((row.get(key) == value for key, value in filters.items()))]
        rows = self.read(lambda: list(self.backend._records(name, **filters)), dataset=name, scope=name)
        return self.checked(name, name, rows, sha(expected), filters=filters)

    def links(self):
        rows = self.read(lambda: list(self.backend._records('requirement_rule_links')), dataset='requirement_rule_links', scope=self.operation)
        selected = [row for row in rows if isinstance(row, Mapping) and row.get('wrapper') == self.operation]
        expected = P['rule_links'][self.operation]
        if sorted((sha(row) for row in selected)) != sorted((sha(row) for row in expected)):
            self.fail('MATERIAL_REQUIRED_LINKS', 'Required link inventory or selectors differ', 'requirement_rule_links', self.operation)
        self.checked('requirement_rule_links', self.operation, selected, sha(expected))
        return selected

    def native(self, name, function, *args, **kwargs):
        self.phase = 'native_input_validation:' + name
        self.sync()
        bound = signature(function).bind(*args, **kwargs)
        bound.apply_defaults()
        values = bound.arguments
        if name in ('review_material_pressure', 'review_material_use'):
            if sha(values['row']) not in {row['sha256'] for row in P['material_rows']}:
                self.fail('MATERIAL_NATIVE_ROW', 'Native calculation row differs from the declared material profile', 'material_index', name)
        if name == 'review_reduced_minimum' and sha(values['curve']) != sha(P['datasets']['gr_stress_ratio_curve'][0]):
            self.fail('MATERIAL_NATIVE_CURVE', 'Native curve differs from acquired profile', 'gr_stress_ratio_curve', name)
        if name in ('review_column_a_weld_qualification', 'review_manufacturing_weld_impact', 'review_carbon_steel_general_minimum') and values.get('limits') != _piping_reference('b3112.material_sources:114:157'):
            self.fail('MATERIAL_NATIVE_LIMITS', _piping_reference_rc3('rc3:b3112.material_sources:117:47'), 'material_native_inputs', name)
        self.phase = 'native_calculation:' + name
        result = function(*args, **kwargs)
        self.calls.append(MaterialNativeCall(name, values, result))
        self.partial['last_native_result'] = self.calls[-1].result
        self.phase = 'wrapper_assembly'
        self.sync()
        return result

    def source(self, name, *args, **kwargs):
        self.phase = 'source_read:' + name
        self.sync()
        if name == 'clause':
            return self.clause(*args, **kwargs)
        if name == 'requirements':
            identifier = kwargs.get('candidate_id')
            if identifier is None:
                self.fail('MATERIAL_REQUIREMENT_QUERY', 'Material direct lookup requires an explicit candidate ID', 'requirements', str(kwargs))
            return [self.candidate(identifier)]
        if name == '_linked_rule_evidence':
            return self.proof(*args, **kwargs)
        if name == '_ip_joint_findings':
            findings = args[0]
            expected = {}
            for clause, page in dict.fromkeys(((row.clause.split('(')[_piping_reference_rc3('rc3:b3112.material_sources:133:68')], row.pdf_page) for row in findings)):
                expected.setdefault(clause, []).extend((line for line in self.clause(clause)['lines'] if line['pdf_page'] == page))
            actual = self.read(lambda: self.backend._ip_joint_findings(findings), dataset='clause_finding_sources', scope=self.operation)
            if sha(actual) != sha({'findings': findings, 'source_lines': expected}):
                self.fail('MATERIAL_FINDING_SOURCE', 'Finding source projection differs from acquired clauses', 'clause_finding_sources', self.operation)
            return actual
        getters = _piping_reference('b3112.material_sources:136:16')
        if name in getters:
            dataset, filter_name = getters[name]
            filters = {}
            if filter_name:
                value = args[0] if args else kwargs.get(filter_name)
                if value is not None:
                    filters[filter_name] = value
            expected = self.dataset(dataset, **filters)
            actual = self.read(lambda: getattr(self.backend, name)(*args, **kwargs), dataset=dataset, scope=name)
            value = expected[0] if name == 'stress_ratio_curve' else expected
            if sha(actual) != sha(value):
                self.fail('MATERIAL_GETTER_PROFILE', 'Getter result differs from its acquired dataset', dataset, name)
            return actual
        if name == 'figure':
            label = args[0] if args else kwargs['label']
            row = self.read(lambda: self.backend.figure(label), dataset='figure_index', scope=label)
            return self.checked('figure_index', label, row, P['figures'][label])
        if name == 'material_index':
            from .snapshot import Snapshot
            parameters = signature(Snapshot.material_index).bind(self.backend, *args, **kwargs)
            parameters.apply_defaults()
            values = parameters.arguments
            filters = {key: values[key] for key in ('part', 'organization', 'specification', 'grade', 'material_class') if values[key] is not None}
            expected = {row['sha256'] for row in P['material_rows'] if all((row['identity'].get(key) == value for key, value in filters.items()))}
            rows = self.read(lambda: self.backend.material_index(*args, **kwargs), dataset='material_index', scope=str(filters))
            if not isinstance(rows, (tuple, list)) or values['include_notes'] is not True or len(rows) != len(expected) or ({sha(row) for row in rows} != expected):
                self.fail('MATERIAL_INDEX_SELECTION', 'Selected material inventory differs or lacks its notes', 'material_index', str(filters))
            self.checked('material_index', str(filters), rows, sha(rows), filters=filters)
            return rows
        if name == 'minimum_temperature_bracket':
            rows = self.dataset('gr_minimum_temperatures')
            notes = self.dataset('gr_minimum_temperature_notes')
            reader = SimpleNamespace(minimum_temperature_table=lambda curve: [deepcopy(row) for row in rows if row['curve'] == curve], minimum_temperature_notes=lambda kind=None: [deepcopy(row) for row in notes if kind is None or row['kind'] == kind])
            from .snapshot import Snapshot
            expected = Snapshot.minimum_temperature_bracket(reader, *args, **kwargs)
            actual = self.read(lambda: self.backend.minimum_temperature_bracket(*args, **kwargs), dataset='gr_minimum_temperatures', scope='bracket')
            if sha(actual) != sha(expected):
                self.fail('MATERIAL_CURVE_BRACKET', 'Assigned curve selection differs from acquired rows', 'gr_minimum_temperatures', 'bracket')
            return actual
        if name == '_records':
            if args != ('requirement_rule_links',):
                self.fail('MATERIAL_RECORD_QUERY', 'Unsupported direct material record query', 'material_sources', str(args))
            expected = [row for row in self.links() if all((row.get(key) == value for key, value in kwargs.items()))]
            actual = self.read(lambda: list(self.backend._records(*args, **kwargs)), dataset='requirement_rule_links', scope=self.operation)
            if sha(actual) != sha(expected):
                self.fail('MATERIAL_RECORD_SELECTION', 'Selected requirement links differ', 'requirement_rule_links', self.operation)
            return iter(actual)
        if name in ('review_gr_charpy', 'review_note_5_tests', '_review_column_weld_exemptions'):
            if name == 'review_gr_charpy':
                from .charpy_evidence import validate_binding
                validate_binding(kwargs.get('charpy_context'), kwargs.get('evidence_records', ()), source_release=self.binding.release, project_id=self.context.project_id if self.context else None, target_id=self.context.target_id if self.context else None)
                child = kwargs.get('charpy_context')
                if child is not None and self.context is not None and (child.revision != self.context.revision or child.assessed_on > self.context.assessed_on):
                    raise ValueError('Material/Charpy subreview revision or assessment date differs')
            if name == 'review_note_5_tests' and kwargs.get('material_context') is not None and (self.context is not None) and (not kwargs['material_context'].same_provenance(self.context)):
                raise ValueError('Nested material context differs')
            result = getattr(self.backend, name)(*args, **kwargs)
            if name != '_review_column_weld_exemptions':
                self.subreviews.append({'operation': name, 'result': deepcopy(result)})
                self.sync()
            return result
        raise ValueError('Unsupported material source port: ' + name)

    def proof(self, wrapper, handler, result, inputs, **options):
        if wrapper != self.operation:
            self.fail('MATERIAL_PROOF_WRAPPER', 'Proof wrapper differs from active material operation', 'requirement_rule_links', wrapper)
        links = [row for row in self.links() if row['entry_point'] == handler]
        candidates = {row['id']: self.candidate(row['id']) for row in links}
        expected = proof_rows(links, candidates, result, inputs, **options)
        actual = self.read(lambda: self.backend._linked_rule_evidence(wrapper, handler, result, inputs, **options), dataset='requirement_rule_links', scope='bound:' + self.operation)
        if sha(actual) != sha(expected):
            self.fail('MATERIAL_BOUND_PROOF', 'Bound candidate findings or condition values differ', 'requirement_rule_links', self.operation)
        self.proofs.append(dict(handler=handler, result=deepcopy(result), inputs=deepcopy(inputs), options=deepcopy(options), rows=deepcopy(actual)))
        self.partial['completed_rule_evidence'] = deepcopy(actual)
        self.sync()
        return actual

    def finish(self, result):
        self.phase = 'result_assembly'
        self.partial.update(deepcopy(dict(result)))
        self.sync()
        plan = P['plans'][self.operation]
        for label in plan.get('clauses', ()):
            self.clause(label)
        for label in plan.get('tables', ()):
            self.table(label)
        if 'table_by_part' in plan:
            self.table(plan['table_by_part'][self.arguments['part']])
        for name in plan.get('datasets', ()):
            self.dataset(name)
        for name in plan.get('figures', ()):
            self.source('figure', name)
        links = self.links()
        for identifier in sorted({row['id'] for row in links}):
            self.candidate(identifier)
        body = self.read(lambda: [row for row in self.backend.rule_api_links() if row.get('wrapper') == self.operation], dataset='body_api_links', scope=self.operation)
        self.checked('body_api_links', self.operation, body, sha(P['body_links'][self.operation]))
        value = deepcopy(dict(result))
        value.update(material_context=self.context, material_arguments=self.arguments, material_records=self.records, native_calls=tuple(self.calls), completed_subreviews=tuple(self.subreviews), source_refs=tuple(self.binding.refs), material_source_manifest=tuple(self.manifest), material_proof_bindings=tuple(self.proofs))
        assessment = MaterialAssessment(self.operation, self.context, self.arguments, self.records, tuple(self.calls), result, tuple(self.binding.refs), tuple(self.manifest))
        value['material_assessment'] = assessment
        value['material_evidence_coverage'] = assessment.coverage()
        return value

    def failure(self, nested=None):
        self.sync()
        return MaterialAssemblyFailure(self.operation, self.phase, self.arguments, self.context, self.records, tuple(self.calls), tuple(self.subreviews), tuple(self.binding.refs), self.partial, nested)
_OUTPUT_FIELDS = _piping_reference('b3112.material_sources:218:15')

def native_projection(operation, result):
    calls = result['native_calls']
    outputs = result['material_assessment'].outputs
    special = _piping_reference('b3112.material_sources:232:12')
    expected_names = special.get(operation, (operation,))
    if {row.name for row in calls} != set(expected_names):
        raise ValueError('Stored material native operation inventory differs')
    for name in expected_names:
        count = sum((row.name == name for row in calls))
        if count not in (_piping_reference('b3112.material_sources:240:25') if operation == 'review_column_b1_weld_qualification' else (_piping_reference_rc3('rc3:b3112.material_sources:230:134'),)):
            raise ValueError('Stored material native call cardinality differs')
    flattened = {}
    for key, value in result['material_arguments'].items():
        if key in ('inputs', 'evidence') and isinstance(value, Mapping):
            flattened.update(value)
        else:
            flattened[key] = value
    derived = _piping_reference('b3112.material_sources:245:12')
    if operation == 'review_listed_low_temperature_use' and 'toughness_table_assessment' in outputs:
        derived = derived | {'column_a_qualified', 'column_b_qualified'}
    for call in calls:
        for name, value in call.arguments.items():
            if name in flattened and name not in derived and (sha(value) != sha(flattened[name])):
                raise ValueError('Stored material native input differs from wrapper invocation: ' + name)
    if operation == 'review_listed_material':
        row = outputs['material']
        arguments = result['material_arguments']
        if any((arguments.get(key) is not None and arguments[key] != row.get(key) for key in ('part', 'organization', 'specification', 'grade', 'material_class'))):
            raise ValueError('Stored material selection differs from requested identity')
    for name in {row.name for row in calls}:
        selected = [row for row in calls if row.name == name]
        if name == 'review_column_a_weld_qualification':
            if not any((sha(dict(row.result)) == sha({key: outputs[key] for key in row.result}) for row in selected)):
                raise ValueError('Stored Column A native result differs')
        elif name == 'review_note_5_tests':
            if not any((sha(dict(row.result)) == sha({key: outputs[key] for key in row.result}) for row in selected)):
                raise ValueError('Stored Note 5 native result differs')
        elif name == 'review_carbon_steel_general_minimum':
            if sha(outputs['checks']) != sha((selected[-_piping_reference_rc3('rc3:b3112.material_sources:253:54')].result,)):
                raise ValueError('Stored carbon steel native check differs')
        elif name in _OUTPUT_FIELDS:
            if not any((sha(outputs[_OUTPUT_FIELDS[name]]) == sha(row.result) for row in selected)):
                raise ValueError('Stored material native output differs: ' + name)
        else:
            raise ValueError('Unexpected material native call in wrapper output')

def proof_projection(operation, result, binding):
    outputs = result['material_assessment'].outputs
    source = binding['result']['source_lines']
    if operation in _piping_reference('b3112.material_sources:271:20'):
        native = {'findings': outputs['findings']}
    elif operation in _piping_reference('b3112.material_sources:272:22'):
        native = {'checks': outputs['checks']}
    elif operation == 'review_serviceability':
        native = {'checks': (*outputs['checks'], outputs['operating_range_check'])}
    elif operation == 'review_column_a_weld_qualification':
        native = dict(next((row.result for row in result['native_calls'] if row.name == operation)))
    elif operation == 'review_below_minimum_rating':
        native = {'limits': outputs['review']}
    elif operation == 'review_note_5_tests':
        native = {'limits': dict(next((row.result for row in result['native_calls'] if row.name == operation)))}
    else:
        native = {'review': outputs['review']}
    native['source_lines'] = source
    if sha(native) != sha(binding['result']):
        raise ValueError('Stored material proof projection differs from native outputs')
    expected_review = operation in ('review_reduced_minimum', 'review_low_temperature_impact')
    if binding['options'].get('include_review_values', False) is not expected_review:
        raise ValueError('Stored material proof review mode differs')
    inputs = binding['inputs']
    if operation == 'review_serviceability':
        listed = next((row.arguments['listed'] for row in result['native_calls'] if row.name == operation))
        if sha(inputs.get('listed')) != sha(listed):
            raise ValueError('Stored material listed selector differs')
    if operation == 'review_reduced_minimum':
        review = outputs['review']
        expected = {'test_applies': review.safeguards_required is not None, 'safeguards_required': review.safeguards_required}
        if sha(inputs) != sha(expected):
            raise ValueError('Stored reduced-temperature selector differs')

def validate_result(operation, result, release):
    from . import gr21_material_pressure, gr21_material_use, gr21_selection_guidance, gr21_serviceability, gr21_stress_ratio, gr21_weld_impact, gr22_auxiliary_materials
    modules = {module.__name__: module for module in (gr21_material_pressure, gr21_material_use, gr21_selection_guidance, gr21_serviceability, gr21_stress_ratio, gr21_weld_impact, gr22_auxiliary_materials)}
    calls = result['native_calls']
    if not isinstance(calls, tuple) or not calls:
        raise ValueError('Material native call inventory is missing')
    for call in calls:
        function = getattr(modules[P['native_modules'][call.name]], call.name)
        bound = signature(function).bind(**dict(call.arguments))
        bound.apply_defaults()
        if sha(bound.arguments) != sha(call.arguments):
            raise ValueError('Stored material native argument schema differs')
        if call.name in ('review_material_pressure', 'review_material_use') and sha(call.arguments['row']) not in {row['sha256'] for row in P['material_rows']}:
            raise ValueError('Stored native material row differs')
        if call.name == 'review_reduced_minimum' and sha(call.arguments['curve']) != sha(P['datasets']['gr_stress_ratio_curve'][0]):
            raise ValueError('Stored native material curve differs')
        if call.name in ('review_column_a_weld_qualification', 'review_manufacturing_weld_impact', 'review_carbon_steel_general_minimum') and sha(call.arguments.get('limits')) != sha(_piping_reference('b3112.material_sources:303:179')):
            raise ValueError('Stored parsed temperature limits differ')
    native_projection(operation, result)
    refs = tuple(result['source_refs'])
    manifest = result['material_source_manifest']
    seen = set()
    manifest_refs = []
    for entry in manifest:
        kind = entry['dataset']
        scope = entry['scope']
        filters = entry['filters']
        value = entry['source_payload_sha256']
        key = (kind, scope, sha(filters))
        if key in seen:
            raise ValueError('Duplicate material source manifest entry')
        seen.add(key)
        if entry['qualification'] not in ('local_extraction_profile_not_engineering_approval', 'positioned_table_only'):
            raise ValueError('Stored source cannot establish qualification')
        if kind == 'clause_spans':
            expected = P['clause_full_sha256'][scope]
        elif kind in ('table_fragments', 'positioned_table'):
            expected = P['tables'][scope]
        elif kind == 'requirements':
            expected = sha(P['candidates'][scope])
        elif kind in P['datasets']:
            expected = sha([row for row in P['datasets'][kind] if all((row.get(name) == v for name, v in filters.items()))])
        elif kind == 'figure_index':
            expected = P['figures'][scope]
        elif kind == 'body_api_links':
            expected = sha(P['body_links'][operation])
        elif kind == 'requirement_rule_links':
            expected = sha(P['rule_links'][operation])
        elif kind == 'material_index':
            expected = sha([result['material_assessment'].outputs['material']])
        else:
            raise ValueError('Unknown material source manifest dataset')
        if value != expected:
            raise ValueError('Stored material source profile differs')
        ref = entry['source_ref']
        if ref is not None:
            if not isinstance(ref, SourceRef) or dict(ref.release) != dict(release):
                raise ValueError('Stored material source reference release differs')
            shape = sha({member.name: getattr(ref, member.name) for member in fields(SourceRef) if member.name != 'release'})
            if shape != P['source_ref_shapes'].get(ref.dataset + ':' + ref.requested_scope):
                raise ValueError('Stored material positioned source differs')
            manifest_refs.append(ref)
    if sha(tuple(manifest_refs)) != sha(refs):
        raise ValueError('Stored material source reference inventory differs')
    plan = P['plans'][operation]
    required = {(kind, label, sha({})) for kind, labels in (('clause_spans', plan.get('clauses', ())), ('table_fragments', plan.get('tables', ())), ('figure_index', plan.get('figures', ()))) for label in labels}
    required.update(((name, name, sha({})) for name in plan.get('datasets', ())))
    required.update((('requirements', identifier, sha({})) for identifier in {row['id'] for row in P['rule_links'][operation]}))
    required.update(((kind, operation, sha({})) for kind in ('body_api_links', 'requirement_rule_links')))
    if 'table_by_part' in plan:
        label = plan['table_by_part'][result['material_arguments']['part']]
        required.add(('table_fragments', label, sha({})))
    if not required <= seen:
        raise ValueError('Stored material required source manifest is incomplete')
    bindings = result['material_proof_bindings']
    outputs = result['material_assessment'].outputs
    if operation == 'review_listed_material':
        if bindings:
            raise ValueError('Listed material uses its explicit note/check bindings')
        expected = []
        part = outputs['material']['part']
        for link in P['rule_links'][operation]:
            if link.get('wrapper_inputs', {}).get('part') != part:
                continue
            for check in outputs[link['result_group']]:
                if (check.note_kind, check.note_label) == (link['note_kind'], link['note_label']):
                    expected.append({'requirement': P['candidates'][link['id']], 'check': check})
        if sha(expected) != sha(outputs['rule_evidence']):
            raise ValueError('Stored listed material note/check proof differs')
    elif operation == 'review_austenitic_weld_impact':
        if bindings:
            raise ValueError('Austenitic route uses structured source rules')
        clause = outputs['review'].clause_id
        expected = [row for row in P['datasets']['gr_weld_impact_rules'] if row['clause_id'] == clause or row['clause_id'].startswith(clause + '(')]
        if sha(expected) != sha(outputs['rule_evidence']):
            raise ValueError('Stored austenitic structured rule selection differs')
    else:
        if not isinstance(bindings, tuple) or len(bindings) != 1:
            raise ValueError('Stored material bound proof inventory differs')
        binding = bindings[0]
        links = [row for row in P['rule_links'][operation] if row['entry_point'] == binding['handler']]
        if not links:
            raise ValueError('Stored material proof handler differs')
        proof_projection(operation, result, binding)
        expected = proof_rows(links, P['candidates'], binding['result'], binding['inputs'], **binding['options'])
        if sha(expected) != sha(binding['rows']) or sha(expected) != sha(outputs['rule_evidence']):
            raise ValueError('Stored material bound findings differ')
        for label, lines in binding['result']['source_lines'].items():
            if any((sha(line) not in P['clause_line_sha256'][label] for line in lines)):
                raise ValueError('Stored material proof source lines differ')
