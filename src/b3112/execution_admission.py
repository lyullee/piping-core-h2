"""Strict stored-call registration against independently verified releases.

The payload cannot supply its own registry. Unknown catalog revisions require
an explicitly reviewed profile; generic historical archives are unaffected.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections import Counter
from collections.abc import Mapping
from functools import lru_cache
from inspect import signature
import hashlib, json
from .provenance import SourceSnapshot
from .execution_admission_data import PAYLOAD_JSON, PAYLOAD_SHA256

def _canonical(value):

    def plain(item):
        if isinstance(item, Mapping):
            return {key: plain(v) for key, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [plain(v) for v in item]
        if type(item) in (str, int, float, bool, type(None)):
            return item
        raise ValueError('Registered catalog/source provenance requires native JSON values')
    return json.dumps(plain(value), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)

@lru_cache(maxsize=1)
def _profiles():
    if hashlib.sha256(PAYLOAD_JSON.encode()).hexdigest() != PAYLOAD_SHA256:
        raise ValueError('Registered catalog route profile digest mismatch')
    return tuple((SourceSnapshot(row) for row in json.loads(PAYLOAD_JSON)))

def release_profile(release):
    keys = ('edition', 'document_sha256', 'catalog_sha256')
    matches = [row for row in _profiles() if all((release.get(k) == row['release'][k] for k in keys))]
    if len(matches) != 1:
        raise ValueError('Unsupported registered catalog route profile; retain as history or qualify the release explicitly')
    return matches[0]

def validate_stored_route(case, release):
    from .api import _request_selector
    from .snapshot import Snapshot
    selector, value = _request_selector('stored-case', case['wrapper'], case['clause_id'], case.get('table_label'))
    profile = release_profile(release)
    expected = [row for row in profile['routes'] if row.get(selector) == value and row.get('wrapper') == case['wrapper']]
    if not expected:
        raise ValueError(_piping_reference_rc3('rc3:b3112.execution_admission:46:34'))
    target = getattr(Snapshot, case['wrapper'], None)
    if case['wrapper'].startswith('_') or not callable(target):
        raise ValueError(_piping_reference_rc3('rc3:b3112.execution_admission:48:77'))
    if type(case['args']) is not tuple or not isinstance(case['inputs'], Mapping):
        raise ValueError('Stored registered call requires tuple args and mapping inputs')
    try:
        bound = signature(target).bind(None, *case['args'], **case['inputs'])
    except TypeError as error:
        raise ValueError('Stored registered call contradicts the native signature') from error
    operation = case['args'][0] if case['args'] else case['inputs'].get('operation')
    operations = {row.get('operation') for row in expected}
    if None not in operations and (not isinstance(operation, str) or operation not in operations):
        raise ValueError('Stored operation has no registered catalog route')
    expected = [row for row in expected if row.get('operation') is None or row['operation'] == operation]
    if 'entry_point' in bound.arguments:
        expected = [row for row in expected if row.get('entry_point') == bound.arguments['entry_point']]
    effective = {**case['inputs'], **bound.arguments}
    expected = [row for row in expected if all((key not in row or effective.get(key) == row[key] for key in ('kind', 'role'))) and all((effective.get(key) == value for key, value in row.get('wrapper_inputs', {}).items()))]
    links = case['catalog_links']
    if not expected or not isinstance(links, list) or any((not isinstance(row, Mapping) for row in links)) or (Counter((_canonical(row) for row in links)) != Counter((_canonical(row) for row in expected))):
        raise ValueError('Stored catalog route provenance differs from independently registered source rows')

def validate_weld_envelope_case(case, release):
    if case.get('wrapper') != 'weld_end_envelope_limits':
        return
    from .codec import native_codec
    from .gr34_weld_construction import weld_end_envelope_limits
    source = release_profile(release)['envelope']
    figure = source['figure']
    formula = source['formula']
    expected = weld_end_envelope_limits(formula=formula, **case['inputs'])
    payload = case['result']
    source_fields = dict(figure=figure, formula_evidence=formula, figure_note_evidence=[label for region in figure.get('regions', ()) for label in region.get('labels', ()) if label.get('kind') == 'note_summary'], source_lines=source['source_lines'])
    if not isinstance(payload, Mapping) or set(payload) != set(expected) | set(source_fields):
        raise ValueError('Stored weld envelope result/source field inventory differs')
    codec = native_codec()
    if any((codec.dumps(payload[key]) != codec.dumps(value) for key, value in expected.items())):
        raise ValueError('Stored weld envelope limits or decision contradict original inputs and pinned formula')
    if any((_canonical(payload[key]) != _canonical(value) for key, value in source_fields.items())):
        raise ValueError('Stored weld envelope original figure,formula,notes or source lines differ')
