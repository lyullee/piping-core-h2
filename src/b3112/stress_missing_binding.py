"""Bind direct no-row results to the fixed native row universe and call."""
import json
from collections.abc import Mapping
from types import MethodType
from .codec import native_codec
from .stress_selector_binding import SelectorSource

class _MissingSource:
    """See the public API and extraction documentation."""

    def stress_rows(self, *args, **kwargs):
        return []

    def __getattr__(self, name):
        from .snapshot import Snapshot
        return MethodType(getattr(Snapshot, name), self)

    def stress_notes(self, label):
        if label == 'IX-1A':
            from .stress_cast_exposure_source_data import CASTING_SOURCE_JSON
            data = json.loads(CASTING_SOURCE_JSON)
            return [data['note52']]
        if label == 'IX-4':
            from .stress_ix4_source_data import IX4_SOURCE_JSON
            return json.loads(IX4_SOURCE_JSON)['notes']
        raise ValueError('Unexpected missing-row stress note table')

    def requirements(self, *, table_label, candidate_id):
        from .stress_cast_exposure_source_data import CASTING_SOURCE_JSON
        row = json.loads(CASTING_SOURCE_JSON)['requirement53']
        if table_label != 'IX-1A' or candidate_id != row['id']:
            raise ValueError('Unexpected missing-row stress requirement')
        return [row]

    def _linked_rule_evidence(self, *args, **kwargs):
        return []

def validate_direct_missing_row(lookup, declared, kind):
    if kind not in ('ix1a_lookup', 'ix4_lookup') or lookup.get('source_row') is not None:
        return
    label = 'IX-1A' if kind == 'ix1a_lookup' else 'IX-4'
    rows = [row for row in SelectorSource().stress_rows(label, spec=declared['spec'].strip().upper()) if row['pdf_pages'][0] == declared['pdf_page'] and row['row_in_block'] == declared['row_in_block']]
    if rows:
        raise ValueError('Stored stress lookup erased an existing selected source row')
    source = _MissingSource()
    method = source.review_ip_allowable_stress if label == 'IX-1A' else source.review_ip_bolting_design_stress
    expected = method(**declared)

    def projection(value):
        if isinstance(value, Mapping):
            return {k: projection(v) for k, v in value.items() if k != 'rule_evidence'}
        if isinstance(value, list):
            return [projection(v) for v in value]
        if isinstance(value, tuple):
            return tuple((projection(v) for v in value))
        return value
    codec = native_codec()
    if codec.dumps(projection(lookup)) != codec.dumps(projection(expected)):
        raise ValueError('Missing stress row status/evidence/attachments contradict the native request')
