"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from .codec import native_codec
from .provenance import provenance_sha256
from .stress_source_binding import validate_source_row, validate_lookup_source_profile, _digest
from .stress_source_data import ANNEALED_HANDOFFS, FITTING_GRADE_DIGESTS

def _match_original(row, lookup, declared, kind):
    from .ip226_stress_limits import _validate_lookup_row_selection
    key = validate_source_row(row)
    if key[0] != 'IX-1A' or declared.get('row_verified') is not True:
        raise ValueError('Stress handoff requires a verified original IX-1A row')
    if kind == 'ix1a_lookup' and (type(declared.get('row_in_block')) is not int or key[2] != declared['row_in_block'] or declared.get('pdf_page') not in row['pdf_pages']):
        raise ValueError('Stress handoff original row contradicts its request')
    _validate_lookup_row_selection({**lookup, 'source_row': row}, declared, kind, 'IX-1A')
    return key

def _annealed(lookup, declared, kind):
    from .snapshot import Snapshot
    from .ix1a_material_notes import review_note15_tensile_verification
    meta = lookup['note29_annealed_substitution']
    if not isinstance(meta, Mapping) or set(meta) != {'original_row', 'review'}:
        raise ValueError('Invalid annealed stress handoff')
    row = meta['original_row']
    key = _match_original(row, lookup, declared, kind)
    allowed = ANNEALED_HANDOFFS.get((key, declared.get('joining_method')))
    if allowed is None or provenance_sha256(meta['review']) != allowed[0]:
        raise ValueError('Annealed handoff differs from the pinned Note29 source/candidates')
    adopted = validate_source_row(lookup['source_row'])
    selected = declared.get('verified_annealed_row_in_block')
    if type(selected) is not int or selected != adopted[2] or adopted not in allowed[1]:
        raise ValueError('Annealed handoff does not select its verified source candidate')
    findings = review_note15_tensile_verification(**declared.get('tensile_test_inputs') or {})
    if any((f.status not in ('met', 'not_applicable') for f in findings)):
        raise ValueError('Annealed handoff original tensile evidence is unresolved or failed')

    class OriginalRow:

        def stress_rows(self, label, *, spec):
            return [deepcopy(row)] if label == key[0] and spec == row['spec_token'] else []

        def _ix_stress_note_evidence(self, *args):
            return {}

        def requirements(self, *, candidate_id):
            if candidate_id != 'd3a816a64768aa3833a21d43':
                raise ValueError('Unexpected source query in original stress admission')
            return []
    admission = {k: declared.get(k) for k in _piping_reference('b3112.stress_lookup_handoff:42:8')}
    admission.update(spec=row['spec_token'], pdf_page=key[1], row_in_block=key[2])
    original = Snapshot._review_ix_stress(OriginalRow(), 'IX-1A', **admission)
    if original['status'] != 'met':
        raise ValueError('Annealed handoff original source admission is unresolved or failed')
    forwarded = _piping_reference('b3112.stress_lookup_handoff:46:14')
    effective = {k: declared[k] for k in forwarded if k in declared}
    effective.update(spec=row['spec_token'], pdf_page=key[1], row_in_block=selected, row_verified=True, cell_and_notes_verified=declared.get('annealed_cell_and_notes_verified'), minimum_temperature_met=declared.get('annealed_minimum_temperature_met'), heat_treatment='annealed')
    return ('ix1a_lookup', effective)

