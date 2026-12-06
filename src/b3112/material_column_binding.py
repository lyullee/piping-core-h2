"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from copy import deepcopy
from inspect import signature
from types import SimpleNamespace
from .material_profile import PROFILE
from .provenance import provenance_sha256 as sha
OPERATIONS = frozenset(_piping_reference('b3112.material_column_binding:9:23'))

def _same_mapping(left, right):
    return sha({k: left[k] for k in sorted(left)}) == sha({k: right[k] for k in sorted(right)})

class _ReplayFrame:

    def __init__(self, result, release, project_id):
        self.result = result
        self.release = release
        self.project_id = project_id
        self.context = result['material_context']
        self.calls = []
        self.subreviews = []
        self.proof_count = 0
        self.proxy = SimpleNamespace()

    def native(self, name, function, *args, **kwargs):
        from .material_runtime import MaterialNativeCall
        bound = signature(function).bind(*args, **kwargs)
        bound.apply_defaults()
        value = function(*args, **kwargs)
        self.calls.append(MaterialNativeCall(name, bound.arguments, value))
        return value

    def source(self, name, *args, **kwargs):
        from .snapshot import Snapshot
        if name == 'requirements':
            return [deepcopy(PROFILE['candidates'][kwargs['candidate_id']])]
        if name == 'clause':
            label = args[0]
            lines = self.result['source_lines'][label]
            if [sha(line) for line in lines] != PROFILE['clause_line_sha256'][label]:
                raise ValueError('Stored material clause differs from the original source profile')
            return dict(lines=deepcopy(lines))
        if name == 'minimum_temperature_notes':
            return deepcopy([r for r in PROFILE['datasets']['gr_minimum_temperature_notes'] if kwargs.get('kind') is None or r['kind'] == kwargs['kind']])
        if name == '_review_column_weld_exemptions':
            return Snapshot._review_column_weld_exemptions(self.proxy, *args, **kwargs)
        if name == 'minimum_temperature_bracket':
            reader = SimpleNamespace(minimum_temperature_table=lambda curve: deepcopy([r for r in PROFILE['datasets']['gr_minimum_temperatures'] if r['curve'] == curve]), minimum_temperature_notes=lambda kind=None: deepcopy([r for r in PROFILE['datasets']['gr_minimum_temperature_notes'] if kind is None or r['kind'] == kind]))
            return Snapshot.minimum_temperature_bracket(reader, *args, **kwargs)
        if name == 'review_gr_charpy':
            from .charpy_evidence import validate_stored_case, validate_binding
            kind = args[0]
            key = _piping_reference('b3112.material_column_binding:64:18')[kind]
            child = self.result.get('exemption_reviews', {}).get(key)
            if child is None and key == '2':
                child = self.result.get('figure_impact_assessment', {}).get('note2_review')
            if child is None:
                raise ValueError('Stored column exemption child is missing')
            validate_binding(kwargs.get('charpy_context'), kwargs.get('evidence_records', ()), source_release=self.release, project_id=self.context.project_id if self.context else None, target_id=self.context.target_id if self.context else None)
            child_context = kwargs.get('charpy_context')
            if child_context is not None and self.context is not None and (child_context.revision != self.context.revision or child_context.assessed_on > self.context.assessed_on):
                raise ValueError('Stored column child context differs from parent')
            validate_stored_case(dict(wrapper='review_gr_charpy', args=(kind,), inputs=kwargs, result=child), self.release, self.project_id)
            self.subreviews.append(dict(operation=name, result=deepcopy(child)))
            return deepcopy(child)
        if name == '_linked_rule_evidence':
            wrapper, handler, computed, inputs = args
            bindings = self.result['material_proof_bindings']
            if len(bindings) != 1:
                raise ValueError('Stored column proof inventory differs')
            binding = bindings[0]
            if wrapper not in OPERATIONS or handler != binding['handler'] or sha(computed) != sha(binding['result']) or (not _same_mapping(inputs, binding['inputs'])) or (sha(kwargs) != sha(binding['options'])):
                raise ValueError('Stored column proof differs from original wrapper replay')
            self.proof_count += 1
            return deepcopy(binding['rows'])
        raise ValueError('Unsupported column replay source port: ' + name)

def validate_stored_case(case, release, project_id):
    operation = case.get('wrapper')
    if operation not in OPERATIONS:
        return
    from .material_runtime import call_frame, _WRAPPERS, _CURRENT, original_outputs, MaterialAssessment
    from collections.abc import Mapping
    if not isinstance(case.get('result'), Mapping) or not isinstance(case['result'].get('material_assessment'), MaterialAssessment):
        raise ValueError('Stored column review requires its complete native material assessment')
    arguments = call_frame(operation, case['args'], case['inputs'])[0]
    values = dict(arguments)
    values.update(values.pop('inputs'))
    result = case['result']
    frame = _ReplayFrame(result, release, project_id)
    token = _CURRENT.set(frame)
    try:
        expected = _WRAPPERS[operation](frame.proxy, **deepcopy(values))
    finally:
        _CURRENT.reset(token)
    if sha(expected) != sha(original_outputs(result)) or sha(tuple(frame.calls)) != sha(result['native_calls']) or sha(tuple(frame.subreviews)) != sha(result['completed_subreviews']) or (frame.proof_count != 1):
        raise ValueError('Stored column result contradicts its original request or nested evidence')
