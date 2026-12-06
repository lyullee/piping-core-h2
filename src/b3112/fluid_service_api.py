"""Staged assembly of all 17 native GR-2.1.4 routes and their sources."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from inspect import signature
from copy import deepcopy
from . import gr214_fluid_service as rules
from .material_criteria import TemperatureCriteria
from .source_binding import SourceBinding
ROUTE_NAMES = _piping_reference('b3112.fluid_service_api:9:12')
ROUTES = {kind: getattr(rules, name) for kind, name in ROUTE_NAMES.items()}
PROFILE_ROUTES = _piping_reference('b3112.fluid_service_api:26:15')
NESTED = _piping_reference('b3112.fluid_service_api:35:7')
CRITERIA_ARGUMENTS = {'limits', 'exposure_ranges', *(item[_piping_reference_rc3('rc3:b3112.fluid_service_api:17:54')] for item in NESTED.values() if item[_piping_reference_rc3('rc3:b3112.fluid_service_api:17:93')])}

def _owned_parameters(value, active=None, depth=0):
    if depth > 128:
        raise ValueError('Material input nesting exceeds the supported depth')
    active = set() if active is None else active
    if not isinstance(value, (Mapping, list, tuple)):
        return deepcopy(value)
    if id(value) in active:
        raise ValueError('Cyclic material inputs are unsupported')
    active.add(id(value))
    try:
        if isinstance(value, Mapping):
            return {key: _owned_parameters(item, active, depth + 1) for key, item in value.items()}
        items = [_owned_parameters(item, active, depth + 1) for item in value]
        return tuple(items) if isinstance(value, tuple) else items
    finally:
        active.remove(id(value))

def validate_request(kind, evidence):
    if not isinstance(kind, str) or kind not in ROUTES:
        raise ValueError('Unknown GR-2.1.4 material review kind')
    if not isinstance(evidence, Mapping) or any((not isinstance(key, str) for key in evidence)):
        raise ValueError('Material inputs require a mapping with text keys')
    if CRITERIA_ARGUMENTS.intersection(evidence):
        raise ValueError('Snapshot criteria are parsed from source; use the native core for caller criteria')
    try:
        signature(getattr(rules, ROUTE_NAMES[kind])).bind(**evidence)
    except TypeError as error:
        raise ValueError(f'Invalid {kind} inputs: {error}') from error
    if kind == 'alloy_considerations':
        for field, (route, _) in NESTED.items():
            value = evidence.get(field)
            if value is None:
                continue
            if not isinstance(value, Mapping):
                raise ValueError(f'{field} requires a mapping')
            if {'pressure_containing', *CRITERIA_ARGUMENTS}.intersection(value):
                raise ValueError(f'{field} duplicates source/global inputs')
            try:
                signature(getattr(rules, ROUTE_NAMES[route])).bind(**value)
            except TypeError as error:
                raise ValueError(f'Invalid {field} inputs: {error}') from error

def evaluate(source, kind, evidence):
    validate_request(kind, evidence)
    inputs = _owned_parameters(evidence)
    binding = SourceBinding(source, 'review_gr_fluid_service_material')
    expected_entry = 'review_metallic_cladding' if kind == 'cladding' else ROUTE_NAMES[kind]
    route = binding.unique(lambda: [row for row in source.rule_api_links('GR-2.1.4') if row.get('wrapper') == 'review_gr_fluid_service_material' and row.get('kind') == kind and (row.get('entry_point') == expected_entry) and (row.get('python_module') == 'b3112.gr214_fluid_service')], dataset='body_api_links', scope=kind)
    lines = binding.read(lambda: source.clause('GR-2.1.4')['lines'], stage='source_lookup', dataset='clause_spans', scope='GR-2.1.4')
    root_lines = binding.lines(lines, dataset='clause_spans', scope='GR-2.1.4')
    if any((not isinstance(row.get('raw_text'), str) or not row['raw_text'].strip() for row in root_lines)):
        binding.fail('MISSING_MATERIAL_RAW_TEXT', 'Material source requires the original positioned text', stage='source_validation', dataset='clause_spans', scope='GR-2.1.4')
    boundaries = [[index for index, row in enumerate(root_lines) if row['raw_text'].startswith(marker)] for marker in ('(a)', '(b)', '(c)')]
    if any((len(items) != 1 for items in boundaries)) or not boundaries[0][0] < boundaries[1][0] < boundaries[2][0]:
        binding.fail('MATERIAL_SOURCE_BOUNDARY_ERROR', _piping_reference_rc3('rc3:b3112.fluid_service_api:63:54'), stage='source_validation', dataset='clause_spans', scope='GR-2.1.4')
    spans = None
    criteria_inputs = {}

    def get_spans():
        nonlocal spans
        if spans is None:
            spans = binding.read(source._gr214_material_source_spans, stage='source_parse', dataset='clause_spans', scope='GR-2.1.4(b)')
        return spans

    def criteria_for(route_name):
        profile, argument, parser, items = PROFILE_ROUTES[route_name]
        table = get_spans()
        selected = binding.read(lambda: [line for item in items for line in table[item]], stage='source_parse', dataset='clause_spans', scope=','.join(items))
        binding.lines(selected, dataset='clause_spans', scope='GR-2.1.4(b)' + ','.join(items))
        source_input = table if profile in ('aluminum', 'nickel', 'graphitization') else selected
        values = binding.read(lambda: getattr(source, parser)(source_input), stage='criteria_parse', dataset='clause_spans', scope=profile)
        return binding.read(lambda: TemperatureCriteria(profile, values, 'positioned_source', (binding.refs[-_piping_reference_rc3('rc3:b3112.fluid_service_api:77:105')],)), stage='criteria_validation', dataset='clause_spans', scope=profile)
    if kind in PROFILE_ROUTES:
        argument = PROFILE_ROUTES[kind][1]
        inputs[argument] = criteria_for(kind)
        criteria_inputs[argument] = inputs[argument]
    elif kind == 'alloy_considerations':
        for field, (route_name, argument) in NESTED.items():
            if argument and inputs.get(field) is not None:
                inputs[argument] = criteria_for(route_name)
                criteria_inputs[argument] = inputs[argument]
    review = getattr(rules, ROUTE_NAMES[kind])(**inputs)
    if kind == 'cladding':
        result = {'review': review, 'findings': review.findings}
    elif isinstance(review, dict):
        result = dict(review)
    else:
        result = {'findings': review}
    result['criteria_inputs'] = criteria_inputs
    result['source_lines'] = root_lines
    binding.calculated(result)
    findings = result['findings']
    if kind not in ('scope', 'prohibitions', 'cladding'):
        table = get_spans()
        sources = {}
        for finding in findings:
            item = finding.clause.removeprefix('GR-2.1.4(b)')
            selected = binding.read(lambda: table[item], stage='source_lookup', dataset='clause_spans', scope=finding.clause)
            sources[finding.field] = binding.lines(selected, dataset='clause_spans', scope=finding.clause)
        result['finding_sources'] = sources
        if kind not in _piping_reference('b3112.fluid_service_api:135:23'):
            result['source_lines'] = sources[findings[0].field]
    binding.calculated(result)
    if kind == 'aluminum_service' or (kind == 'alloy_considerations' and evidence.get('aluminum_service') is not None):
        note = binding.unique(lambda: [row for row in source.stress_notes('IX-1A') if row['group'] == 'numbered' and row['label'] == '32'], dataset='stress_notes', scope=_piping_reference_rc3('rc3:b3112.fluid_service_api:106:161'))
        if not isinstance(note.get('lines'), list) or not note['lines'] or any((not isinstance(row, Mapping) or not isinstance(row.get('raw_text'), str) or (not row['raw_text'].strip()) for row in note['lines'])):
            binding.fail('MISSING_MATERIAL_NOTE_TEXT', 'Stress note32 has no source text', stage='source_validation', dataset='stress_notes', scope=_piping_reference_rc3('rc3:b3112.fluid_service_api:108:144'))
        result['stress_table_note'] = note
        if kind == 'alloy_considerations':
            extra = evaluate(source, 'aluminum_service', {'pressure_containing': evidence.get('pressure_containing'), **evidence['aluminum_service']})
            result['aluminum_review'] = {key: value for key, value in extra.items() if key not in ('finding_sources', 'stress_table_note', 'rule_evidence')}
    if kind in ('elevated_temperature_hydrogen_damage', 'austenitic_sensitization', 'alloy_considerations'):
        references = binding.read(source._gr214_material_external_references, stage='source_lookup', dataset='external_standard_links', scope='GR-2.1.4')
        required = ('elevated_temperature_hydrogen_damage', 'sensitized_austenitic_intergranular_corrosion') if kind == 'alloy_considerations' else ('sensitized_austenitic_intergranular_corrosion' if kind == 'austenitic_sensitization' else kind,)
        if any((not references.get(key) for key in required)):
            binding.fail('MISSING_MATERIAL_CITATION', 'A printed external citation is not indexed', stage='source_lookup', dataset='external_standard_links', scope=kind)
        if kind == 'alloy_considerations':
            result['finding_external_references'] = references
        else:
            key = 'sensitized_austenitic_intergranular_corrosion' if kind == 'austenitic_sensitization' else kind
            result['external_references'] = references[key]
        result['external_reference_status'] = 'citation_only'
    history = evidence if kind == 'material_service_history' else evidence.get('material_service_history') if kind == 'alloy_considerations' else None
    if history is not None:
        result['ix2_reference'] = binding.read(lambda: source._gr214_ix2_reference(history), stage='source_lookup', dataset='tables', scope='IX-2')
        if not result['ix2_reference'].get('pdf_pages'):
            binding.fail('MISSING_MATERIAL_REFERENCE_TABLE', 'Printed IX-2 reference has no indexed table', stage='source_lookup', dataset='tables', scope='IX-2')
    binding.calculated(result)
    positioned = {**result, 'source_lines': {'GR-2.1.4': root_lines}}
    if kind in ('scope', 'prohibitions', 'cladding', 'alloy_considerations'):
        positioned.update(binding.read(lambda: source._ip_joint_findings(findings), stage='source_lookup', dataset='clause_spans', scope='GR-2.1.4'))
    result['rule_evidence'] = binding.rule_evidence(lambda: source._linked_rule_evidence('review_gr_fluid_service_material', expected_entry, positioned, {**evidence, 'kind': kind}, include_review_values=kind == 'cladding'), scope=kind, require_nonempty=bool(findings))
    result['source_refs'] = tuple(binding.refs)
    result['rule_links'] = [route]
    result['criteria_origin'] = 'positioned_source' if criteria_inputs else 'no_numeric_criteria_injected'
    result['requirement_binding_status'] = 'candidate_links_only' if findings else 'no_computed_findings'
    if kind == 'cladding':
        from .cladding_binding import assessment
        result['cladding_assessment'] = assessment(review, evidence)
    return result
