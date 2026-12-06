"""Source attachments for native stress review roles left outside calculations."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import json
from .codec import native_codec
from .stress_source_binding import validate_source_row
from .stress_review_attachment_source_data import ANNEALED_ATTACHMENTS_JSON

def validate_review_attachments(lookup, declared, notes):
    labels = {note['label'] for note in notes}
    codec = native_codec()

    def match(actual, expected, role):
        if codec.dumps(actual) != codec.dumps(expected):
            raise ValueError('Stress review attachment differs from the fixed native source: ' + role)
    if '40' in labels:
        from .snapshot import Snapshot
        from .stress_inherited_rule_binding import _InheritedRuleSource
        spans = Snapshot._gr214_material_source_spans(_InheritedRuleSource())
        match(lookup['note40_killed_steel_review'].get('referenced_clause_lines'), spans['(2)(-c)'], 'Note40 GR2.1.4')
    if 'note6_final_heat_treatment_review' in lookup:
        from .stress_nested_rule_binding import NestedRuleSource
        expected = NestedRuleSource().requirements(candidate_id=_piping_reference_rc3('rc3:b3112.stress_review_attachments:21:62'))
        if len(expected) != 1:
            raise ValueError('Fixed Note6 source requirement is not unique')
        match(lookup['note6_final_heat_treatment_review'].get('source_requirements'), expected, 'Note6 requirement')
    if '29' in labels:
        key = '|'.join(map(str, validate_source_row(lookup['source_row'])))
        data = json.loads(ANNEALED_ATTACHMENTS_JSON)
        if key not in data:
            raise ValueError('Note29 source row lacks its fixed attachment profile')
        expected = dict(data[key])
        item = lookup['note29_joined_material_review']
        if declared.get('joining_method') not in {'welded', 'brazed', 'soldered'}:
            expected.pop('annealed_row_candidates', None)
        for field in ('source_temper_words', 'annealed_row_candidates'):
            if (field in item) != (field in expected):
                raise ValueError('Note29 attachment presence contradicts the native joining role: ' + field)
            if field in expected:
                match(item[field], expected[field], 'Note29 ' + field)
