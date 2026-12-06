"""Source/declaration replay for the six registered direct Appendix IX routes."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from copy import deepcopy
from functools import lru_cache
from inspect import signature
import hashlib
from .codec import native_codec
from .ix1b_binding import _canonical
from .stress_selector_binding import SelectorSource
LOOKUPS = {'review_ip_allowable_stress': 'ix1a_lookup', 'review_ip_bolting_design_stress': 'ix4_lookup'}
HELPERS = frozenset(('review_ix1a_note10_material', 'review_ix1a_note34_wps', 'review_ix1a_note56_material'))
CSA = 'review_ix1a_csa_pipe_stress'

@lru_cache(maxsize=1)
def _data():
    from .as_helper_source_data import DATA_PACKET, DATA_SHA256
    if hashlib.sha256(DATA_PACKET.encode()).hexdigest() != DATA_SHA256:
        raise ValueError('Original AS helper source packet changed')
    return native_codec().loads(DATA_PACKET)

class _HelperSource(SelectorSource):

    def stress_note_links(self, label, *, spec=None):
        return deepcopy([r for r in _data()['links'] if r['table_label'] == label and (spec is None or r['spec_token'] == spec)])

    def ix1a_note56_markers(self):
        return deepcopy(_data()['markers'])

    def stress_notes(self, label):
        return [deepcopy(_data()['note50'])] if label == 'IX-1A' else []

    def requirements(self, *, candidate_id, table_label, include_citations=False):
        if table_label != 'IX-1A' or candidate_id not in _data()['requirements']:
            raise ValueError('Unsupported original AS helper requirement')
        return deepcopy(_data()['requirements'][candidate_id]['cited' if include_citations else 'plain'])

    def __getattr__(self, name):
        if name not in HELPERS | {'review_ix1a_note10_safeguarding', 'review_ix1a_note56_qualification', 'ix1a_csa_pipe_equivalence', 'review_ix1a_csa_pipe_equivalence'}:
            raise AttributeError(name)
        from types import MethodType
        from .snapshot import Snapshot
        return MethodType(getattr(Snapshot, name), self)

def validate_stored_case(case, release):
    name = case.get('wrapper')
    if name not in LOOKUPS and name not in HELPERS and (name != CSA):
        return
    values = case.get('inputs')
    args = case.get('args', ())
    payload = case.get('result')
    if case.get('clause_id') != 'IX-4' or case.get('provider_bindings') or (not isinstance(values, Mapping)) or (not isinstance(args, (tuple, list))) or (not isinstance(payload, Mapping)):
        raise ValueError('Direct AS source review has the wrong clause/input/result/provider roles')
    profile = _data()['release']
    if any((release.get(k) != profile[k] for k in ('edition', 'document_sha256'))):
        raise ValueError('Direct AS review belongs to a different original document')
    from .snapshot import Snapshot
    try:
        bound = signature(getattr(Snapshot, name)).bind(None, *args, **dict(values))
    except TypeError as exc:
        raise ValueError('Direct AS inputs do not bind their native operation') from exc
    if name in LOOKUPS:
        from .ip226_stress_limits import _resolved_limits_call
        _resolved_limits_call({LOOKUPS[name]: dict(values)}, {'stress_lookup': payload})
        return
    frame = _HelperSource()
    if name in HELPERS:
        try:
            expected = getattr(frame, name)(*args, **dict(values))
        except TypeError as exc:
            raise ValueError('Direct AS helper declarations do not bind') from exc
        if _canonical(payload) != _canonical(expected):
            raise ValueError('Direct AS helper result contradicts original source/declarations')
        return
    bound.apply_defaults()
    v = bound.arguments
    equivalence = frame.review_ix1a_csa_pipe_equivalence(v['grade'], produced_to_csa_z245_1=v['produced_to_csa_z245_1'])
    if _canonical(payload.get('csa_equivalence')) != _canonical(equivalence):
        raise ValueError('CSA stress result contradicts original grade/production source')
    if equivalence['status'] != 'met':
        expected = dict(status=equivalence['status'], allowable_stress_psi=None, csa_equivalence=equivalence)
        if _canonical(payload) != _canonical(expected):
            raise ValueError(_piping_reference_rc3('rc3:b3112.as_direct_binding:75:70'))
        return
    evidence = dict(v.get('evidence', {}))
    if set(evidence) & {'spec', 'printed_grade', 'temperature_f'}:
        raise ValueError('CSA stress duplicates its original equivalent-material selectors')
    declared = dict(evidence, spec='API5L', printed_grade=equivalence['api_5l_grade'], temperature_f=v['temperature_f'])
    from .ip226_stress_limits import _resolved_limits_call
    _resolved_limits_call({'ix1a_material_lookup': declared}, {'stress_lookup': payload})
