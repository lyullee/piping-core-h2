"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from .gr52_operations import _work_control_finding
from .codec import native_codec
KEY = 'note32_fabrication_review'
FIELDS = ('note32_welding_excluded', 'note32_thermal_cutting_excluded')

def review(*, welded_construction=None, thermal_cutting_employed=None):
    values = (welded_construction, thermal_cutting_employed)
    if any((v is not None and type(v) is not bool for v in values)):
        raise ValueError('Material welding/cutting declarations require bool or None')
    findings = tuple((_work_control_finding(field, _piping_reference_rc3('rc3:b3112.material_fabrication:15:47'), True, None if value is None else not value, page=217) for field, value in zip(FIELDS, values)))
    states = {f.status for f in findings}
    return dict(status='not_met' if 'not_met' in states else 'needs_evidence' if 'needs_evidence' in states else 'met', findings=findings, declarations_supplied=any((v is not None for v in values)))

def validate(lookup, declared, aggregate, notes, *, require_resolved):
    note = next((n for n in notes if n['label'] == '32'), None)
    item = lookup.get(KEY)
    actual = tuple((f for f in aggregate if f.field in FIELDS))
    expected = review(**{k: declared.get(k) for k in ('welded_construction', 'thermal_cutting_employed')})
    if note is None:
        if item is not None or actual:
            raise ValueError('Unrelated Note32 fabrication review')
        return
    if item is None and (not expected['declarations_supplied']) and (not actual):
        return
    expected.update(source_note=note, checked_stress_psi=lookup.get('allowable_stress_psi') if expected['status'] == 'met' else None)
    if native_codec().dumps(item) != native_codec().dumps(expected):
        raise ValueError('Note32 fabrication review contradicts original declarations/source')
    wanted = expected['findings'] if expected['declarations_supplied'] else ()
    if native_codec().dumps(actual) != native_codec().dumps(wanted):
        raise ValueError('Note32 fabrication aggregate contradicts declarations')
    if require_resolved and expected['declarations_supplied'] and (expected['status'] != 'met'):
        raise ValueError('Prohibited/unresolved fabrication cannot resolve Note32 stress')

def pending(result):
    if not isinstance(result, Mapping):
        return ()
    lookup = result.get('stress_lookup', result)
    if not isinstance(lookup, Mapping):
        return ()
    item = lookup.get(KEY)
    if isinstance(item, Mapping):
        status = item.get('status')
    else:
        row = lookup.get('source_row')
        if not isinstance(row, Mapping) or row.get('table_label') != 'IX-1A' or row.get('pdf_pages', [None])[0] != 215 or (row.get('row_in_block') not in _piping_reference('b3112.material_fabrication:43:147')):
            return ()
        status = 'needs_evidence'
    return ('IX1A_note32_fabrication_prohibited',) if status == 'not_met' else ('IX1A_note32_fabrication_unresolved',) if status != 'met' else ()
