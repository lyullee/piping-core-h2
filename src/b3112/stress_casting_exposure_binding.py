"""Bind casting/exposure advisories to original inputs and fixed source."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction
import json, re
from .codec import native_codec
from .stress_cast_exposure_source_data import CASTING_SOURCE_JSON, EXPOSURE_SOURCE_NATIVE_JSON

def validate_casting_exposure(lookup, declared):
    from .ix1a_material_notes import review_note52_casting_impregnation, review_note53_casting_constituents
    from .gr214_fluid_service import review_austenitic_sensitization
    from .fluid_service_api import validate_request
    codec = native_codec()
    source = json.loads(CASTING_SOURCE_JSON)
    row = lookup['source_row']
    if row['table_label'] != 'IX-1A':
        return

    def fields_match(label, actual, expected):
        if not isinstance(actual, Mapping) or any((key not in actual or codec.dumps(actual[key]) != codec.dumps(value) for key, value in expected.items())):
            raise ValueError(f'Note{label} review contradicts original inputs/source/units')
    group = row.get('product_group')
    heading = None
    applies = None
    if group is not None:
        word = group['source_heading']
        heading = dict(kind='word', ordinal=word['ordinal'], payload=word, bbox=[word[key] for key in ('x0', 'top', 'x1', 'bottom')])
        if declared.get('row_verified') is True:
            applies = _piping_reference('b3112.stress_casting_exposure_binding:28:20') <= set(re.findall('\\((\\d+)\\)', word['text']))
    row_evidence = dict(note_applies=applies, source_heading=heading, source_row=row)
    for label, input_key, result_key in _piping_reference('b3112.stress_casting_exposure_binding:30:38'):
        evidence = declared.get(input_key)
        if evidence is None:
            if result_key in lookup:
                raise ValueError(f'Unrequested Note{label} casting review')
            continue
        if not isinstance(evidence, Mapping) or 'note_applies' in evidence:
            raise ValueError(f'Note{label} casting applicability comes from the original source heading')
        if label == '52':
            finding = review_note52_casting_impregnation(**evidence, note_applies=applies)
            expected = dict(finding=finding, source_note=source['note52'], row_evidence=row_evidence)
        else:
            match = re.search('less than (\\d+)%', source['requirement53']['raw_text'])
            if match is None:
                raise ValueError('Note53 fixed source multiplier is unreadable')
            review = review_note53_casting_constituents(**{**evidence, 'note_applies': applies, 'multiplier': Fraction(int(match[_piping_reference_rc3('rc3:b3112.stress_casting_exposure_binding:47:123')]), _piping_reference_rc3('rc3:b3112.stress_casting_exposure_binding:47:127'))})
            expected = dict(review, row_evidence=row_evidence)
        fields_match(label, lookup.get(result_key), expected)
    notes = lookup['note_evidence']['numbered_notes']
    if not any((n['label'] == '22' for n in notes)):
        return
    item = lookup.get('note22_carbide_precipitation_review')
    fields_match('22', item, dict(referenced_clause_lines=source['note22_reference_lines']))
    evidence = declared.get('note22_exposure_inputs')
    if evidence is None:
        if 'exposure_review' in item:
            raise ValueError('Unrequested Note22 exposure review')
        return
    if not isinstance(evidence, Mapping) or {'pressure_containing', 'austenitic_stainless'} & set(evidence):
        raise ValueError('Note22 exposure cannot override native pressure/austenitic applicability')
    inputs = dict(pressure_containing=True, austenitic_stainless=True, **evidence)
    validate_request('austenitic_sensitization', inputs)
    fixed = codec.loads(EXPOSURE_SOURCE_NATIVE_JSON)
    expected = review_austenitic_sensitization(**inputs, exposure_ranges=fixed['criteria_inputs']['exposure_ranges'])
    fields_match('22', item.get('exposure_review'), dict(fixed, **expected))
    from .stress_inherited_rule_binding import validate_inherited_rule_proof
    validate_inherited_rule_proof(item['exposure_review'], expected['findings'], clause='GR-2.1.4', wrapper='review_gr_fluid_service_material', handler='review_austenitic_sensitization', inputs={**inputs, 'kind': 'austenitic_sensitization'})
