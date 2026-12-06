"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from copy import deepcopy
from fractions import Fraction
import json
from .material_criteria import exact_number, temperature_value
from .codec import native_codec
from .stress_source_binding import validate_source_row
from .stress_source_data import EDITION, DOCUMENT_SHA256
from .stress_ix4_source_data import IX4_SOURCE_JSON
NOTE11_ROWS = frozenset((('IX-4', _piping_reference_rc3('rc3:b3112.bolting_use:18:30'), row) for row in range(25, 32)))
_NOTE11 = next((n for n in json.loads(IX4_SOURCE_JSON)['notes'] if n['group'] == 'numbered' and n['label'] == '11'))
_NOTE7 = next((n for n in json.loads(IX4_SOURCE_JSON)['notes'] if n['group'] == 'numbered' and n['label'] == '7'))
NOTE7_ROW_REFERENCES = frozenset((('IX-4', _piping_reference_rc3('rc3:b3112.bolting_use:21:39'), row) for row in range(5, 9)))
NOTE7_ROWS = NOTE7_ROW_REFERENCES | frozenset((('IX-4', _piping_reference_rc3('rc3:b3112.bolting_use:25:52'), row) for row in range(1, 32)))
_HEADER7 = dict(ordinal=17, x0=157.576, top=107.44062399999996, x1=380.8807456, bottom=115.41262399999994, text=_piping_reference('b3112.bolting_use:25:45'))

def review_temperature_carbon(*, applies, temperature, unit='F', carbon_percent=None):
    if applies is not None and type(applies) is not bool:
        raise ValueError('IX4 Note7 applicability requires bool or None')
    value = temperature_value(temperature, unit, 'IX4 Note7 temperature')
    carbon = None if carbon_percent is None else exact_number(carbon_percent, 'IX4 carbon percent')
    if carbon is not None and (not 0 <= carbon <= 100):
        raise ValueError('IX4 carbon percent must lie in0..100')
    trigger = {'C': Fraction(_piping_reference_rc3('rc3:b3112.bolting_use:36:26')), 'F': Fraction(_piping_reference_rc3('rc3:b3112.bolting_use:36:44'))}[unit]
    above = None if value is None else value > trigger
    status = 'needs_selection' if applies is None else 'not_applicable' if applies is False or above is False else 'needs_evidence' if above is None or carbon is None else 'met' if carbon >= Fraction(_piping_reference_rc3('rc3:b3112.bolting_use:39:100'), _piping_reference_rc3('rc3:b3112.bolting_use:39:102')) else 'not_met'
    return dict(applies=applies, temperature=value, temperature_unit=unit, temperature_trigger=trigger, above_trigger=above, carbon_percent=carbon, minimum_carbon_percent=Fraction(_piping_reference_rc3('rc3:b3112.bolting_use:41:90'), _piping_reference_rc3('rc3:b3112.bolting_use:41:92')), status=status)

def review_fabrication_use(*, applies, welding_employed=None, thermal_cutting_employed=None):
    for value in (applies, welding_employed, thermal_cutting_employed):
        if value is not None and type(value) is not bool:
            raise ValueError('IX4 Note11 conditions require bool or None')
    flags = (welding_employed, thermal_cutting_employed)
    status = 'needs_selection' if applies is None else 'not_applicable' if applies is False else 'not_met' if True in flags else 'needs_evidence' if None in flags else 'met'
    return dict(applies=applies, welding_employed=welding_employed, thermal_cutting_employed=thermal_cutting_employed, status=status)

def normalize_inputs(inputs):
    values = dict(inputs)
    conditions = values.pop('bolting_use', None)
    if conditions is None:
        return (values, None)
    if not isinstance(conditions, Mapping) or set(conditions) - {'welding_employed', 'thermal_cutting_employed'}:
        raise ValueError('Bolting use requires the named fabrication conditions')
    review_fabrication_use(applies=None, **conditions)
    if sum((values.get(k) is not None for k in ('ix4_lookup', 'ix4_diameter_lookup'))) != 1 or any((values.get(k) is not None for k in ('ix1a_lookup', 'ix1a_material_lookup', 'ix1a_metric_lookup', 'basic_tension'))):
        raise ValueError('Bolting use requires one IX4 source lookup')
    return (values, dict(conditions))

