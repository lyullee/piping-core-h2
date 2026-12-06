"""Staged 2014 Charpy extraction contracts; source matches are not qualification."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from types import SimpleNamespace
from . import charpy_profile as profile
from .provenance import provenance_sha256 as sha
from .source_binding import SourceBinding
REQUIRED_TABLES = _piping_reference('b3112.charpy_sources:11:16')
STRUCTURED_METHODS = _piping_reference('b3112.charpy_sources:19:19')
PAGES = _piping_reference('b3112.charpy_sources:21:6')

def positioned_table_lines(fragments, label):
    lines = []
    for fragment in fragments:
        for row in fragment['rows']:
            lines.append(dict(pdf_page=fragment['pdf_page'], clause_label=label, word_ordinals=[word['ordinal'] for word in row], bbox=[min((word['x0'] for word in row)), min((word['top'] for word in row)), max((word['x1'] for word in row)), max((word['bottom'] for word in row))], search_text=' '.join((word['text'] for word in row))))
    return lines

def expected_links(handler):
    return [row for row in profile.LINKS if row['entry_point'] == handler]

def binding_projection(kind, result):
    source = {'GR-2.1.3': result['source_lines']}
    review = result['review']
    if kind == 'procedure':
        return {'findings': review, 'source_lines': source}
    if kind in ('temperature', 'energy', 'weld_energy_basis'):
        return {'review': review, 'source_lines': source}
    if kind == 'lateral_expansion':
        return {'limits': result['lateral_expansion_review'], 'source_lines': source}
    if kind == 'production_weld_exemption':
        return {'findings': (review,), 'source_lines': source}
    if kind == 'erratic_result':
        return {'limits': {'status': review}, 'source_lines': source}
    if kind in ('material_tests', 'weld_test_pieces'):
        findings = review.findings if kind == 'material_tests' else review
        return {'findings': tuple((row for row in findings if row.status != 'not_applicable')), 'source_lines': source}
    if kind == 'bolting_impact_basis':
        return {**review, 'source_lines': source}
    return {'limits': review, 'source_lines': source}

def binding_filters(kind, inputs, result):
    values = {'kind': kind}
    review = result['review']
    if kind == 'temperature':
        values.update(thickness_at_least_full_size=review.thickness_at_least_full_size, uses_interpolation=bool(review.interpolated_dimensions), lateral_expansion_required=inputs['lateral_expansion_required'])
    if kind == 'lateral_expansion':
        values['initial_met'] = result['lateral_expansion_review']['initial_met']
    if kind == 'energy':
        values.update(subsize_energy=review.specimen_width_ratio is not None and review.specimen_width_ratio < 1, uses_energy_criterion=review.status != 'lateral_expansion_required', uses_lateral_expansion_criterion=review.status == 'lateral_expansion_required', regular_retest_required=review.regular_retest_required)
    if kind in ('material_tests', 'weld_test_pieces'):
        findings = review.findings if kind == 'material_tests' else review
        values.update(column=inputs['column'], uses_b5_lot_route=any((row.field == 'b5_lots_covered' and row.status != 'not_applicable' for row in findings)))
    if kind in ('small_specimen_exemption', 'low_stress_impact_exemption'):
        values['applicable_note'] = 2 if kind == 'low_stress_impact_exemption' else inputs.get('applicable_note', 3)
    return values

def selected_rows(kind, inputs, result):
    if kind == 'temperature' and (not inputs['lateral_expansion_required']):
        return {'GR-2.1.3-2': deepcopy(profile.STRUCTURED_ROWS['GR-2.1.3-2'])}
    if kind in ('energy', 'lateral_expansion', 'bolting_impact_basis'):
        criterion = 'lateral_expansion' if kind == 'lateral_expansion' or (kind == 'energy' and result['review'].status == 'lateral_expansion_required') else 'absorbed_energy'
        return {'GR-2.1.3-3': [deepcopy(row) for row in profile.STRUCTURED_ROWS['GR-2.1.3-3'] if kind == 'bolting_impact_basis' or row['criterion'] == criterion]}
    if kind == 'procedure':
        return {'GR-2.1.3(b)': [deepcopy(row) for row in profile.STRUCTURED_ROWS['GR-2.1.3(b)'] if row['product_form'] == inputs['product_form']]}
    if kind in ('material_tests', 'weld_test_pieces'):
        scope = 'material' if kind == 'material_tests' else 'weld'
        column = inputs['column']
        notes = {'Note (2)'} if scope == 'material' else {'Note (3)'}
        if scope == 'material' and column == 'A':
            notes.add('Note (1)')
        if scope == 'weld' and column == 'B':
            notes.add('Note (4)')
        reuse = scope == 'weld' and (inputs.get('a5_reuse_or_qualification_verified') is True or inputs.get('b5_alternate_evidence') is not None)
        return {'GR-2.1.3-1': [deepcopy(row) for row in profile.STRUCTURED_ROWS['GR-2.1.3-1'] if row['scope'] == scope and row['column'] in (None, column) or row['item'] in notes or (reuse and row['item'].startswith('A-5'))]}
    return {}

def expected_proof(links, candidates, result, inputs, include_review_values=False):
    evidence = {}
    for link in links:
        if 'kind' in link and link['kind'] != inputs.get('kind'):
            continue
        if any((inputs.get(key) != value for key, value in link.get('wrapper_inputs', {}).items())):
            continue
        identifier = link['id']
        group = link['result_group']
        fields = link['result_fields']
        values = None
        matched = None
        if group == 'findings':
            eligible = tuple((row for row in result.get(group, ()) if link.get('check_clause') is None or row.clause == link['check_clause']))
            matched = tuple((row for field in fields for row in eligible if row.field == field)) if fields else eligible
            if not matched:
                continue
        elif group == 'review' and include_review_values:
            values = {field: getattr(result['review'], field) for field in fields} if fields else {'review': result['review']}
        elif group == 'limits' and group in result:
            values = {group: {field: result[group][field] for field in fields if field in result[group]} if fields else result[group]}
            if fields and (not values[group]):
                continue
        else:
            continue
        if identifier not in candidates:
            raise ValueError('Missing required Charpy bound proof candidate')
        row = evidence.setdefault(identifier, {'requirement': candidates[identifier]})
        if matched:
            row[group] = (*row.get(group, ()), *matched)
        if values is not None:
            row.setdefault('calculated_values', {}).update(values)
    return list(evidence.values())

class CharpySources:

    def __init__(self, source, kind, invocation):
        self.source = source
        self.kind = kind
        self.binding = SourceBinding(source, 'review_gr_charpy')
        self.result = {}
        self.raw = {}
        self.structured_cache = {}
        self.invocation = deepcopy(invocation)
        if source.edition != 'B31.12-2014':
            self.fail('CHARPY_EDITION_UNSUPPORTED', 'Only the explicit 2014 extraction profile is supported', 'charpy_sources', str(source.edition))

    def fail(self, code, detail, dataset, scope):
        self.binding.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)

    def sync(self):
        self.result['source_refs'] = tuple(self.binding.refs)
        if self.binding.executed:
            self.binding.calculated(self.result)

    def calculated(self, result):
        self.result = result
        self.result.update(self.invocation)
        self.result['source_refs'] = tuple(self.binding.refs)
        self.binding.calculated(result)

    def fingerprint(self, value, *, dataset, scope):
        return self.binding.read(lambda: sha(value), stage='source_validation', dataset=dataset, scope=scope)

    def clause(self, pages):
        row = self.binding.read(lambda: self.source.clause('GR-2.1.3'), stage='source_lookup', dataset='clause_spans', scope='GR-2.1.3')
        if not isinstance(row, Mapping) or row.get('clause_id') != 'GR-2.1.3' or (not isinstance(row.get('lines'), (tuple, list))):
            self.fail('CHARPY_CLAUSE_IDENTITY', 'Required scoped clause is missing', 'clause_spans', 'GR-2.1.3')
        lines = [line for line in row['lines'] if isinstance(line, Mapping) and line.get('pdf_page') in pages]
        for page in pages:
            selected = [line for line in lines if line['pdf_page'] == page]
            if self.fingerprint(selected, dataset='clause_spans', scope=str(page)) != profile.CLAUSE_PAGE_SHA256[page]:
                self.fail('CHARPY_CLAUSE_PROFILE', 'Required positioned clause page differs from the local profile', 'clause_spans', str(page))
        lines = self.binding.lines(lines, dataset='clause_spans', scope='GR-2.1.3:' + ','.join(map(str, pages)))
        self.sync()
        return lines

    def table(self, label):
        if label in self.raw:
            return deepcopy(self.raw[label])
        rows = self.binding.read(lambda: self.source.table(label), stage='source_lookup', dataset='table_fragments', scope=label)
        if self.fingerprint(rows, dataset='table_fragments', scope=label) != profile.RAW_TABLES[label]['sha256']:
            self.fail('CHARPY_RAW_TABLE_PROFILE', 'Required positioned table is empty, changed or incomplete', 'table_fragments', label)
        lines = positioned_table_lines(rows, label)
        self.binding.lines(lines, dataset='table_fragments', scope=label, required_labels=(label,))
        self.raw[label] = deepcopy(rows)
        self.sync()
        return deepcopy(rows)

    def structured(self, label, **filters):
        key = (label, tuple(sorted(filters.items())))
        if key in self.structured_cache:
            return deepcopy(self.structured_cache[key])
        rows = self.binding.read(lambda: getattr(self.source, STRUCTURED_METHODS[label])(**filters), stage='source_lookup', dataset='structured_charpy_tables', scope=label)
        expected = [row for row in profile.STRUCTURED_ROWS[label] if all((row.get(key) == value for key, value in filters.items()))]
        if not expected or self.fingerprint(rows, dataset='structured_charpy_tables', scope=label) != sha(expected):
            self.fail('CHARPY_STRUCTURED_TABLE_PROFILE', 'Required structured table selection is empty, changed or incomplete', 'structured_charpy_tables', label)
        self.structured_cache[key] = deepcopy(rows)
        return deepcopy(rows)

    def proof(self, wrapper, handler, result, inputs, *, include_review_values=False):
        links = self.binding.read(lambda: list(self.source._records('requirement_rule_links', clause_id='GR-2.1.3')), stage='requirement_binding', dataset='requirement_rule_links', scope=self.kind)
        expected = expected_links(handler)
        selected = [row for row in links if isinstance(row, Mapping) and row.get('entry_point') == handler and (row.get('wrapper', wrapper) == wrapper)]
        if sorted((sha(row) for row in selected)) != sorted((sha(row) for row in expected)):
            self.fail('CHARPY_REQUIRED_LINKS', 'Required candidate link inventory or selectors differ', 'requirement_rule_links', self.kind)
        rows = self.binding.requirements(lambda: self.source.requirements(clause_id='GR-2.1.3'), dataset='requirements', scope='GR-2.1.3')
        candidates = {row['id']: row for row in rows}
        ids = {row['id'] for row in expected}
        for identifier in sorted(ids):
            if identifier not in candidates or sha(candidates[identifier]) != profile.CANDIDATE_SHA256[identifier]:
                self.fail('CHARPY_CANDIDATE_PROFILE', 'Required candidate or its positioned source differs', 'requirements', identifier)
            candidate = candidates[identifier]
            self.binding.lines([{**position, 'clause_label': 'GR-2.1.3', 'search_text': candidate['raw_text']} for position in candidate['sources']], dataset='requirements', scope=identifier)
            self.sync()
        body = self.binding.read(lambda: [row for row in self.source.rule_api_links('GR-2.1.3') if row.get('wrapper') == wrapper and row.get('kind') == self.kind], stage='requirement_binding', dataset='body_api_links', scope=self.kind)
        if len(body) != 1 or sha(body[0]) != profile.BODY_LINK_SHA256[self.kind]:
            self.fail('CHARPY_BODY_LINK_PROFILE', 'Registered operation identity differs', 'body_api_links', self.kind)
        proof = self.binding.rule_evidence(lambda: self.source._linked_rule_evidence(wrapper, handler, result, inputs, include_review_values=include_review_values), scope=self.kind, require_nonempty=False)
        expected_rows = expected_proof(expected, candidates, result, inputs, include_review_values)
        if sha(proof) != sha(expected_rows):
            self.fail('CHARPY_BOUND_PROOF_PROFILE', _piping_reference_rc3('rc3:b3112.charpy_sources:161:81'), 'requirement_rule_links', self.kind)
        self.result['rule_evidence'] = proof
        self.result['required_candidates'] = [deepcopy(candidates[identifier]) for identifier in sorted(ids)]
        self.result['requirement_bindings'] = deepcopy(selected)
        self.result['proof_binding_inputs'] = deepcopy(inputs)
        self.result['proof_include_review_values'] = include_review_values
        self.result['proof_binding_result'] = deepcopy(result)
        self.result['requirement_binding_status'] = 'candidate_links_only'
        self.sync()
        return proof

    def finish(self, result, selected, include_table_data, *, legacy_bolting=False):
        self.sync()
        for label in REQUIRED_TABLES[self.kind]:
            self.table(label)
            if label in STRUCTURED_METHODS:
                self.structured(label)
        self.result = result
        result['engine_source_tables'] = deepcopy(self.raw)
        result['resolved_table_data'] = deepcopy(selected)
        result['table_selection'] = dict(include_table_data=include_table_data, selected_table_labels=tuple(selected), required_source_table_labels=REQUIRED_TABLES[self.kind], selection_status='selected' if selected else 'no_optional_table_for_this_route', interpretation='presentation_selection_does_not_disable_required_sources')
        if include_table_data:
            result['table_data'] = deepcopy(selected)
            if legacy_bolting:
                result['tables'] = {'GR-2.1.3-3': self.table('GR-2.1.3-3')}
        self.sync()
        return result

def validate_result(kind, result, release):
    from .charpy_api import ROUTES
    links = expected_links(ROUTES[kind])
    selection = result['table_selection']
    if tuple(selection['required_source_table_labels']) != REQUIRED_TABLES[kind] or tuple(result['engine_source_tables']) != REQUIRED_TABLES[kind]:
        raise ValueError('Stored Charpy required table inventory differs')
    for label, rows in result['engine_source_tables'].items():
        if sha(rows) != profile.RAW_TABLES[label]['sha256']:
            raise ValueError('Stored Charpy raw table differs')
    if sorted((sha(row) for row in result['requirement_bindings'])) != sorted((sha(row) for row in links)):
        raise ValueError('Stored Charpy candidate links differ')
    proof = result['rule_evidence']
    candidates = {row['requirement']['id']: row['requirement'] for row in proof}
    if len(candidates) != len(proof):
        raise ValueError('Stored Charpy proof has duplicate candidates')
    for identifier, row in candidates.items():
        if identifier not in profile.CANDIDATE_SHA256 or sha(row) != profile.CANDIDATE_SHA256[identifier]:
            raise ValueError('Stored Charpy candidate differs')
    expected = expected_proof(links, candidates, result['proof_binding_result'], result['proof_binding_inputs'], result['proof_include_review_values'])
    if sha(expected) != sha(proof):
        raise ValueError('Stored Charpy bound proof differs')
    if sha(result['proof_binding_result']) != sha(binding_projection(kind, result)) or sha(result['proof_binding_inputs']) != sha(binding_filters(kind, result['charpy_inputs'], result)) or result['proof_include_review_values'] is not (kind in ('temperature', 'energy', 'weld_energy_basis')):
        raise ValueError('Stored Charpy proof calculation scope differs')
    if sha(result['proof_binding_result']['source_lines']['GR-2.1.3']) != sha(result['source_lines']):
        raise ValueError('Stored Charpy proof source lines differ')
    for page in {line['pdf_page'] for line in result['source_lines']}:
        if sha([row for row in result['source_lines'] if row['pdf_page'] == page]) != profile.BOUND_CLAUSE_PAGE_SHA256[page]:
            raise ValueError('Stored Charpy source page differs')
    refs = result['source_refs']
    if not refs or any((dict(ref.release) != dict(release) for ref in refs)):
        raise ValueError('Stored Charpy source release differs')
    pages = PAGES.get(kind, _piping_reference('b3112.charpy_sources:216:25'))
    if set((line['pdf_page'] for line in result['source_lines'])) != set(pages):
        raise ValueError('Stored Charpy required clause page inventory differs')
    acquired = result['required_candidates']
    identifiers = sorted({link['id'] for link in links})
    if not isinstance(acquired, list) or [row['id'] for row in acquired] != identifiers or any((sha(row) != profile.CANDIDATE_SHA256[row['id']] for row in acquired)):
        raise ValueError('Stored Charpy acquired candidate inventory differs')
    source = SimpleNamespace(edition=release['edition'], sha256=release['document_sha256'], verified_catalog_sha256=release['catalog_sha256'], verified_staging_sha256=release.get('staging_sha256'), page_count=41)
    binding = SourceBinding(source, 'review_gr_charpy')
    if kind == 'bolting_impact_basis':
        binding.lines(positioned_table_lines(result['engine_source_tables']['GR-2.1.3-3'], 'GR-2.1.3-3'), dataset='table_fragments', scope='GR-2.1.3-3', required_labels=('GR-2.1.3-3',))
    binding.lines(result['source_lines'], dataset='clause_spans', scope='GR-2.1.3:' + ','.join(map(str, pages)))
    for row in acquired:
        binding.lines([{**position, 'clause_label': 'GR-2.1.3', 'search_text': row['raw_text']} for position in row['sources']], dataset='requirements', scope=row['id'])
    for label in REQUIRED_TABLES[kind]:
        if kind != 'bolting_impact_basis':
            binding.lines(positioned_table_lines(result['engine_source_tables'][label], label), dataset='table_fragments', scope=label, required_labels=(label,))
    if sha(tuple(binding.refs)) != sha(tuple(refs)):
        raise ValueError('Stored Charpy positioned references differ from acquired sources')
    selected = result['resolved_table_data']
    if sha(selected) != sha(selected_rows(kind, result['charpy_inputs'], result)):
        raise ValueError('Stored Charpy structured selection differs from the calculation')
    if tuple(selected) != tuple(selection['selected_table_labels']):
        raise ValueError('Stored Charpy selected table inventory differs')
    if selection['include_table_data']:
        if sha(result.get('table_data')) != sha(selected):
            raise ValueError('Stored Charpy presentation differs')
    elif 'table_data' in result or 'tables' in result:
        raise ValueError('Stored Charpy unexpected presentation tables')
    for label, rows in selected.items():
        allowed = {sha(row) for row in profile.STRUCTURED_ROWS[label]}
        if not rows or any((sha(row) not in allowed for row in rows)) or len({sha(row) for row in rows}) != len(rows):
            raise ValueError('Stored Charpy selected structured rows differ')
