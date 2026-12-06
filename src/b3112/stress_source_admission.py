"""Replay the existing native stress admission against fixed software source."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import json, re
from .codec import native_codec
from .stress_admission_source_data import ADMISSION_SOURCE_JSON
from .stress_source_binding import validate_source_row

def validate_lookup_call_inputs(kind, declared):
    """Keep stored requests within the actual native keyword call surface."""
    from inspect import signature, Parameter
    from .snapshot import Snapshot
    methods = {'ix1a_lookup': (Snapshot.review_ip_allowable_stress, Snapshot.review_ip_allowable_stress), 'ix1a_material_lookup': (Snapshot.review_ix1a_stress_by_material, Snapshot.review_ip_allowable_stress), 'ix4_lookup': (Snapshot.review_ip_bolting_design_stress, Snapshot.review_ip_bolting_design_stress), 'ix4_diameter_lookup': (Snapshot.review_ix4_bolting_stress_by_diameter, Snapshot.review_ip_bolting_design_stress)}
    owner, direct = methods[kind]
    owner_signature = signature(owner)
    try:
        owner_signature.bind(None, **declared)
        if owner is not direct:
            owned = {name for name, p in owner_signature.parameters.items() if p.kind != Parameter.VAR_KEYWORD}
            evidence = {key: value for key, value in declared.items() if key not in owned}
            supplied = dict(spec=declared['spec'], pdf_page=1, row_in_block=1, temperature_f=declared['temperature_f'])
            if set(evidence) & set(supplied):
                raise ValueError('Stress material selection duplicates native row call inputs')
            signature(direct).bind(None, **supplied, **evidence)
    except TypeError as exc:
        raise ValueError('Stress lookup inputs do not bind the original native API: ' + str(exc)) from exc

class _AdmissionSource:

    def __init__(self, row):
        self.row = deepcopy(row)
        self.data = json.loads(ADMISSION_SOURCE_JSON)

    def stress_rows(self, label, *, spec):
        return [self.row] if label == self.row['table_label'] and spec == self.row['spec_token'] else []

    def _ix_stress_note_evidence(self, row, cells):
        return {}

    def minimum_temperature_table(self, curve):
        return [r for r in self.data['curve_rows'] if r['curve'] == curve]

    def minimum_temperature_notes(self, *, kind):
        return [r for r in self.data['curve_notes'] if r['kind'] == kind]

    def minimum_temperature_bracket(self, *args, **kwargs):
        from .snapshot import Snapshot
        return Snapshot.minimum_temperature_bracket(self, *args, **kwargs)

    def requirements(self, *, candidate_id, table_label=None):
        if candidate_id not in self.data['requirements']:
            raise ValueError('Unexpected stress admission source requirement')
        rows = self.data['requirements'][candidate_id]
        if table_label is not None and any((r['table_label'] != table_label for r in rows)):
            raise ValueError('Stress admission source requirement has a different table role')
        return rows

    def clause(self, clause_id):
        if clause_id != 'IP-2.2.6':
            raise ValueError('Unexpected stress interpolation source clause')
        return self.data['clause_ip226']

def replay_source_admission(row, declared):
    """Use the unchanged native algorithm, original inputs and pinned data."""
    from .snapshot import Snapshot
    validate_source_row(row)
    return Snapshot._review_ix_stress(_AdmissionSource(row), row['table_label'], spec=declared['spec'], pdf_page=declared.get('pdf_page', row['pdf_pages'][0]), row_in_block=declared.get('row_in_block', row['row_in_block']), temperature_f=declared['temperature_f'], **{key: declared.get(key) for key in ('row_verified', 'cell_and_notes_verified', 'minimum_temperature_met', 'curve_inputs')})

def validate_source_admission(lookup, declared, *, require_resolved=True):
    """Bind source metadata; a positive lookup must also pass admission."""
    expected = replay_source_admission(lookup['source_row'], declared)
    if expected['source_row'] is None:
        raise ValueError('Stress source admission does not select its claimed source row')
    if require_resolved and (expected['status'] != 'met' or expected['allowable_stress_psi'] is None):
        raise ValueError('Stress source admission rejects or leaves unresolved the original request')
    fields = _piping_reference('b3112.stress_source_admission:89:11')
    codec = native_codec()
    for key in fields:
        if (key in lookup) != (key in expected) or (key in expected and codec.dumps(lookup[key]) != codec.dumps(expected[key])):
            raise ValueError('Stress source admission metadata contradicts original inputs/source: ' + key)

def apply_note49_basis(lookup, declared, table_stress, *, require_resolved=True):
    """Replay the native printed override before any Note19 adjustment."""
    from .stress_auxiliary_binding import with_material_note_context
    lookup = with_material_note_context(lookup)
    notes = lookup.get('note_evidence', {}).get('numbered_notes', ())
    note = next((n for n in notes if n['label'] == '49'), None)
    item = lookup.get('note49_annealed_stress_review')
    if note is None:
        if item is not None:
            raise ValueError('Stress lookup has an unrelated Note49 review')
        return table_stress
    from .ix1a_material_notes import review_note49_annealed_stress
    text = ''.join((''.join(line['raw_text'].split()) for line in note['lines']))
    match = re.search(_piping_reference_rc3('rc3:b3112.stress_source_admission:110:20'), text)
    if match is None:
        raise ValueError('Note49 original printed stress basis is unreadable')
    stress = Decimal(match[_piping_reference_rc3('rc3:b3112.stress_source_admission:112:25')]) * 1000
    expected = review_note49_annealed_stress(temperature_f=declared['temperature_f'], heat_treatment=declared.get('heat_treatment'), temperature_threshold_f=int(match[1].replace(',', '')), printed_temperature_f=int(match[2].replace(',', '')), printed_annealed_stress_psi=stress)
    codec = native_codec()
    if not isinstance(item, Mapping) or codec.dumps(item.get('source_note')) != codec.dumps(note) or any((key not in item or codec.dumps(item[key]) != codec.dumps(value) for key, value in expected.items())):
        raise ValueError('Note49 stress basis contradicts original treatment/temperature/source')
    if expected['applies']:
        if expected['status'] != 'printed_match':
            if require_resolved:
                raise ValueError('Note49 temperature requires separate review')
            return None
        return stress
    return table_stress