def assessment(payload, conditions=None, declared_lookup=None):
    lookup = payload.get('stress_lookup')
    if not isinstance(lookup, Mapping) or 'design_stress_psi' not in lookup:
        raise ValueError('Bolting use requires its native IX4 lookup')
    row = lookup.get('source_row')
    key = None
    if row is not None:
        key = validate_source_row(row)
        if key[0] != 'IX-4':
            raise ValueError('Bolting use has a different source table')
    review = review_fabrication_use(applies=None if key is None else key in NOTE11_ROWS, **conditions or {})
    declared_lookup = declared_lookup or {}
    carbon_review = review_temperature_carbon(applies=None if key is None else key in NOTE7_ROWS, temperature=declared_lookup.get('temperature_f'), unit='F', carbon_percent=declared_lookup.get('carbon_percent'))
    pending = ['actual_material_and_fabrication_evidence', 'full_GR214_b3_material_service_requirements', 'independent_engineering_approval']
    if review['status'] in ('needs_evidence', 'needs_selection'):
        pending.insert(0, 'IX4_note11_use_conditions_unresolved')
    elif review['status'] == 'not_met':
        pending.insert(0, 'IX4_note11_use_prohibited')
    if carbon_review['status'] in ('needs_evidence', 'needs_selection'):
        pending.insert(0, 'IX4_note7_condition_unresolved')
    elif carbon_review['status'] == 'not_met':
        pending.insert(0, 'IX4_note7_carbon_not_met')
    scalar = lookup['design_stress_psi']
    if scalar is None:
        pending.insert(0, 'IX4_source_lookup_unresolved')
    eligible = all((r['status'] in ('met', 'not_applicable') for r in (review, carbon_review)))
    return dict(schema='b3112.bolting-use/2', source_row_key=key, note11=review, note7=carbon_review, checked_note_tension_psi=scalar if eligible else None, native_table_stress_psi=scalar, native_lookup_status=lookup.get('status'), stress_unit='psi', source_note=deepcopy(_NOTE11), source_note7=deepcopy(_NOTE7), source_header7=deepcopy(_HEADER7), source_header7_pdf_page=229, referenced_clause='GR-2.1.4(b)(3)', edition=EDITION, document_sha256=DOCUMENT_SHA256, pending=tuple(pending), engineering_approval='not_evaluated', other_note_compliance='not_evaluated')

def attach(source, payload, conditions, inputs):
    note = [n for n in source.stress_notes('IX-4') if n['group'] == 'numbered' and n['label'] == '11']
    if len(note) != 1 or native_codec().dumps(note[0]) != native_codec().dumps(_NOTE11):
        raise ValueError('Bolting use differs from the pinned Note11 source')
    note7 = [n for n in source.stress_notes('IX-4') if n['group'] == 'numbered' and n['label'] == '7']
    headings = [w for f in source.table('IX-4') if f['pdf_page'] == _piping_reference_rc3('rc3:b3112.bolting_use:100:64') for row in f['rows'] for w in row if w['ordinal'] == 17]
    if len(note7) != 1 or native_codec().dumps(note7[0]) != native_codec().dumps(_NOTE7) or len(headings) != 1 or (native_codec().dumps(headings[0]) != native_codec().dumps(_HEADER7)):
        raise ValueError('Bolting use differs from the pinned Note7/header source')
    declared = inputs.get('ix4_lookup') if inputs.get('ix4_lookup') is not None else inputs.get('ix4_diameter_lookup')
    return {**payload, 'bolting_use_assessment': assessment(payload, conditions, declared)}

def normalize_stored(inputs, payload):
    values, conditions = normalize_inputs(inputs)
    if conditions is None:
        if 'bolting_use_assessment' in payload:
            raise ValueError('Bolting use assessment has no declared request')
        return (values, payload)
    declared = values.get('ix4_lookup') if values.get('ix4_lookup') is not None else values.get('ix4_diameter_lookup')
    expected = assessment(payload, conditions, declared)
    if native_codec().dumps(payload.get('bolting_use_assessment')) != native_codec().dumps(expected):
        raise ValueError('Bolting use contradicts original fabrication conditions/source')
    native = dict(payload)
    native.pop('bolting_use_assessment')
    return (values, native)

def use_pending(result):
    if not isinstance(result, Mapping):
        return ()
    recorded = result.get('bolting_use_assessment')
    if isinstance(recorded, Mapping):
        pending = list(recorded['pending'])
        if 'note7' not in recorded and recorded.get('native_table_stress_psi') is None:
            pending.append('IX4_note7_condition_unresolved')
        return tuple(dict.fromkeys(pending))
    lookup = result.get('stress_lookup')
    if not isinstance(lookup, Mapping) or 'design_stress_psi' not in lookup:
        return ()
    row = lookup.get('source_row')
    if row is None:
        return ()
    key = validate_source_row(row)
    needs_carbon = key in NOTE7_ROWS and lookup['design_stress_psi'] is None
    if key not in NOTE11_ROWS and (not needs_carbon):
        return ()
    pending = assessment(result)['pending']
    return pending if needs_carbon else tuple((p for p in pending if p != 'IX4_note7_condition_unresolved'))
