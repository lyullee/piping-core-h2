"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction
import json, re
from . import ix1a_material_notes as native
from .codec import native_codec
from .stress_source_binding import _digest

def _pwht_cycle(inputs, recorded):
    from .gr36_pwht import select_pwht, review_pwht_cycle
    from .stress_material_source_data import PWHT_ROWS_JSON, PWHT_TEMPERING_ADVISORY_SHA256
    if not isinstance(inputs, Mapping) or set(inputs) != {'basis_inputs', 'cycle_evidence'}:
        raise ValueError('Note44 requires the original PWHT basis and cycle input roles')
    basis_inputs = inputs['basis_inputs']
    if not isinstance(basis_inputs, Mapping) or basis_inputs.get('part', 'IP') != 'IP':
        raise ValueError('Note44 PWHT requires the original Part IP basis')

    class Source:

        def postweld_heat_treatment_requirements(self):
            return json.loads(PWHT_ROWS_JSON)
    basis = select_pwht(Source(), **{**basis_inputs, 'part': 'IP'})
    findings = review_pwht_cycle(basis, **inputs['cycle_evidence'])
    if not isinstance(recorded, Mapping):
        raise ValueError('Note44 lacks its PWHT cycle review')
    table = recorded.get('table_rule_evidence')
    advisory = table.get('tempering_advisory') if isinstance(table, Mapping) else None
    group = basis_inputs['material_group'].strip().upper()
    if group in {_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:28:17'), '5A', '5B'}:
        if _digest(advisory) != PWHT_TEMPERING_ADVISORY_SHA256:
            raise ValueError('Note44 PWHT tempering advisory differs from the fixed source')
    elif advisory != []:
        raise ValueError('Note44 PWHT has an unrelated tempering advisory')
    expected = dict(basis=basis, findings=findings, table_rule_evidence=dict(table_label='GR-3.6.1-1', rows=basis.table_evidence, tempering_advisory=advisory, row_selection_pending=basis.status == 'needs_evidence', status=basis.status, pending=basis.pending, temperature_range=basis.temperature_range, temperature_unit=basis.temperature_unit, minimum_hold_hours=basis.minimum_hold_hours, findings=tuple((f for f in findings if f.clause == 'GR-3.6.1-1'))))
    codec = native_codec()
    if any((key not in recorded or codec.dumps(recorded[key]) != codec.dumps(value) for key, value in expected.items())):
        raise ValueError('Note44 PWHT basis/cycle contradicts original inputs and fixed source rows')
    from .stress_inherited_rule_binding import validate_inherited_rule_proof
    validate_inherited_rule_proof(recorded, findings, clause='GR-3.6.1', wrapper='review_postweld_heat_treatment', handler='review_pwht_cycle', inputs=inputs['cycle_evidence'])
    statuses = {finding.status for finding in findings}
    return False if 'not_met' in statuses else True if statuses == {'met'} else None

def validate_additional_note_inputs(lookup, declared, aggregate, *, require_resolved):
    """Preserve native applicability, bounds, units and reporting-only roles."""
    codec = native_codec()
    notes = {n['label']: n for n in lookup.get('note_evidence', {}).get('numbered_notes', ())}
    row = lookup['source_row']
    from .stress_fitting_binding import validate_fitting_review
    validate_fitting_review(lookup, declared, tuple(notes.values()), aggregate, require_resolved=require_resolved)

    def findings_match(label, expected):
        fields = {f.field for f in expected}
        actual = tuple((f for f in aggregate if f.field in fields))
        if codec.dumps(actual) != codec.dumps(expected):
            raise ValueError(f'Note{label} material aggregate contradicts native findings')
        if require_resolved and any((f.status not in ('met', 'not_applicable') for f in expected)):
            raise ValueError(f'Note{label} material requirement is unresolved or failed')

    def check(label, item, expected, gates=False):
        if not isinstance(item, Mapping) or _digest(item.get('source_note')) != _digest(notes[label]):
            raise ValueError(f'Note{label} review lacks its original source note')
        if any((key not in item or codec.dumps(item[key]) != codec.dumps(value) for key, value in expected.items())):
            raise ValueError(f'Note{label} review contradicts original material inputs/source')
        if gates:
            findings_match(label, (expected['finding'],))

    def absent(label, key):
        if key in lookup:
            raise ValueError(f'Stress lookup contains an unrequested Note{label} review')
    key = 'note14_thickness_review'
    if '14' in notes:
        words = row['size_cell']['source_words']
        expected = native.review_note14_thickness(printed_size=words[0]['text'] if len(words) == 1 else None, thickness_in=declared.get('note14_thickness_in'))
        check('14', lookup.get(key), dict(expected, source_size_words=words), True)
    else:
        absent('14', key)
    key = 'note41_temper_review'
    if '41' in notes and declared.get('material_temper') is not None:
        words = row['temper_cell']['source_words']
        expected = native.review_note41_temper(material_temper=declared['material_temper'], printed_temper=words[0]['text'] if len(words) == 1 else None)
        check('41', lookup.get(key), dict(expected, source_temper_words=words), True)
    else:
        absent('41', key)
        if any((f.field == 'listed_temper_matches_selected_row' for f in aggregate)):
            raise ValueError('Note41 has an unrequested temper finding')
    for label, key, function, inputs, gates in ((_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:93:9'), 'note16_pipe_tensile_basis', native.ix1a_note16_pipe_tensile_basis, declared.get('note16_pipe_inputs') or {}, False), (_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:94:9'), 'note22_carbide_precipitation_review', native.note22_carbide_precipitation, dict(material_carbon_percent=declared.get('material_carbon_percent')), False), (_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:96:9'), 'note42_impact_test_temperature', native.note42_impact_test_temperature, declared.get('note42_plate_inputs') or {}, False), (_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:97:9'), 'note45_clad_plate_review', native.review_note45_clad_plate_thickness, declared.get('clad_plate_inputs') or {}, True)):
        if label in notes:
            check(label, lookup.get(key), function(**inputs), gates)
        else:
            absent(label, key)
    label = next((n for n in notes if n in _piping_reference('b3112.stress_material_notes_binding:99:41')), None)
    key = 'thick_material_tensile_basis'
    if label:
        check(label, lookup.get(key), native.ix1a_thick_material_tensile_basis(note_label=label, **declared.get('thick_material_inputs') or {}))
    else:
        absent('17/18', key)
    labels = [n for n in notes if n in _piping_reference('b3112.stress_material_notes_binding:106:37')]
    key = 'high_temperature_material_carbon_reviews'
    if labels:
        items = lookup.get(key)
        if not isinstance(items, (list, tuple)) or len(items) != len(labels):
            raise ValueError('Note23/24 reviews do not match their source notes')
        findings = []
        for label, item in zip(labels, items):
            finding = native.review_high_temperature_carbon(note_label=label, temperature_f=declared.get('temperature_f'), material_carbon_percent=declared.get('material_carbon_percent'))
            check(label, item, dict(finding=finding))
            findings.append(finding)
        findings_match('23/24', tuple(findings))
    else:
        absent('23/24', key)
    key = 'note44_heat_treatment_review'
    if '44' in notes:
        item = lookup.get(key)
        summary = declared.get('gr36_heat_treatment_requirements_met')
        cycle_inputs = declared.get('gr36_pwht_inputs')
        if cycle_inputs is not None:
            from .gr52_operations import _both_conditions
            if summary is not None:
                raise ValueError('Note44 cannot combine summary and detailed PWHT inputs')
            cycle = _pwht_cycle(cycle_inputs, item.get('pwht_cycle_review') if isinstance(item, Mapping) else None)
            summary = _both_conditions(cycle, declared.get('other_gr36_requirements_met'))
        elif isinstance(item, Mapping) and 'pwht_cycle_review' in item:
            raise ValueError('Note44 has an unrequested detailed PWHT review')
        check('44', item, dict(finding=native.review_note44_pipe_heat_treatment(gr36_heat_treatment_requirements_met=summary), referenced_clause='GR-3.6'), True)
    else:
        absent('44', key)
    key = 'note48_weld_carbon_review'
    if '48' in notes:
        from .stress_material_source_data import NOTE48_REQUIREMENT_SHA256
        item = lookup.get(key)
        requirement = item.get('requirement') if isinstance(item, Mapping) else None
        if _digest(requirement) != NOTE48_REQUIREMENT_SHA256:
            raise ValueError('Note48 requirement differs from the fixed original source')
        match = re.search(_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:144:24'), requirement['raw_text'])
        if match is None:
            raise ValueError('Note48 original source criteria are unreadable')
        criteria = dict(trigger_f=int(match[1]), minimum_carbon_percent=Fraction(match[_piping_reference_rc3('rc3:b3112.stress_material_notes_binding:146:84')]))
        expected = native.review_note48_weld_carbon(temperature_f=declared.get('temperature_f'), weld_carbon_percent=declared.get('weld_carbon_percent'), **criteria)
        check('48', item, dict(finding=expected, limits=criteria), True)
    else:
        absent('48', key)
