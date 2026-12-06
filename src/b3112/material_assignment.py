"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from functools import lru_cache
import hashlib, re
from .provenance import SourceSnapshot
from .codec import native_codec
from .stress_source_binding import validate_source_row, _digest

@lru_cache(maxsize=1)
def _source():
    from .material_assignment_source_data import DATA_PACKET, DATA_SHA256
    if hashlib.sha256(DATA_PACKET.encode()).hexdigest() != DATA_SHA256:
        raise ValueError('Material assignment source checksum differs')
    return native_codec().loads(DATA_PACKET)

def assignment_for_row(row):
    """Bind a printed cell to the complete original stress-row identity."""
    source = _source()
    record = None
    assignment = None
    notes = ()
    conditions = ()
    pending = ['actual_material_identity_and_process_qualification', 'adopted_BPVC_IX_grouping_and_edition', 'independent_engineering_approval']
    if row is None:
        status = 'needs_selection'
        pending.insert(0, 'material_row_selection')
    else:
        key = validate_source_row(row)
        if key[0] != 'IX-1A':
            raise ValueError('Printed assignment profile supports IX-1A only')
        identifier = '|'.join(map(str, key))
        record = source['records'].get(identifier)
        if record is None or record['source_row_sha256'] != _digest(row) or record['spec_token'] != row['spec_token']:
            raise ValueError('Printed assignment differs from its original stress row')
        token = record['printed_assignment']
        notes = (source['notes'][_piping_reference_rc3('rc3:b3112.material_assignment:29:66')],)
        if token == '...':
            status = 'not_listed'
            pending.insert(0, 'unlisted_group_assignment_requires_source_review')
        elif token in ('a', 'b'):
            notes += (source['notes'][_piping_reference_rc3('rc3:b3112.material_assignment:33:36')],)
            status = 'conditional_individual_qualification' if token == 'a' else 'individual_qualification_required'
            conditions = ('not_recommended_for_welding', 'if_welded_individual_qualification_required') if token == 'a' else ('copper_base_individual_qualification_required',)
            pending.insert(0, 'note56_process_and_individual_qualification_evidence')
        else:
            match = re.fullmatch('(?:(S)-)?([1-9][0-9]*[A-Z]?)', token)
            if match is None:
                raise ValueError('Unsupported printed material assignment token')
            system = 'S' if match[1] else 'P'
            number = match[2]
            assignment = dict(system=system, number=number, designation=system + '-' + number)
            status = 'assigned'
    return SourceSnapshot(dict(schema='b3112.printed-material-assignment/1', status=status, assignment=assignment, source_record=record, source_notes=notes, conditions=conditions, source_profile=source['source_profile'], qualified_material_status='needs_evidence', pending=tuple(pending), engineering_approval='not_evaluated'))

def validate_assignment_result(payload, inputs):
    if 'stress_material_assignment' not in payload:
        return
    if inputs.get('ix1a_lookup') is None and inputs.get('ix1a_material_lookup') is None:
        raise ValueError('Printed IX-1A assignment has no declared IX-1A lookup')
    lookup = payload.get('stress_lookup')
    if not isinstance(lookup, Mapping) or 'allowable_stress_psi' not in lookup:
        raise ValueError('Printed assignment requires an original IX-1A stress lookup')
    row = lookup.get('source_row')
    if row is not None and row.get('table_label') != 'IX-1A':
        raise ValueError('Printed assignment attached to wrong stress table')
    if native_codec().dumps(payload['stress_material_assignment']) != native_codec().dumps(assignment_for_row(row)):
        raise ValueError('Printed material assignment contradicts selected row/source/qualification state')

def material_assignment_pending(result):
    if not isinstance(result, Mapping):
        return ()
    assessment = result.get('stress_material_assignment')
    if isinstance(assessment, Mapping):
        return tuple(assessment['pending'])
    if result.get('schema') == 'b3112.printed-material-assignment/1':
        return tuple(result['pending'])
    lookup = result.get('stress_lookup')
    if isinstance(lookup, Mapping) and 'allowable_stress_psi' in lookup:
        return tuple(assignment_for_row(lookup.get('source_row'))['pending'])
    return ()
