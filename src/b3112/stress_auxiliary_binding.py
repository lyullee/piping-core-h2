"""Original native auxiliary conditions and source-derived stress metadata."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction
import json, re
from .codec import native_codec
from .stress_source_binding import validate_source_row
from .stress_aux_source_data import AUX_SOURCE_JSON

def with_material_note_context(lookup):
    """Reconstruct only native note labels for a pending omitted attachment."""
    if 'note_evidence' in lookup:
        return lookup
    row = lookup.get('source_row')
    key = validate_source_row(row)
    data = json.loads(AUX_SOURCE_JSON)
    context = data['empty_contexts'].get('|'.join(map(str, key)))
    if context is None:
        raise ValueError('Stress source lacks its fixed native note context')
    notes = {name: [data['notes'][identifier] for identifier in identifiers] for name, identifiers in context.items()}
    return {**lookup, 'note_evidence': notes}

def validate_auxiliary_fields(lookup, declared, aggregate, *, require_resolved):
    from .snapshot import Snapshot
    from .ix1a_material_notes import review_high_temperature_heat_treatment, review_graphitization_note
    from .gr52_operations import _work_control_finding
    row = lookup['source_row']
    codec = native_codec()
    strengths = Snapshot._ix_strengths_from_row(row)
    if codec.dumps(lookup.get('tabulated_strengths')) != codec.dumps(strengths):
        raise ValueError('Tabulated strengths contradict their original source row/units/words')
    if row['table_label'] != 'IX-1A':
        return
    from .stress_casting_exposure_binding import validate_casting_exposure
    validate_casting_exposure(lookup, declared)
    notes = {n['label']: n for n in lookup['note_evidence']['numbered_notes']}

    def check(label, item, expected):
        if not isinstance(item, Mapping) or codec.dumps(item.get('source_note')) != codec.dumps(notes[label]) or any((k not in item or codec.dumps(item[k]) != codec.dumps(v) for k, v in expected.items())):
            raise ValueError(f'Note{label} auxiliary review contradicts original inputs/source')

    def aggregate_matches(label, expected):
        fields = {f.field for f in expected}
        actual = tuple((f for f in aggregate if f.field in fields))
        if codec.dumps(actual) != codec.dumps(expected):
            raise ValueError(f'Note{label} aggregate contradicts native findings')
        if require_resolved and any((f.status not in ('met', 'not_applicable') for f in expected)):
            raise ValueError(f'Note{label} auxiliary requirement is unresolved or failed')
    labels = [label for label in notes if label in _piping_reference('b3112.stress_auxiliary_binding:47:49')]
    items = lookup.get('high_temperature_heat_treatment_reviews')
    if labels:
        if not isinstance(items, (list, tuple)) or len(items) != len(labels):
            raise ValueError('Note25/26 review/source roles differ')
        findings = []
        for label, item in zip(labels, items):
            text = ''.join((''.join(line['raw_text'].split()) for line in notes[label]['lines']))
            temperatures = re.findall('\\(([\\d,]+)(?:°|�+)F\\)', text)
            if len(temperatures) != 2:
                raise ValueError('Note25/26 original temperatures are unreadable')
            trigger, minimum = (int(value.replace(',', '')) for value in temperatures)
            expected = review_high_temperature_heat_treatment(note_label=label, temperature_f=declared['temperature_f'], trigger_f=trigger, minimum_treatment_f=minimum, **declared.get('high_temperature_heat_treatment_inputs') or {})
            check(label, item, dict(findings=expected, trigger_f=trigger, minimum_treatment_f=minimum))
            findings.extend(expected)
        aggregate_matches('25/26', tuple(findings))
    elif items is not None:
        raise ValueError('Unrelated Note25/26 review')
    key = 'note28_welded_construction_review'
    if '28' in notes and declared.get('welded_construction') is not None:
        words = row['temper_cell']['source_words']
        temper = words[0]['text'] if len(words) == 1 else None
        suitable = None if temper is None else 'O' in temper.split(',') or temper.endswith('wld.')
        finding = _work_control_finding('welded_aluminum_stress_basis_matches_row', _piping_reference_rc3('rc3:b3112.stress_auxiliary_binding:70:81'), declared['welded_construction'], suitable, page=216)
        expected = dict(finding=finding, source_temper_words=words)
        item = lookup.get(key)
        if declared['welded_construction'] is True and suitable is False:
            data = json.loads(AUX_SOURCE_JSON)
            identity = '|'.join(map(str, (row['table_label'], row['pdf_pages'][_piping_reference_rc3('rc3:b3112.stress_auxiliary_binding:76:75')], row['row_in_block'])))
            expected['candidate_rows'] = data['welded_candidates'].get(identity)
            if expected['candidate_rows'] is None:
                raise ValueError('Note28 source candidate profile is missing')
        elif isinstance(item, Mapping) and 'candidate_rows' in item:
            raise ValueError('Unrequested Note28 candidate list')
        check('28', item, expected)
        aggregate_matches('28', (finding,))
    elif key in lookup or any((f.field == 'welded_aluminum_stress_basis_matches_row' for f in aggregate)):
        raise ValueError('Unrequested Note28 review/finding')
    labels = [label for label in notes if label in _piping_reference('b3112.stress_auxiliary_binding:83:49')]
    items = lookup.get('graphitization_reviews')
    if declared.get('graphitization_inputs') is not None:
        if not isinstance(items, (list, tuple)) or len(items) != len(labels):
            raise ValueError('Graphitization review/source roles differ')
        data = json.loads(AUX_SOURCE_JSON)
        for label, item in zip(labels, items):
            basis = data['graphitization'][label]
            finding = review_graphitization_note(note_label=label, temperature_f=declared['temperature_f'], threshold_f=basis['threshold_f'], **declared['graphitization_inputs'])
            check(label, item, dict(basis, finding=finding))
    elif items is not None:
        raise ValueError('Unrequested graphitization review')
    key = 'note21_yield_strength_basis'
    if '21' in notes:
        strength = strengths['strengths']['yield']
        check('21', lookup.get(key), dict(basis='similar_material_yield_strengths', tabulated_yield_ksi=strength['value_ksi'], source_yield_words=strength['source_words']))
    elif key in lookup:
        raise ValueError('Unrelated Note21 yield basis')
    key = 'note43_tabulated_stress_basis'
    if '43' in notes:
        text = ''.join((line['raw_text'] for line in notes['43']['lines']))
        match = re.search('(\\d+)%ofthoseforthecorrespondingcorematerial', text)
        if match is None:
            raise ValueError('Note43 original stress fraction is unreadable')
        check('43', lookup.get(key), dict(fraction_of_core_material_stress=Fraction(int(match[_piping_reference_rc3('rc3:b3112.stress_auxiliary_binding:110:92')]), _piping_reference_rc3('rc3:b3112.stress_auxiliary_binding:110:96'))))
    elif key in lookup:
        raise ValueError('Unrelated Note43 stress basis')
