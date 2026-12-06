"""Required positioned leak-grade table fragments and declared execution scope."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
import math
from types import SimpleNamespace
from inspect import signature
from .source_binding import SourceBinding, SourceRef
from .provenance import provenance_sha256
from .app_vii_leak_grades import LeakGradeBasis, LeakGradeExample, LeakGradeExampleReview
TABLE_PAGES = _piping_reference('b3112.leak_sources:11:12')
_GRADE_ROUTES = _piping_reference('b3112.leak_sources:12:14')

def grade_basis(scope, labels, *, assigned_grade=None, example_grades=()):
    grades = tuple(dict.fromkeys(example_grades))
    pending = []
    if scope != 'reevaluation_criteria':
        pending.append('personnel_grade_assignment_required' if assigned_grade is None else 'grade_assignment_authority_not_authenticated')
    if assigned_grade is not None and grades and (assigned_grade > min(grades)):
        pending.append('assigned_grade_requires_review_against_higher_priority_example')
    return LeakGradeBasis(scope, tuple(labels), grades, assigned_grade, tuple(pending))

def bind_tables(source, wrapper, result, *, labels, clauses=()):
    tables = {}
    references = {}
    result['engine_source_tables'] = tables
    result['table_source_refs'] = references
    binding = SourceBinding(source, wrapper)
    binding.calculated(result)
    for label in labels:

        def invalid(code, detail):
            binding.fail(code, detail, stage='source_validation', dataset='table_fragments', scope=label)
        fragments = binding.read(lambda: source.table(label), stage='source_lookup', dataset='table_fragments', scope=label)
        if not isinstance(fragments, (tuple, list)) or not fragments:
            invalid('MISSING_TABLE_FRAGMENTS', 'Required grade table has no fragments')
        lines = []
        word_keys = set()
        fragment_keys = set()
        for fragment in fragments:
            if not isinstance(fragment, Mapping) or fragment.get('table_label') != label:
                invalid('INVALID_TABLE_FRAGMENT', 'Fragment table identity differs from requested source')
            page = fragment.get('pdf_page')
            box = fragment.get('bbox')
            rows = fragment.get('rows')
            anchors = fragment.get('label_anchors')
            if type(page) is not int or page != TABLE_PAGES[label]:
                invalid('INVALID_TABLE_PAGE', 'Fragment is outside the documented grade-table page')
            if not isinstance(box, (tuple, list)) or len(box) != 4 or any((type(v) not in (int, float) or not math.isfinite(v) for v in box)) or (box[0] > box[2]) or (box[1] > box[3]):
                invalid('INVALID_TABLE_REGION', 'Fragment requires finite ordered bounds')
            key = (page, tuple(box))
            if key in fragment_keys:
                invalid('DUPLICATE_TABLE_FRAGMENT', 'Grade table fragment is duplicated')
            fragment_keys.add(key)
            if not isinstance(rows, (tuple, list)) or not rows:
                invalid('EMPTY_TABLE_FRAGMENT', 'Grade table fragment has no positioned rows')
            words = {}
            for row in rows:
                if not isinstance(row, (tuple, list)) or not row:
                    invalid('EMPTY_TABLE_ROW', 'Required table row has no positioned words')
                row_words = []
                for word in row:
                    if not isinstance(word, Mapping):
                        invalid('INVALID_TABLE_WORD', 'Table word must be a mapping')
                    ordinal = word.get('ordinal')
                    text = word.get('text')
                    bbox = tuple((word.get(key) for key in ('x0', 'top', 'x1', 'bottom')))
                    if type(ordinal) is not int or ordinal < 1 or (not isinstance(text, str)) or (not text.strip()):
                        invalid('INVALID_TABLE_WORD', 'Word identity/text is missing')
                    if any((type(v) not in (int, float) or not math.isfinite(v) for v in bbox)) or bbox[0] > bbox[2] or bbox[1] > bbox[3]:
                        invalid('INVALID_TABLE_WORD', 'Word geometry is invalid')
                    if not box[0] <= (bbox[0] + bbox[2]) / 2 <= box[2] or not box[1] <= (bbox[1] + bbox[3]) / 2 <= box[3]:
                        invalid('TABLE_WORD_OUTSIDE_REGION', 'Word center is outside the source fragment')
                    if (page, ordinal) in word_keys:
                        invalid('DUPLICATE_TABLE_WORD', 'A table source word is repeated')
                    word_keys.add((page, ordinal))
                    words[ordinal] = word
                    row_words.append((ordinal, text, bbox))
                lines.append(dict(pdf_page=page, clause_label=label, word_ordinals=[v[0] for v in row_words], bbox=[min((v[_piping_reference_rc3('rc3:b3112.leak_sources:58:32')][_piping_reference_rc3('rc3:b3112.leak_sources:58:35')] for v in row_words)), min((v[_piping_reference_rc3('rc3:b3112.leak_sources:58:64')][_piping_reference_rc3('rc3:b3112.leak_sources:58:67')] for v in row_words)), max((v[_piping_reference_rc3('rc3:b3112.leak_sources:58:96')][_piping_reference_rc3('rc3:b3112.leak_sources:58:99')] for v in row_words)), max((v[_piping_reference_rc3('rc3:b3112.leak_sources:58:128')][_piping_reference_rc3('rc3:b3112.leak_sources:58:131')] for v in row_words))], search_text=' '.join((v[1] for v in row_words))))
            if not isinstance(anchors, (tuple, list)) or not anchors:
                invalid('MISSING_TABLE_LABEL_ANCHOR', 'Table title has no positioned label anchor')
            found = False
            for anchor in anchors:
                if not isinstance(anchor, Mapping) or not isinstance(anchor.get('word_ordinals'), (tuple, list)) or (not anchor['word_ordinals']):
                    invalid('INVALID_TABLE_LABEL_ANCHOR', 'Table title anchor requires word ordinals')
                anchor_box = anchor.get('bbox')
                if not isinstance(anchor_box, (list, tuple)) or len(anchor_box) != 4 or any((type(value) not in (int, float) or not math.isfinite(value) for value in anchor_box)) or (anchor_box[0] > anchor_box[2]) or (anchor_box[1] > anchor_box[3]):
                    invalid('INVALID_TABLE_LABEL_ANCHOR', 'Title anchor requires finite ordered geometry')
                anchor_words = []
                for ordinal in anchor['word_ordinals']:
                    if type(ordinal) is not int or ordinal not in words:
                        invalid('INVALID_TABLE_LABEL_ANCHOR', 'Title anchor references a missing source word')
                    anchor_words.append(words[ordinal]['text'])
                found = found or label in anchor_words
            if not found:
                invalid('TABLE_LABEL_NOT_PRINTED', 'Expected table label is absent from anchored source words')
        binding.lines(lines, dataset='table_fragments', scope=label, required_labels=(label,))
        tables[label] = deepcopy(list(fragments))
        fragment_hash = binding.read(lambda: provenance_sha256(tuple(fragments)), stage='source_validation', dataset='table_fragments', scope=label)
        references[label] = {'source_ref': binding.refs[-_piping_reference_rc3('rc3:b3112.leak_sources:77:54')], 'fragments_sha256': fragment_hash, 'fragment_statuses': tuple((fragment.get('status') for fragment in fragments))}
        result['source_refs'] = tuple(binding.refs)
        binding.calculated(result)
    if clauses:
        raw = binding.read(lambda: source.supplement('VII')['lines'], stage='source_lookup', dataset='supplement_spans', scope='VII')
        if not isinstance(raw, (list, tuple)) or any((not isinstance(row, Mapping) for row in raw)):
            binding.fail('INVALID_LEAK_SOURCE_LINES', 'Expected Appendix VII positioned lines', stage='source_validation', dataset='supplement_spans', scope='VII')
        result['source_lines'] = binding.lines([row for row in raw if row.get('clause_label') in clauses], dataset='supplement_spans', scope=','.join(clauses), required_labels=clauses)
    result['source_refs'] = tuple(binding.refs)
    return result

def execution_source_selection(request, result):
    """See the public API and extraction documentation."""
    if not isinstance(result, Mapping) or not isinstance(result.get('leak_grade_basis'), LeakGradeBasis):
        return None
    basis = result['leak_grade_basis']
    label = request.table_label
    return dict(requested_table=label, requested_clause=request.clause_id, evaluation_scope=basis.evaluation_scope, requested_table_filters_examples=False if basis.evaluation_scope == 'all_grade_examples' else None, example_table_labels=tuple(dict.fromkeys((row.table for row in result.get('matches', ())))) if 'matches' in result else tuple((f'VII-5.3-{grade}' for grade in basis.example_grades)), engine_table_labels=basis.source_table_labels, assigned_grade=basis.assigned_grade, requested_table_source_ref=result.get('table_source_refs', {}).get(label, {}).get('source_ref'), meaning='catalog_source_route_not_grade_filter' if basis.evaluation_scope == 'all_grade_examples' else 'caller_assignment_or_criteria_source_route')

def validate_stored_case(case, release):
    """Check persisted scope/source consistency without executing the matcher or DB."""
    result = case.get('result')
    if not isinstance(result, Mapping) or not isinstance(result.get('leak_grade_basis'), LeakGradeBasis):
        if case.get('wrapper') in _GRADE_ROUTES:
            raise ValueError('Stored leak-grade route requires its typed evaluation basis')
        return
    basis = result['leak_grade_basis']
    scope = basis.evaluation_scope
    inputs = result.get('inputs')
    if not isinstance(inputs, Mapping):
        raise ValueError('Leak-grade result requires its owned inputs')
    _validate_native_result(case, result, inputs, basis)
    if scope == 'all_grade_examples':
        matches = result.get('matches')
        if not isinstance(matches, tuple):
            raise ValueError('Leak example result requires a native match tuple')

        def valid_example(row):
            return type(row) is LeakGradeExample and type(row.grade) is int and (row.grade in _piping_reference('b3112.leak_sources:120:93')) and (row.table == f'VII-5.3-{row.grade}')
        if any((not valid_example(row) for row in matches)):
            raise ValueError('Stored leak matches have invalid example types/grade tables')
        if type(inputs.get('include_unmatched')) is not bool:
            raise ValueError('Stored leak example mode requires bool')
        grades = tuple(dict.fromkeys((row.grade for row in matches)))
        if inputs['include_unmatched']:
            reviews = result.get('example_reviews')
            if not isinstance(reviews, tuple) or any((type(row) is not LeakGradeExampleReview or not valid_example(row.example) or row.status not in ('matched', 'not_matched', 'needs_evidence') for row in reviews)):
                raise ValueError('Stored detailed leak reviews have invalid types/states')
            if tuple((row.example for row in reviews if row.status == 'matched')) != matches:
                raise ValueError('Stored leak matches differ from detailed reviews')
            examples = tuple((row.example for row in reviews))
        else:
            examples = matches
        selected = tuple(dict.fromkeys((row.table for row in examples)))
        labels = tuple(TABLE_PAGES)
        if result.get('highest_priority_example_grade') != (matches[0].grade if matches else None):
            raise ValueError('Leak example priority differs from its matches')
    elif scope == 'assignment_evidence':
        grades = ()
        labels = tuple(TABLE_PAGES)
        selected = labels
        if basis.assigned_grade != inputs.get('assigned_grade'):
            raise ValueError('Stored assignment differs from supplied field assignment')
    elif scope == 'reevaluation_criteria':
        grades = ()
        labels = ('VII-5.3-2', 'VII-5.3-3')
        selected = labels
    else:
        if basis.assigned_grade != inputs.get('grade'):
            raise ValueError('Stored action grade differs from its caller-assigned grade')
        example = result.get('enclosed_space_example_grade')
        grades = () if example is None else (example,)
        selected = tuple((f'VII-5.3-{grade}' for grade in dict.fromkeys((basis.assigned_grade, *grades))))
        labels = tuple(TABLE_PAGES) if inputs.get('percent_lel_in_enclosed_space') is not None else selected
    if basis.example_grades != grades or basis.source_table_labels != labels:
        raise ValueError('Stored grade basis does not match the evaluation scope')
    expected_basis = grade_basis(scope, labels, assigned_grade=basis.assigned_grade, example_grades=grades)
    if provenance_sha256(basis) != provenance_sha256(expected_basis):
        raise ValueError('Stored grade authority/pending basis differs from its inputs and results')
    tables = result.get('engine_source_tables')
    references = result.get('table_source_refs')
    legacy = result.get('source_tables')
    if not isinstance(tables, Mapping) or tuple(tables) != labels or (not isinstance(references, Mapping)) or (tuple(references) != labels) or (not isinstance(legacy, Mapping)) or (tuple(legacy) != selected):
        raise ValueError('Stored leak source table inventories disagree')
    expected_release = dict(release)
    expected_release.setdefault('staging_sha256', None)
    for label in labels:
        metadata = references[label]
        reference = metadata.get('source_ref') if isinstance(metadata, Mapping) else None
        if not isinstance(reference, SourceRef) or reference.dataset != 'table_fragments' or reference.requested_scope != label or (reference.source_labels != (label,)) or (reference.pdf_pages != (TABLE_PAGES[label],)) or (dict(reference.release) != expected_release) or (reference not in result.get('source_refs', ())):
            raise ValueError('Stored leak source reference identity/release differs')
        if not isinstance(tables[label], (list, tuple)) or not tables[label] or any((not isinstance(row, Mapping) for row in tables[label])):
            raise ValueError('Stored leak table fragments have an invalid shape')
        if metadata.get('fragments_sha256') != provenance_sha256(tuple(tables[label])):
            raise ValueError('Stored leak table fragment checksum differs')
        if metadata.get('fragment_statuses') != tuple((row.get('status') for row in tables[label])):
            raise ValueError('Stored fragment status declaration differs')
    for label in selected:
        if provenance_sha256(legacy[label]) != provenance_sha256(tables[label]):
            raise ValueError('Selected leak table differs from engine source')
    selector = SimpleNamespace(table_label=case.get('table_label'), clause_id=case.get('clause_id'))
    expected = execution_source_selection(selector, result)
    if provenance_sha256(case.get('source_selection')) != provenance_sha256(expected):
        raise ValueError('Stored requested table semantics/source selection differs')

def _validate_native_result(case, result, inputs, basis):
    """Bind archived output to request inputs using pure kernels, never live producers."""
    from .snapshot import Snapshot
    from . import app_vii_leak_grades as rules
    wrapper = case.get('wrapper')
    if wrapper not in _GRADE_ROUTES or basis.evaluation_scope != _GRADE_ROUTES[wrapper][0]:
        raise ValueError('Stored leak-grade wrapper and scope differ')
    bound = signature(getattr(Snapshot, wrapper)).bind(None, *case['args'], **case['inputs'])
    bound.apply_defaults()
    expected_inputs = {}
    for name, parameter in signature(getattr(Snapshot, wrapper)).parameters.items():
        if name == 'self':
            continue
        if parameter.kind is parameter.VAR_KEYWORD:
            expected_inputs.update(bound.arguments[name])
        else:
            expected_inputs[name] = bound.arguments[name]
    if provenance_sha256(inputs) != provenance_sha256(expected_inputs):
        raise ValueError(_piping_reference_rc3('rc3:b3112.leak_sources:173:86'))
    values = dict(inputs)
    kernel = getattr(rules, _GRADE_ROUTES[wrapper][1])

    def same(actual, expected, label):
        if provenance_sha256(actual) != provenance_sha256(expected):
            raise ValueError('Stored leak-grade ' + label + ' differs from its inputs')
    if wrapper == 'evaluate_appendix_vii_leak_actions':
        reading = values.pop('percent_lel_in_enclosed_space')
        same(result.get('schedule'), kernel(**values), 'action schedule')
        same(result.get('enclosed_space_example_grade'), None if reading is None else rules._enclosed_space_grade_example(reading), 'enclosed-space example')
    elif wrapper == 'review_appendix_vii_leak_examples':
        native = kernel(**values)
        if values['include_unmatched']:
            same(result.get('example_reviews'), native, 'example statuses')
            matches = tuple((row.example for row in native if row.status == 'matched'))
        else:
            matches = native
        same(result.get('matches'), matches, 'matched examples')
    else:
        native = kernel(**values)
        same(result.get('findings'), (native,) if wrapper == 'review_appendix_vii_reevaluation' else native, 'findings')
