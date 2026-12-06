"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from fractions import Fraction
import hashlib
import math
from .source_binding import SourceBinding, SourceBindingError, SourceBindingFailure, SourceRef
from .provenance import provenance_sha256
NOTE_STARTS = _piping_reference('b3112.case186_sources:15:12')
LEGACY_SCALARS = _piping_reference('b3112.case186_sources:19:15')

def valid_box(value):
    return isinstance(value, (tuple, list)) and len(value) == 4 and all((type(x) in (int, float) and math.isfinite(x) for x in value)) and (0 <= value[0] < value[2]) and (0 <= value[1] < value[3])

class Case186Sources:

    def __init__(self, source, wrapper, result=None):
        self.source = source
        self.wrapper = wrapper
        self.result = {} if result is None else result
        self.binding = SourceBinding(source, wrapper)
        if result is not None:
            self.binding.refs.extend(result.get('source_refs', ()))
            self.sync(calculated=True)
        if source.edition != 'B31.12-2014':
            self.fail('CASE_SOURCE_EDITION_UNSUPPORTED', 'Case186 word/figure inventory requires B31.12-2014', 'case186_sources', str(source.edition))

    def sync(self, *, calculated=False):
        if calculated or self.binding.executed:
            self.result['source_refs'] = tuple(self.binding.refs)
            self.binding.calculated(self.result)
        return self.result

    def fail(self, code, detail, dataset, scope):
        self.binding.fail(code, detail, stage='source_validation', dataset=dataset, scope=scope)

    def call(self, operation):
        """See the public API and extraction documentation."""
        try:
            return operation()
        except SourceBindingError as error:
            inner = error.failure
            executed = inner.handler_executed or self.binding.executed
            partial = deepcopy(self.result) if executed else {}
            if executed:
                partial['nested_source_failure'] = inner
            references = list(self.binding.refs)
            for reference in inner.acquired_sources:
                if reference not in references:
                    references.append(reference)
            raise SourceBindingError(error.context['code'], str(error), SourceBindingFailure(self.wrapper, inner.stage, inner.dataset, inner.requested_scope, executed, partial, tuple(references), self.binding.release)) from error

    def child(self, clause):
        binding = self.binding
        row = binding.unique(lambda: self.source.case186_child_paragraphs(clause), dataset='case186_child_paragraphs', scope=clause)
        if row.get('clause_id') != clause:
            self.fail('SOURCE_SCOPE_MISMATCH', 'Child paragraph identity differs', 'case186_child_paragraphs', clause)
        lines = binding.lines(row.get('lines'), dataset='case186_child_paragraphs', scope=clause, required_labels=('Case 186 Reply',))
        pages = tuple(dict.fromkeys((item['pdf_page'] for item in lines)))
        expected = (_piping_reference_rc3('rc3:b3112.case186_sources:67:18'),) if clause == 'Case 186 (i)(1)' else _piping_reference('b3112.case186_sources:72:58') if clause == 'Case 186 (i)(2)' else (_piping_reference_rc3('rc3:b3112.case186_sources:67:142'),)
        declared = row.get('pdf_pages')
        if pages != expected or row.get('pdf_page') != expected[0] or (not isinstance(declared, (tuple, list))) or (tuple(declared) != expected):
            self.fail('INVALID_CASE_CHILD_PAGES', 'Child paragraph page inventory differs', 'case186_child_paragraphs', clause)
        self.sync()
        return lines

    def page_lines(self, page, *, start=None, end=None, skip_prefix=0):
        binding = self.binding
        record = binding.read(lambda: self.source.page(page), stage='source_lookup', dataset='pages', scope=str(page))
        stream = record.get('text_stream') if isinstance(record, Mapping) else None
        if not isinstance(record, Mapping) or type(record.get('pdf_page')) is not int or record['pdf_page'] != page or (not isinstance(stream, str)) or (not stream.strip()):
            self.fail('INVALID_CASE_PAGE', 'Page identity/text is missing or differs', 'pages', str(page))
        lines = stream.splitlines()

        def position(marker, default):
            if marker is None:
                return default
            matches = [i for i, line in enumerate(lines) if line.startswith(marker)]
            if len(matches) != 1:
                self.fail('SOURCE_MARKER_CARDINALITY_ERROR', 'Expected exactly one source line marker', 'pages', str(page))
            return matches[0]
        first = position(start, skip_prefix)
        last = position(end, len(lines))
        if first >= last:
            self.fail('SOURCE_MARKER_ORDER_ERROR', 'Source excerpt markers are out of order', 'pages', str(page))
        metadata = dict(pdf_page=page, text_sha256=hashlib.sha256(stream.encode('utf8')).hexdigest(), first_line_index=first, end_line_index_exclusive=last, start_marker=start, end_marker=end, binding_kind='page_text_selection', image_bytes_verified=False)
        self.result.setdefault('page_text_bindings', []).append(metadata)
        self.sync()
        return lines[first:last]

    def table_note(self, number, note):
        binding = self.binding
        label = f'Case 186 Table {number}'
        scope = f"{label}{_piping_reference_rc3('rc3:b3112.case186_sources:94:77:f1')}{note})"
        fragment = binding.unique(lambda: self.source.table(label), dataset='table_fragments', scope=scope)
        page = 259 + number
        if fragment.get('table_label') != label or fragment.get('pdf_page') != page or (not valid_box(fragment.get('bbox'))):
            self.fail('INVALID_CASE_TABLE', 'Table identity/page/region differs', 'table_fragments', scope)
        rows = fragment.get('rows')
        expected = NOTE_STARTS[number, note]
        if not isinstance(rows, (tuple, list)) or not rows:
            self.fail('MISSING_CASE_TABLE_ROWS', 'Table rows are missing', 'table_fragments', scope)
        selected = []
        seen = set()
        for row in rows:
            if not isinstance(row, (tuple, list)) or not row or (not isinstance(row[0], Mapping)):
                self.fail('INVALID_CASE_TABLE_ROW', 'Table row requires positioned words', 'table_fragments', scope)
            for word in row:
                if not isinstance(word, Mapping):
                    self.fail('INVALID_CASE_TABLE_WORD', 'Table word must be a mapping', 'table_fragments', scope)
                ordinal = word.get('ordinal')
                text = word.get('text')
                box = [word.get(k) for k in ('x0', 'top', 'x1', 'bottom')]
                if type(ordinal) is not int or ordinal < 1 or ordinal in seen or (not isinstance(text, str)) or (not text.strip()) or (not valid_box(box)):
                    self.fail('INVALID_CASE_TABLE_WORD', 'Table word identity/text/geometry is invalid or duplicated', 'table_fragments', scope)
                seen.add(ordinal)
            if expected[0] <= row[0]['ordinal'] <= expected[-1]:
                selected.append(row)
        if tuple((row[0]['ordinal'] for row in selected)) != expected:
            self.fail('CASE_NOTE_ORDINAL_MISMATCH', 'Required note row start inventory differs', 'table_fragments', scope)
        if selected[0][0]['text'] != f'({note})':
            self.fail('CASE_NOTE_LABEL_MISMATCH', 'Note anchor text differs', 'table_fragments', scope)
        lines = [dict(pdf_page=page, clause_label=label, word_ordinals=[word['ordinal'] for word in row], bbox=[min((word['x0'] for word in row)), min((word['top'] for word in row)), max((word['x1'] for word in row)), max((word['bottom'] for word in row))], search_text=' '.join((word['text'] for word in row))) for row in selected]
        binding.lines(lines, dataset='table_fragments', scope=scope, required_labels=(label,))
        self.result.setdefault('table_note_bindings', []).append(dict(table_label=label, note=note, pdf_page=page, row_start_ordinals=expected, fragment_sha256=provenance_sha256(fragment), original_fragment_status=fragment.get('status'), source_ref=binding.refs[-1], semantic_review='not_evaluated'))
        self.sync()
        return deepcopy(selected)

    def figure(self, number):
        binding = self.binding
        label = f'Case 186 Fig. {number}'
        page = 262 + number
        figure = binding.read(lambda: self.source.figure(label), stage='source_lookup', dataset='figure_index', scope=label)
        if not isinstance(figure, Mapping) or figure.get('figure_id') != label or figure.get('pdf_page') != page:
            self.fail('INVALID_CASE_FIGURE', 'Figure identity/page differs', 'figure_index', label)
        occurrences = figure.get('occurrences')
        if not isinstance(occurrences, (tuple, list)) or len(occurrences) != 1 or (not isinstance(occurrences[0], Mapping)):
            self.fail('CASE_FIGURE_CARDINALITY_ERROR', 'Expected one figure occurrence', 'figure_index', label)
        occurrence = occurrences[0]
        sha = occurrence.get('image_sha256')
        captions = occurrence.get('caption_candidates')
        panels = occurrence.get('panels')
        if occurrence.get('pdf_page') != page or not isinstance(sha, str) or len(sha) != 64 or any((x not in '0123456789abcdef' for x in sha)):
            self.fail('INVALID_CASE_FIGURE_OCCURRENCE', 'Figure page/image declaration differs', 'figure_index', label)
        if not isinstance(captions, (tuple, list)) or not captions or (not any((isinstance(row, Mapping) and isinstance(row.get('text'), str) and row['text'].startswith(f'Fig. {number} ') for row in captions))):
            self.fail('MISSING_CASE_FIGURE_CAPTION', 'Figure caption is absent', 'figure_index', label)
        for row in captions:
            if not isinstance(row, Mapping) or not valid_box([row.get(k) for k in ('x0', 'top', 'x1', 'bottom')]):
                self.fail('INVALID_CASE_FIGURE_CAPTION', 'Figure caption has invalid geometry', 'figure_index', label)
        if not isinstance(panels, (tuple, list)) or not panels or any((not isinstance(row, Mapping) or not valid_box(row.get('bbox')) or (not isinstance(row.get('category'), str)) for row in panels)):
            self.fail('INVALID_CASE_FIGURE_PANEL', 'Figure panels are absent or invalid', 'figure_index', label)
        if number == 1 and tuple(((row.get('panel_id'), row['category']) for row in panels)) != (('a', 'surface_indication'), ('b', 'surface_indication'), ('c', 'subsurface_indication')):
            self.fail('CASE_SINGLE_PANEL_INVENTORY', 'Single indication panels differ', 'figure_index', label)
        if number in _piping_reference('b3112.case186_sources:149:21'):
            self.spacing_rules(occurrence, number, label)
        if number == 5:
            rules = occurrence.get('aligned_flaw_rules')
            if not isinstance(rules, (tuple, list)) or tuple((row.get('note') if isinstance(row, Mapping) else None for row in rules)) != _piping_reference('b3112.case186_sources:152:131'):
                self.fail('CASE_ALIGNED_NOTE_INVENTORY', 'Aligned figure note inventory differs', 'figure_index', label)
            for row in rules:
                if row.get('operator') != '<=' or type(row.get('divisor')) is not int or row['divisor'] < 1 or (not valid_box(row.get('bbox'))) or any((not self.tokens(row.get(k)) for k in ('plane_interval', 'depth_terms', 'allowable_terms'))):
                    self.fail('INVALID_CASE_ALIGNED_RULE', 'Aligned figure formula schema differs', 'figure_index', label)
        digest = provenance_sha256(figure)
        ref = SourceRef('figure_index', label, (label,), (page,), tuple(deepcopy(occurrences)), digest, binding.release)
        binding.refs.append(ref)
        self.result.setdefault('figure_source_bindings', []).append(dict(figure_id=label, pdf_page=page, figure_sha256=digest, image_sha256=sha, image_bytes_verified=False, original_status=figure.get('status'), original_region_status=occurrence.get('region_status'), source_ref=ref, semantic_review='not_evaluated'))
        self.sync()
        return deepcopy(dict(figure))

    @staticmethod
    def tokens(value):
        return isinstance(value, (tuple, list)) and bool(value) and all((isinstance(x, str) and x for x in value)) and (len(set(value)) == len(value))

    def spacing_rules(self, occurrence, number, label):
        rules = occurrence.get('flaw_spacing_rules')
        clearances = occurrence.get('flaw_surface_clearance_rules')
        counts = _piping_reference('b3112.case186_sources:172:15')[number]
        if not isinstance(rules, (tuple, list)) or not isinstance(clearances, (tuple, list)):
            self.fail('MISSING_CASE_SPACING_RULES', 'Figure spacing/clearance inventory is absent', 'figure_index', label)
        actual = {}
        keys = set()
        for row in rules:
            if not isinstance(row, Mapping) or not isinstance(row.get('example'), str) or row['example'] not in counts or (not isinstance(row.get('spacing_key'), str)) or (not row['spacing_key']) or (not self.tokens(row.get('depth_terms'))) or (row.get('operator') != '<=') or (row.get('limit_operation') != 'max'):
                self.fail('INVALID_CASE_SPACING_RULE', 'Figure spacing rule schema differs', 'figure_index', label)
            key = (row['example'], row['spacing_key'])
            if key in keys:
                self.fail('DUPLICATE_CASE_SPACING_RULE', 'Spacing rule key is repeated', 'figure_index', label)
            keys.add(key)
            actual[row['example']] = actual.get(row['example'], 0) + 1
        if actual != counts:
            self.fail('CASE_SPACING_RULE_INVENTORY', 'Required figure example inventory differs', 'figure_index', label)
        clear_counts = _piping_reference('b3112.case186_sources:183:21')[number]
        actual = {}
        keys = set()
        for row in clearances:
            if not isinstance(row, Mapping) or not isinstance(row.get('example'), str) or row['example'] not in clear_counts or (row.get('operator') != '>=') or any((not isinstance(row.get(k), str) or not row[k] for k in ('clearance_key', 'depth_term'))):
                self.fail('INVALID_CASE_CLEARANCE_RULE', 'Figure clearance rule schema differs', 'figure_index', label)
            try:
                if not isinstance(row.get('multiplier'), str):
                    raise ValueError('Expected an exact source string')
                multiplier = Fraction(row['multiplier'])
            except (ValueError, TypeError, ZeroDivisionError):
                multiplier = 0
            if multiplier <= 0:
                self.fail('INVALID_CASE_CLEARANCE_MULTIPLIER', 'Clearance multiplier must be positive', 'figure_index', label)
            key = (row['example'], row['clearance_key'])
            if key in keys:
                self.fail('DUPLICATE_CASE_CLEARANCE_RULE', 'Clearance rule key is repeated', 'figure_index', label)
            keys.add(key)
            actual[row['example']] = actual.get(row['example'], 0) + 1
        if actual != clear_counts:
            self.fail('CASE_CLEARANCE_RULE_INVENTORY', 'Required clearance inventory differs', 'figure_index', label)

    def proof(self, result, inputs, *, source_key, require_nonempty=True):
        proof = self.binding.rule_evidence(lambda: self.source._linked_rule_evidence(self.wrapper, self.wrapper, result, inputs), scope=source_key, require_nonempty=require_nonempty)
        self.result['rule_evidence'] = proof
        self.result['requirement_binding_status'] = 'candidate_links_only' if proof else 'legacy_scalar_links_only' if self.result.get('legacy_rule_evidence') else 'no_computed_findings'
        self.sync()
        return proof

    def legacy_scalars(self, clause):
        binding = self.binding
        links = binding.read(lambda: list(self.source._records('requirement_rule_links', clause_id=clause)), stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        selected = [row for row in links if isinstance(row, Mapping) and isinstance(row.get('id'), str) and (row['id'] in LEGACY_SCALARS) and (row.get('entry_point') == self.wrapper)]
        if len(selected) != 3 or set((row['id'] for row in selected)) != set(LEGACY_SCALARS):
            binding.fail('CASE_LEGACY_LINK_INVENTORY', 'Three legacy scalar bindings are required', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
        candidates = binding.requirements(lambda: self.source.case186_clause_requirements(clause), dataset='case186_clause_requirements', scope=clause)
        candidates = {row['id']: row for row in candidates}
        proof = []
        self.result['legacy_rule_evidence'] = proof
        self.sync()
        for link in selected:
            field = LEGACY_SCALARS[link['id']]
            if link.get('result_group') != field or link.get('result_fields') != [] or link.get('wrapper', self.wrapper) != self.wrapper or (link.get('clause_id') != clause) or link.get('wrapper_inputs', {}) or (link.get('kind') is not None) or (link['id'] not in candidates):
                binding.fail('INVALID_CASE_LEGACY_BINDING', 'Legacy scalar target or candidate differs', stage='requirement_binding', dataset='requirement_rule_links', scope=clause)
            candidate = candidates[link['id']]
            positions = candidate.get('sources')
            text = candidate.get('raw_text')
            if candidate.get('clause_id') != clause or not isinstance(positions, (tuple, list)) or (not positions) or (not isinstance(text, str)) or (not text.strip()):
                self.fail('INVALID_CASE_LEGACY_SOURCE', 'Legacy candidate requires its positioned source', 'case186_clause_requirements', clause)
            lines = []
            for position in positions:
                if not isinstance(position, Mapping) or position.get('pdf_page') not in _piping_reference('b3112.case186_sources:224:87'):
                    self.fail('INVALID_CASE_LEGACY_SOURCE', 'Legacy candidate page differs', 'case186_clause_requirements', clause)
                lines.append({**position, 'clause_label': clause, 'search_text': text})
            binding.lines(lines, dataset='case186_clause_requirements', scope=link['id'], required_labels=(clause,))
            proof.append(dict(requirement=candidate, published_link=deepcopy(dict(link)), source_ref=binding.refs[-1], calculated_values={field: self.result[field]}, binding_kind='legacy_scalar_binding', requirement_compliance='not_evaluated'))
            self.sync()
        self.result['legacy_rule_evidence'] = proof
        self.sync()
        return proof

def classification_sources(source, wrapper, result, classification, table_number):
    result = {**result, **classification}
    sources = Case186Sources(source, wrapper, result)
    figure = sources.figure(_piping_reference_rc3('rc3:b3112.case186_sources:232:26'))
    panel = next((row for row in figure['occurrences'][0]['panels'] if row['panel_id'] == classification['figure_panel']))
    result['classification_figure'] = {'pdf_page': figure['pdf_page'], **panel}
    result['classification_note'] = sources.table_note(table_number, 'b')
    return sources.sync()