def _fitting(lookup, declared, kind, *, allow_unselected=False):
    from .ix1a_material_notes import review_note31_seamless_fitting, review_high_temperature_carbon
    original = lookup['note31_original_fitting_row_review']
    review = lookup.get('note31_seamless_fitting_review')
    if not isinstance(original, Mapping) or not isinstance(review, Mapping) or declared.get('seamless_fitting') is not True:
        raise ValueError('Comparable fitting handoff lacks its original request/review')
    _match_original(original.get('source_row'), lookup, declared, kind)
    if 'note_evidence' in original:
        validate_lookup_source_profile(original, allow_pending=True)
    else:
        from .stress_source_admission import validate_source_admission
        validate_source_admission(original, declared, require_resolved=False)
    from .ip226_stress_limits import _validate_material_note_inputs
    _validate_material_note_inputs({**original, 'note31_seamless_fitting_review': review}, declared, require_resolved=False)
    from .stress_auxiliary_binding import with_material_note_context
    notes = with_material_note_context(original)['note_evidence']['numbered_notes']
    note31 = [n for n in notes if n['label'] == '31']
    if len(note31) != 1 or _digest(review.get('source_note')) != _digest(note31[0]):
        raise ValueError('Comparable fitting handoff has another Note31 source')
    inputs = dict(declared.get('seamless_fitting_inputs') or {})
    stress_inputs = inputs.pop('a240_stress_inputs', None) or {}
    if not isinstance(stress_inputs, Mapping) or {'spec', 'pdf_page', 'temperature_f'} & set(stress_inputs):
        raise ValueError('Comparable fitting cell inputs must use its adopted specification/page/temperature')
    expected = review_note31_seamless_fitting(**inputs)
    codec = native_codec()
    if not expected['use_basis_minimum_temperature_and_stress'] or any((f.status != 'met' for f in expected['findings'])):
        raise ValueError('Comparable fitting original qualification is unresolved or failed')
    if any((codec.dumps(review.get(k)) != codec.dumps(v) for k, v in expected.items())):
        raise ValueError('Comparable fitting review contradicts original evidence')
    findings = []
    for note in notes:
        if note['label'] in _piping_reference('b3112.stress_lookup_handoff:77:28'):
            findings.append(review_high_temperature_carbon(note_label=note['label'], temperature_f=declared['temperature_f'], material_carbon_percent=declared.get('material_carbon_percent')))
    findings.extend(expected['findings'])
    if any((f.status not in ('met', 'not_applicable') for f in findings)) or codec.dumps(tuple(findings)) != codec.dumps(original.get('material_condition_findings')):
        raise ValueError('Comparable fitting original material conditions are unresolved or inconsistent')
    grade = expected['comparable_a240_grade'].strip().upper()
    selection = review.get('a240_grade_lookup')
    if FITTING_GRADE_DIGESTS.get(grade) != _digest(selection):
        raise ValueError('Comparable fitting grade candidates differ from pinned source')
    candidates = selection['candidates']
    number = stress_inputs.get('row_in_block')
    selected = [c for c in candidates if c['row_in_block'] == number] if number is not None else candidates
    basis = review.get('a240_stress_basis_review')
    body = {k: v for k, v in lookup.items() if k not in ('note31_original_fitting_row_review', 'note31_seamless_fitting_review', 'candidates')}
    if codec.dumps(body) != codec.dumps(basis):
        raise ValueError('Comparable fitting result differs from its recorded adopted basis')
    if allow_unselected and number is None and (len(selected) > 1):
        if codec.dumps(body) != codec.dumps(dict(status='comparable_row_required', allowable_stress_psi=None)):
            raise ValueError('Unselected fitting candidates cannot declare an adopted stress result')
        return (kind, declared)
    if len(selected) != 1:
        raise ValueError('Comparable fitting handoff requires one adopted grade row')
    candidate = selected[0]
    adopted = validate_source_row(lookup['source_row'])
    if adopted != ('IX-1A', candidate['pdf_page'], candidate['row_in_block']):
        raise ValueError('Comparable fitting handoff adopted another row')
    effective = {k: v for k, v in stress_inputs.items() if k != 'row_in_block'}
    effective.update(spec=candidate['spec'], pdf_page=candidate['pdf_page'], row_in_block=candidate['row_in_block'], temperature_f=declared['temperature_f'])
    return ('ix1a_lookup', effective)

def effective_lookup_inputs(lookup, declared, kind, *, allow_unselected=False):
    annealed = 'note29_annealed_substitution' in lookup
    fitting = 'note31_original_fitting_row_review' in lookup
    if annealed and fitting:
        raise ValueError('Conflicting stress row handoff mechanisms')
    if annealed:
        return _annealed(lookup, declared, kind)
    if fitting:
        return _fitting(lookup, declared, kind, allow_unselected=allow_unselected)
    return (kind, declared)
