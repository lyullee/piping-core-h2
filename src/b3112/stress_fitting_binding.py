"""Original Note31 reviews, including retained-parent/unselected child states."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from .codec import native_codec
from .stress_source_binding import _digest
from .stress_source_data import FITTING_GRADE_DIGESTS

def validate_fitting_review(lookup, declared, notes, aggregate, *, require_resolved):
    from .ix1a_material_notes import review_note31_seamless_fitting
    from .gr52_operations import _work_control_finding
    note = next((n for n in notes if n['label'] == '31'), None)
    item = lookup.get('note31_seamless_fitting_review')
    codec = native_codec()
    if note is None:
        if item is not None and 'note31_original_fitting_row_review' not in lookup:
            raise ValueError('Unrelated Note31 fitting review')
        return
    if not isinstance(item, Mapping) or _digest(item.get('source_note')) != _digest(note):
        raise ValueError('Note31 fitting review lacks its original source')
    seamless = declared.get('seamless_fitting')
    if seamless is not None and type(seamless) is not bool:
        raise ValueError('Note31 applicability requires bool or None')
    if seamless is not True:
        if declared.get('seamless_fitting_inputs') is not None:
            raise ValueError('Note31 fitting evidence requires applicability')
        expected = dict(findings=(_work_control_finding('seamless_fitting_applicability_resolved', _piping_reference_rc3('rc3:b3112.stress_fitting_binding:24:12'), None if seamless is None else False, None, page=_piping_reference_rc3('rc3:b3112.stress_fitting_binding:24:82')),))
    else:
        inputs = dict(declared.get('seamless_fitting_inputs') or {})
        stress_inputs = inputs.pop('a240_stress_inputs', None) or {}
        if not isinstance(stress_inputs, Mapping) or {'spec', 'pdf_page', 'temperature_f'} & set(stress_inputs):
            raise ValueError('Note31 adopted specification/page/temperature are owned by the source')
        expected = review_note31_seamless_fitting(**inputs)
        if expected['use_basis_minimum_temperature_and_stress']:
            grade = expected['comparable_a240_grade']
            selection = item.get('a240_grade_lookup')
            if grade:
                grade = grade.strip().upper()
                digest = FITTING_GRADE_DIGESTS.get(grade)
                if digest is None:
                    if selection != dict(grade=grade, status='no_match', candidates=[]):
                        raise ValueError('Note31 unknown grade cannot invent source candidates')
                elif _digest(selection) != digest:
                    raise ValueError(_piping_reference_rc3('rc3:b3112.stress_fitting_binding:39:65'))
                candidates = selection['candidates']
            else:
                if selection is not None:
                    raise ValueError('Note31 unselected grade has invented candidates')
                candidates = []
            number = stress_inputs.get('row_in_block')
            if number is not None and (type(number) is not int or number < 1):
                raise ValueError('Note31 row number must be positive')
            selected = [c for c in candidates if c['row_in_block'] == number] if number is not None else candidates
            if number is not None and (not selected):
                raise ValueError('Note31 selected row is outside original grade candidates')
            basis = item.get('a240_stress_basis_review')
            if len(selected) != 1:
                if codec.dumps(basis) != codec.dumps(dict(status='comparable_row_required', allowable_stress_psi=None)):
                    raise ValueError('Note31 unselected grade cannot claim an adopted stress basis')
            elif any((f.status != 'met' for f in expected['findings'])):
                status = 'fitting_requirements_not_met' if any((f.status == 'not_met' for f in expected['findings'])) else 'fitting_evidence_required'
                if codec.dumps(basis) != codec.dumps(dict(status=status, allowable_stress_psi=None)):
                    raise ValueError('Note31 failed/missing qualification cannot claim an adopted basis')
            else:
                candidate = selected[0]
                producer = {key: value for key, value in stress_inputs.items() if key != 'row_in_block'}
                producer.update(spec=candidate['spec'], pdf_page=candidate['pdf_page'], row_in_block=candidate['row_in_block'], temperature_f=declared['temperature_f'])
                from .ip226_stress_limits import _resolved_limits_call
                _resolved_limits_call(dict(ix1a_lookup=producer), dict(stress_lookup=basis))
        elif stress_inputs or 'a240_stress_basis_review' in item:
            raise ValueError('Note31 A240 basis requires the A276 route')
    if any((key not in item or codec.dumps(item[key]) != codec.dumps(value) for key, value in expected.items())):
        raise ValueError('Note31 fitting findings/basis contradict original inputs')
    fields = {f.field for f in expected['findings']}
    actual = tuple((f for f in aggregate if f.field in fields))
    if codec.dumps(actual) != codec.dumps(expected['findings']):
        raise ValueError('Note31 material aggregate differs')
    if require_resolved and any((f.status not in ('met', 'not_applicable') for f in expected['findings'])):
        raise ValueError('Note31 fitting qualification is unresolved or failed')
