"""Bind stress evidence to the fixed software source profile, not approval."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
import hashlib, json
from .stress_source_data import ROW_DIGESTS, NOTE_CONTEXT_DIGESTS, TYPOGRAPHY_DIGESTS, EDITION, DOCUMENT_SHA256, CLAUSE_IP227_SHA256

def _primitive(value):
    if isinstance(value, Mapping):
        if any((type(k) is not str for k in value)):
            raise ValueError('Stress source keys require native text')
        return {k: _primitive(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_primitive(v) for v in value]
    if value is None or type(value) in (str, int, float, bool):
        return value
    raise ValueError('Unsupported stress source representation')

def _digest(value):
    return hashlib.sha256(json.dumps(_primitive(value), sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()).hexdigest()

def validate_source_row(row):
    """Return the fixed row key after checking its complete source content."""
    if not isinstance(row, Mapping):
        raise ValueError('Stress lookup lacks a source row')
    pages = row.get('pdf_pages')
    number = row.get('row_in_block')
    if not isinstance(pages, (tuple, list)) or not pages or type(pages[0]) is not int or (type(number) is not int):
        raise ValueError('Invalid stress source row identity')
    key = (row.get('table_label'), pages[_piping_reference_rc3('rc3:b3112.stress_source_binding:23:37')], number)
    if ROW_DIGESTS.get(key) != _digest(row):
        raise ValueError('Stress row differs from the pinned software source profile')
    return key

def validate_lookup_source_profile(lookup, *, allow_pending=False):
    """See the public API and extraction documentation."""
    row = lookup.get('source_row')
    if not isinstance(row, Mapping):
        raise ValueError('Resolved stress lacks a source row')
    key = validate_source_row(row)
    cells = row['cells']
    cell = lookup.get('source_cell')
    if cell is not None:
        selected = (cell,)
    else:
        interpolation = lookup.get('interpolation')
        if interpolation is None and allow_pending:
            selected = ()
        elif not isinstance(interpolation, Mapping):
            raise ValueError('Resolved stress lacks a source cell selection')
        else:
            selected = interpolation.get('source_cells')
    if not isinstance(selected, (tuple, list)) or (not selected and (not allow_pending)):
        raise ValueError('Resolved stress has an empty source cell selection')
    indices = []
    for item in selected:
        matches = [i for i, candidate in enumerate(cells) if _digest(candidate) == _digest(item)]
        if len(matches) != 1:
            raise ValueError('Selected stress cell is outside the pinned source row')
        indices.append(matches[0])
    context = ','.join(map(str, indices))
    wanted = NOTE_CONTEXT_DIGESTS[key].get(context)
    if wanted is None or wanted != _digest(lookup.get('note_evidence')):
        raise ValueError('Stress note context differs from the pinned software source profile')
    typography = lookup.get('note7_stress_typography')
    family = row.get('material_family') or {}
    has_typography = key[0] == 'IX-1A' and '(7)' in family.get('source_heading', {}).get('text', '')
    if has_typography:
        actual = typography.get('cells') if isinstance(typography, Mapping) else None
        if not isinstance(actual, (tuple, list)) or len(actual) != len(indices):
            raise ValueError('Stress lookup lacks its source typography')
        for i, evidence in zip(indices, actual):
            if TYPOGRAPHY_DIGESTS.get((key, i)) != _digest(evidence):
                raise ValueError('Stress typography differs from the pinned software source profile')
        family = row['material_family']
        word = family['source_heading']
        heading = dict(kind='word', ordinal=word['ordinal'], bbox=[word[k] for k in ('x0', 'top', 'x1', 'bottom')], payload=word)
        if _digest(typography.get('source_group_heading')) != _digest(heading):
            raise ValueError('Stress typography has another source group')
        notes = lookup['note_evidence']['material_family_notes']
        note7 = [n for n in notes if n.get('group') == 'numbered' and n.get('label') == '7']
        if len(note7) != 1 or _digest(typography.get('source_note')) != _digest(note7[0]):
            raise ValueError('Stress typography lacks pinned Note7')
        if _digest(typography.get('referenced_clause')) != CLAUSE_IP227_SHA256:
            raise ValueError('Stress typography refers to another IP2.2.7 source')
    elif typography is not None:
        raise ValueError('Stress lookup has unrelated typography evidence')

def validate_lookup_release(case):
    trace = case.get('dependency_trace')
    if trace is None:
        return
    release = trace.get('source_release') if isinstance(trace, Mapping) else None
    if not isinstance(release, Mapping) or release.get('edition') != EDITION or release.get('document_sha256') != DOCUMENT_SHA256:
        raise ValueError('Stress source profile belongs to another edition/document')
