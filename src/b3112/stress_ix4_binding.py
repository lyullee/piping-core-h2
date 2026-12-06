"""Replay the original IX4 supplementary result roles against fixed source."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
import json
from .codec import native_codec
from .stress_ix4_source_data import IX4_SOURCE_JSON

class _BoltingSource:

    def __init__(self, row):
        self.row = row
        self.data = json.loads(IX4_SOURCE_JSON)

    def _linked_rule_evidence(self, *args, **kwargs):
        return []

    def stress_notes(self, label):
        if label != 'IX-4':
            raise ValueError('Unexpected supplementary bolting source table')
        return self.data['notes']

    def stress_rows(self, label, *, spec):
        return [self.row] if label == 'IX-4' and spec == self.row['spec_token'] else []

    def _ix_stress_note_evidence(self, row, cells):
        key = '|'.join(map(str, (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.stress_ix4_binding:19:47')], row['row_in_block'])))
        if key not in self.data['thread_references']:
            raise ValueError('IX4 row lacks original thread-root source references')
        return dict(row_references=self.data['thread_references'][key])

    def _ix4_thread_root_hardness_row(self, **inputs):
        from .snapshot import Snapshot
        return Snapshot._ix4_thread_root_hardness_row(self, **inputs)

    def _gr214_ferritic_brittleness_lines(self):
        return self.data['ferritic_lines']

def validate_ix4_fields(lookup, declared):
    from .snapshot import Snapshot
    from .ix4_service_history import review_note6_leakage, review_note12_alloy_suitability
    row = lookup['source_row']
    if row['table_label'] != 'IX-4':
        return
    source = _BoltingSource(row)
    codec = native_codec()
    notes = lookup.get('note_evidence', {}).get('numbered_notes', ())
    expected = {}
    hardness = declared.get('thread_root_hardness_inputs')
    if hardness is not None:
        if not isinstance(hardness, Mapping) or 'note_applies' in hardness or 'row_lookup' in hardness:
            raise ValueError('IX4 hardness applicability comes from the original row lookup')
        expected['thread_root_hardness_review'] = Snapshot.review_ix4_thread_root_hardness(source, row_lookup=dict(spec=row['spec_token'], pdf_page=row['pdf_pages'][0], row_in_block=row['row_in_block'], row_verified=declared.get('row_verified')), **hardness)
    for note in notes:
        label = note['label']
        if label == '14' and declared.get('note14_temper_inputs') is not None:
            expected['note14_temper_review'] = Snapshot._review_ix4_note14_temper(source, note, declared['note14_temper_inputs'])
        if label == '6' and declared.get('note6_leakage_inputs') is not None:
            expected['note6_leakage_review'] = dict(findings=review_note6_leakage(**declared['note6_leakage_inputs']), source_note=note)
        if label == '12':
            expected['note12_suitability_review'] = dict(review_note12_alloy_suitability(temperature_f=declared['temperature_f'], service_suitability_verified=declared.get('note12_service_suitability_verified')), source_note=note)
        if label == '8':
            expected['note8_service_review'] = Snapshot._review_ix4_note8_service(source, note, row, declared.get('prior_service_maximum_f'), declared.get('room_temperature_service'), declared.get('verified_note8_threshold_f'))
    if row['spec_token'] == 'A194':
        products = {}
        for limit in source.data['nut_limits']:
            product = limit.get('source_product_row')
            if product is not None and (product['pdf_page'], product['row_in_block']) == (row['pdf_pages'][_piping_reference_rc3('rc3:b3112.stress_ix4_binding:61:104')], row['row_in_block']):
                products[limit['grade']] = Snapshot._review_ix4_a194_nut_limit(source, limit, unit='F', metal_temperature=declared['temperature_f'], carbon_percent=declared.get('carbon_percent'), note9_impact_test_met=declared.get('note9_impact_test_met'), l7_impact_test_met=declared.get('l7_impact_test_met'))
        expected['product_temperature_reviews'] = products

    def projection(value):
        if isinstance(value, Mapping):
            return {k: projection(v) for k, v in value.items() if k != 'rule_evidence'}
        if isinstance(value, list):
            return [projection(v) for v in value]
        if isinstance(value, tuple):
            return tuple((projection(v) for v in value))
        return value
    fields = _piping_reference('b3112.stress_ix4_binding:70:11')
    for key in fields:
        if (key in expected) != (key in lookup) or (key in expected and codec.dumps(projection(lookup[key])) != codec.dumps(projection(expected[key]))):
            raise ValueError('IX4 supplementary review contradicts original inputs/source: ' + key)
