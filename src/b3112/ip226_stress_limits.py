"""IP-2.2.6 allowable stress calculations for a verified stress basis."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from .provenance import owned_record
from dataclasses import dataclass
from fractions import Fraction
from enum import Enum
from .ip34_design_evidence import Finding
from .pl1_scope import _measurement

@owned_record
@dataclass(frozen=True)
class AllowableStressLimits:
    tension: Fraction
    tension_times_quality_factor: Fraction | None
    shear: Fraction | None
    bearing: Fraction
    compression_upper_bound: Fraction
    findings: tuple[Finding, ...]

def calculate_allowable_stress_limits(*, basic_tension, stress_table, material_performance_factor=None, quality_basis=None, casting_factor=None, longitudinal_joint_factor=None, structural_stability_considered=None) -> AllowableStressLimits:
    """Use one stress unit. Supply the applicable Appendix IX factors separately."""
    _validate_limits_selectors(stress_table, quality_basis)
    if stress_table not in ('IX-1A', 'IX-4'):
        raise ValueError(_piping_reference_rc3('rc3:b3112.ip226_stress_limits:32:25'))
    tension = _limits_measurement(basic_tension, 'basic tension', 0)
    if tension is None or tension == 0:
        raise ValueError('A positive basic tensile allowable stress is required')
    if quality_basis not in (None, 'casting', 'longitudinal_weld', 'castings_joined_by_longitudinal_welds'):
        raise ValueError('Unknown quality basis')
    casting = _limits_measurement(casting_factor, 'casting factor', 0, 1)
    joint = _limits_measurement(longitudinal_joint_factor, _piping_reference_rc3('rc3:b3112.ip226_stress_limits:39:59'), 0, 1)
    performance = _limits_measurement(material_performance_factor, _piping_reference_rc3('rc3:b3112.ip226_stress_limits:40:67'), 0, 1)
    if 0 in (casting, joint, performance):
        raise ValueError('Supplied factors must be positive')
    needs_casting = quality_basis in ('casting', 'castings_joined_by_longitudinal_welds')
    needs_joint = quality_basis in ('longitudinal_weld', 'castings_joined_by_longitudinal_welds')
    if casting is not None and (not needs_casting) or (joint is not None and (not needs_joint)):
        raise ValueError('Supplied quality factors must match the quality basis')
    quality = None
    if quality_basis is not None:
        factors = (casting if needs_casting else _piping_reference_rc3('rc3:b3112.ip226_stress_limits:49:49'), joint if needs_joint else _piping_reference_rc3('rc3:b3112.ip226_stress_limits:49:78'))
        if None not in factors:
            quality = tension * factors[0] * factors[1]
    if structural_stability_considered is not None and type(structural_stability_considered) is not bool:
        raise ValueError('structural_stability_considered must be bool or None')
    status = {True: 'met', False: 'not_met', None: 'needs_evidence'}
    findings = (Finding('applicable_quality_factors_supplied', 'IP-2.2.6(a)', 'not_applicable' if quality_basis is None else 'met' if quality is not None else 'needs_evidence', _piping_reference_rc3('rc3:b3112.ip226_stress_limits:57:115')), Finding('shear_material_performance_factor_supplied', 'IP-2.2.6(b)', 'needs_evidence' if performance is None else 'met', _piping_reference_rc3('rc3:b3112.ip226_stress_limits:59:68')), Finding('structural_stability_considered', 'IP-2.2.6(c)', status[structural_stability_considered], _piping_reference_rc3('rc3:b3112.ip226_stress_limits:60:107')))
    shear = None if performance is None else tension * Fraction(_piping_reference_rc3('rc3:b3112.ip226_stress_limits:62:64'), _piping_reference_rc3('rc3:b3112.ip226_stress_limits:62:67')) * performance
    return AllowableStressLimits(tension, quality, shear, tension * Fraction(_piping_reference_rc3('rc3:b3112.ip226_stress_limits:63:77'), _piping_reference_rc3('rc3:b3112.ip226_stress_limits:63:80')), tension, findings)

def _validate_limits_selectors(stress_table, quality_basis=None, deformation_sensitive_basis=None):
    for name, value in (('stress_table', stress_table), ('quality_basis', quality_basis), ('deformation_sensitive_basis', deformation_sensitive_basis)):
        if value is not None and (not isinstance(value, str) or isinstance(value, Enum)):
            raise ValueError(f'{name} requires a string outside Enum domains')

def _limits_measurement(value, field, minimum=None, maximum=None):
    if isinstance(value, Enum):
        raise ValueError(f'{field} requires an exact quantity outside Enum domains')
    return _measurement(value, field, minimum, maximum)

def validate_limits_context(wrapper, inputs, args, unit_basis):
    """Table-backed limits are returned in psi, matching the published lookup API."""
    if wrapper == 'calculate_ip_allowable_stress_limits' and any((inputs.get(name) is not None for name in _piping_reference('b3112.ip226_stress_limits:79:49'))) and (unit_basis.get('stress') not in (None, 'psi')):
        raise ValueError('Stress-table allowable limits return psi; the context stress unit conflicts')
    if wrapper == 'calculate_ip_allowable_stress_limits' and inputs.get('ix1a_metric_lookup') is not None and (unit_basis.get('temperature') not in (None, 'C')):
        raise ValueError('IX-1A metric query requires Celsius temperature context')

def validate_pending_limits_inputs(inputs):
    """Validate supplied factor/evidence roles even when a table lookup is pending."""
    from inspect import signature
    signature(calculate_allowable_stress_limits).bind_partial(**inputs)
    quality = inputs.get('quality_basis')
    _validate_limits_selectors(None, quality)
    if quality not in (None, 'casting', 'longitudinal_weld', 'castings_joined_by_longitudinal_welds'):
        raise ValueError('Unknown quality basis')
    factors = {name: _limits_measurement(inputs.get(name), name, 0, 1) for name in ('casting_factor', 'longitudinal_joint_factor', 'material_performance_factor')}
    if 0 in factors.values():
        raise ValueError('Supplied factors must be positive')
    if factors['casting_factor'] is not None and quality not in ('casting', 'castings_joined_by_longitudinal_welds') or (factors['longitudinal_joint_factor'] is not None and quality not in ('longitudinal_weld', 'castings_joined_by_longitudinal_welds')):
        raise ValueError('Supplied quality factors must match the quality basis')
    stability = inputs.get('structural_stability_considered')
    if stability is not None and type(stability) is not bool:
        raise ValueError('structural_stability_considered must be bool or None')

def _validate_lookup_row_selection(lookup, declared, kind, table):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    from .snapshot import Snapshot
    from .codec import native_codec
    from copy import deepcopy
    codec = native_codec()
    row = lookup['source_row']
    from .stress_selector_binding import validate_selector_inventory
    validate_selector_inventory(lookup, declared, kind)
    if kind == 'ix1a_material_lookup':
        rows = lookup.get('candidates')
    elif kind == 'ix4_diameter_lookup':
        selection = lookup.get('selection')
        if not isinstance(selection, Mapping):
            raise ValueError('Bolting lookup lacks recorded row selection')
        matches = selection.get('matches')
        pending = selection.get('rows_requiring_review')
        if not isinstance(matches, (tuple, list)) or not isinstance(pending, (tuple, list)):
            raise ValueError('Bolting lookup lacks explicit candidate inventories')
        rows = (*matches, *pending)
    else:
        rows = (row,)
    if not isinstance(rows, (tuple, list)) or not rows or any((not isinstance(r, Mapping) for r in rows)):
        raise ValueError('Stress lookup lacks recorded row candidates')
    if not any((codec.dumps(row) == codec.dumps(r) for r in rows)):
        raise ValueError('Selected stress row is outside recorded candidates')

    class RecordedRows:

        def _records(self, dataset, **filters):
            if dataset != 'ix_stress_cells':
                raise ValueError('Unsupported stored stress selector dataset')
            return iter(deepcopy([r for r in rows if all((r.get(k) == v for k, v in filters.items()))]))

        def stress_rows(self, *args, **kwargs):
            return Snapshot.stress_rows(self, *args, **kwargs)
    spec = declared.get('spec')
    if not isinstance(spec, str) or isinstance(spec, Enum):
        raise ValueError('Stress lookup requires its native specification')
    filters = {k: declared.get(k) for k in ('printed_grade', 'product_group', 'printed_temper', 'material_family')}
    if kind == 'ix4_diameter_lookup':
        selected = Snapshot.select_ix4_bolting_rows(RecordedRows(), **{k: declared[k] for k in ('spec', 'printed_grade', 'diameter_in')}, **{k: declared[k] for k in ('hex_stock', 'hex_size_in', 'printed_temper', 'material_family') if k in declared})
        selected_rows = selected['matches']
        if declared.get('verified_row') is not None:
            selected_rows = [*selected_rows, *selected['rows_requiring_review']]
    else:
        selected_rows = RecordedRows().stress_rows(table, spec=spec.strip().upper(), **filters)
    verified = declared.get('verified_row')
    if verified is not None:
        selected_rows = [r for r in selected_rows if (r['pdf_pages'][_piping_reference_rc3('rc3:b3112.ip226_stress_limits:152:67')], r['row_in_block']) == tuple(verified)]
    if len(selected_rows) != 1 or codec.dumps(selected_rows[0]) != codec.dumps(row):
        raise ValueError('Recorded stress row contradicts original material/size selection')

def _validate_lookup_cell_arithmetic(lookup, declared, field):
    """See the public API and extraction documentation."""
    from collections.abc import Mapping
    from decimal import Decimal, Context, localcontext
    from .codec import native_codec
    codec = native_codec()
    row = lookup['source_row']
    row_cells = row.get('cells')
    if not isinstance(row_cells, (tuple, list)) or not row_cells:
        raise ValueError('Stress lookup lacks its source-row cell inventory')
    cell = lookup.get('source_cell')
    interpolation = lookup.get('interpolation')
    if cell is not None:
        if interpolation is not None:
            raise ValueError('Stress lookup has conflicting cell/interpolation selection')
        cells = (cell,)
        weight = None
    else:
        if not isinstance(interpolation, Mapping):
            raise ValueError('Stress lookup lacks numeric cell selection')
        cells = interpolation.get('source_cells')
        if not isinstance(cells, (tuple, list)) or len(cells) != 2:
            raise ValueError('Stress interpolation requires two cells')
        weight = interpolation.get('fraction')
    for selected in cells:
        if not isinstance(selected, Mapping) or not any((codec.dumps(selected) == codec.dumps(candidate) for candidate in row_cells)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.ip226_stress_limits:179:29'))
        value = selected.get('value_ksi')
        token = selected.get('printed_token')
        if isinstance(value, (bool, Enum, float)) or not isinstance(value, (str, int, Decimal, Fraction)):
            raise ValueError('Stress cell lacks an exact numeric ksi value')
        try:
            if type(token) is not str or Fraction(token) != Fraction(value):
                raise ValueError('Stress cell value contradicts its printed token')
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError('Invalid numeric stress source token') from exc
    temperature = Fraction(declared['temperature_f'])
    below = lookup.get('below_minimum_stress_basis')
    if below is not None:
        if not isinstance(below, Mapping) or Fraction(below['design_temperature_f']) != temperature:
            raise ValueError('Stress lookup below-minimum basis contradicts its request')
        temperature = Fraction(below['lookup_temperature_f'])
    if weight is None:
        axis = Fraction(cells[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:193:28')]['temperature_f'])
        if temperature != axis and (not (cells[0].get('temperature_relation') == 'up_to_from_minimum' and temperature < axis)):
            raise ValueError('Stress source cell does not match requested temperature')
        value = Fraction(cells[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:196:29')]['value_ksi'])
    else:
        low, high = (Fraction(c['temperature_f']) for c in cells)
        if not low < temperature < high or isinstance(weight, (bool, Enum, float)):
            raise ValueError('Stress interpolation does not bracket requested temperature')
        expected_weight = (temperature - low) / (high - low)
        if Fraction(weight) != expected_weight:
            raise ValueError('Stress interpolation fraction contradicts its axes')
        value = Fraction(cells[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:203:29')]['value_ksi']) + expected_weight * (Fraction(cells[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:203:78')]['value_ksi']) - Fraction(cells[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:203:110')]['value_ksi']))
    with localcontext(Context(prec=34)):
        expected = Decimal(value.numerator * _piping_reference_rc3('rc3:b3112.ip226_stress_limits:205:41')) / Decimal(value.denominator)
        if row['table_label'] == 'IX-1A':
            from .stress_source_admission import apply_note49_basis
            expected = apply_note49_basis(lookup, declared, expected)
        small = lookup.get('note19_small_pipe_review')
        if isinstance(small, Mapping):
            from .ix1a_material_notes import note19_small_pipe_stress_factor
            factor_review = note19_small_pipe_stress_factor(**declared.get('small_pipe_inputs') or {})
            for name, wanted in factor_review.items():
                if codec.dumps(small.get(name)) != codec.dumps(wanted):
                    raise ValueError('Note19 review contradicts original small-pipe inputs')
        if isinstance(small, Mapping) and 'unadjusted_stress_psi' in small:
            if Fraction(small['unadjusted_stress_psi']) != Fraction(expected):
                raise ValueError('Note19 unadjusted stress contradicts source cells')
            factor = small.get('factor')
            if isinstance(factor, (bool, Enum, float)) or factor is None:
                raise ValueError('Note19 stress factor is unresolved')
            factor = Fraction(factor)
            expected *= Decimal(factor.numerator) / Decimal(factor.denominator)
    actual = lookup[field]
    if isinstance(actual, (bool, Enum, float)) or Fraction(actual) != Fraction(expected):
        raise ValueError('Resolved stress contradicts recorded cell/interpolation arithmetic')

def _validate_row_material_conditions(lookup, declared, aggregate, *, require_resolved):
    """Replay native row-note conditions without turning advisories into gates."""
    if (lookup.get('source_row') or {}).get('table_label') != 'IX-1A':
        return
    from collections.abc import Mapping
    from . import ix1a_material_notes as native
    from .codec import native_codec
    from .stress_source_binding import _digest
    codec = native_codec()
    notes = {note['label']: note for note in lookup.get('note_evidence', {}).get('numbered_notes', ())}
    checks = ((_piping_reference_rc3('rc3:b3112.ip226_stress_limits:237:9'), 'note13_radiography_review', native.review_note13_radiography, dict(radiography_after_heat_treatment=declared.get('radiography_after_heat_treatment')), True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:239:9'), 'note30_solution_heat_treatment_review', native.review_note30_solution_heat_treatment, {key: declared.get(key) for key in ('temperature_f', 'solution_heat_treated', 'gr213_impact_test_met')}, True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:241:9'), 'note33_die_forging_review', native.review_note33_die_forging, dict(die_forged=declared.get('die_forged')), True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:243:9'), 'note35_operating_temperature_review', native.review_note35_operating_temperature, dict(maximum_operating_temperature_f=declared.get('maximum_operating_temperature_f')), True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:245:9'), 'note36_pipe_manufacturing_review', native.review_note36_pipe_condition, declared.get('pipe_manufacturing_inputs') or {}, True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:247:9'), 'note37_thermal_instability_review', native.review_note37_thermal_instability, dict(temperature_f=declared.get('temperature_f')), False), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:249:9'), 'note40_killed_steel_review', native.review_note40_killed_steel, {key: declared.get(key) for key in ('temperature_f', 'killed_steel_advantages_considered')}, False), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:251:9'), 'note54_austenitic_grade_review', native.review_note54_austenitic_grade, dict(austenitic_grade=declared.get('austenitic_grade')), True), (_piping_reference_rc3('rc3:b3112.ip226_stress_limits:253:9'), 'note55_weld_process_review', native.review_note55_furnace_butt_weld, dict(furnace_butt_welded=declared.get('furnace_butt_welded')), True))

    def check(label, key, expected, gates):
        item = lookup.get(key)
        if not isinstance(item, Mapping) or _digest(item.get('source_note')) != _digest(notes[label]):
            raise ValueError(f'Note{label} review lacks its original source note')
        findings = expected if isinstance(expected, tuple) else (expected,)
        recorded = item.get('findings') if isinstance(expected, tuple) else (item.get('finding'),)
        if codec.dumps(recorded) != codec.dumps(findings):
            raise ValueError(f'Note{label} findings contradict original material inputs')
        if gates:
            fields = {finding.field for finding in findings}
            actual = tuple((finding for finding in aggregate if finding.field in fields))
            if codec.dumps(actual) != codec.dumps(findings):
                raise ValueError(f'Note{label} aggregate contradicts native findings')
            if require_resolved and any((f.status not in ('met', 'not_applicable') for f in findings)):
                raise ValueError(f'Note{label} material requirements are unresolved or failed')
    for label, key, function, inputs, gates in checks:
        if label in notes:
            check(label, key, function(**inputs), gates)
        elif key in lookup:
            raise ValueError(f'Stress lookup contains an unrelated Note{label} review')
    key = 'note29_joined_material_review'
    if '29' in notes:
        from .stress_source_data import ANNEALED_HANDOFFS
        row = lookup['source_row']
        row_key = ('IX-1A', row['pdf_pages'][_piping_reference_rc3('rc3:b3112.ip226_stress_limits:279:67')], row['row_in_block'])
        if (row_key, 'brazed') not in ANNEALED_HANDOFFS:
            raise ValueError('Note29 source row requires an updated source-condition profile')
        expected = native.review_note29_joined_material(joining_method=declared.get('joining_method'), annealed_stress_basis_verified=False if declared.get('row_verified') is True else declared.get('annealed_stress_basis_verified'))
        check('29', key, expected, True)
    elif key in lookup:
        raise ValueError('Stress lookup contains an unrelated Note29 review')
    from .stress_material_notes_binding import validate_additional_note_inputs
    validate_additional_note_inputs(lookup, declared, aggregate, require_resolved=require_resolved)

def _validate_material_note_inputs(lookup, declared, *, require_resolved=True):
    """Bind native material findings to their actual supplied inputs/source."""
    from .stress_auxiliary_binding import with_material_note_context, validate_auxiliary_fields
    lookup = with_material_note_context(lookup)
    from collections.abc import Mapping
    from .codec import native_codec
    from .stress_source_binding import _digest
    from .ix1a_material_notes import review_note6_final_heat_treatment, review_note15_tensile_verification
    codec = native_codec()
    evidence = lookup.get('note_evidence', {})
    numbered = evidence.get('numbered_notes', ())
    aggregate = lookup.get('material_condition_findings', ())
    if not isinstance(aggregate, (tuple, list)) or any((not hasattr(f, 'field') or not hasattr(f, 'status') for f in aggregate)):
        raise ValueError('Stress material condition findings have the wrong roles')
    if require_resolved and any((f.status in ('not_met', 'needs_evidence', 'error') for f in aggregate)):
        raise ValueError('Resolved stress retains failed or missing material conditions')
    from .material_fabrication import validate as validate_fabrication
    validate_fabrication(lookup, declared, aggregate, numbered, require_resolved=require_resolved)
    _validate_row_material_conditions(lookup, declared, aggregate, require_resolved=require_resolved)
    notes = [n for n in numbered if n['label'] == '15']
    item = lookup.get('note15_tensile_test_review')
    if notes:
        expected = review_note15_tensile_verification(**declared.get('tensile_test_inputs') or {})
        if not isinstance(item, Mapping) or _digest(item.get('source_note')) != _digest(notes[0]) or codec.dumps(item.get('findings')) != codec.dumps(expected):
            raise ValueError('Note15 findings contradict original tensile inputs/source')
        actual = tuple((f for f in aggregate if f.field in {e.field for e in expected}))
        if codec.dumps(actual) != codec.dumps(expected) or (require_resolved and any((f.status not in ('met', 'not_applicable') for f in expected))):
            raise ValueError('Note15 tensile requirements are unresolved or inconsistent')
    elif item is not None:
        raise ValueError('Stress lookup contains an unrelated Note15 review')
    family = (lookup.get('source_row') or {}).get('material_family') or {}
    active = '(6)' in family.get('source_heading', {}).get('text', '') and declared.get('austenitic_grade') is True
    item = lookup.get('note6_final_heat_treatment_review')
    if active:
        expected = review_note6_final_heat_treatment(final_heat_treatment_conforms=declared.get('final_heat_treatment_conforms'))
        notes = [n for n in evidence.get('material_family_notes', ()) if n['label'] == '6']
        if len(notes) != 1 or not isinstance(item, Mapping) or _digest(item.get('source_note')) != _digest(notes[0]) or (codec.dumps(item.get('finding')) != codec.dumps(expected)) or (_digest(item.get('source_group_heading')) != _digest(lookup['note7_stress_typography']['source_group_heading'])):
            raise ValueError('Note6 heat-treatment finding contradicts original inputs/source')
        if require_resolved and expected.status != 'met':
            raise ValueError('Note6 heat-treatment requirement is unresolved or failed')
    elif item is not None:
        raise ValueError('Stress lookup contains an unrequested Note6 review')
    validate_auxiliary_fields(lookup, declared, aggregate, require_resolved=require_resolved)
    from .stress_review_attachments import validate_review_attachments
    validate_review_attachments(lookup, declared, numbered)

def _resolved_limits_call(inputs, payload):
    """Bind local calculation to declared lookup output; source authentication is separate."""
    from collections.abc import Mapping
    values = dict(inputs)
    lookups = {name: values.pop(name, None) for name in ('ix1a_lookup', 'ix1a_material_lookup', 'ix4_lookup', 'ix4_diameter_lookup')}
    selected = [(name, value) for name, value in lookups.items() if value is not None]
    if len(selected) > 1:
        raise ValueError('Provide one stress table lookup')
    basic, table, deformation = (values.pop(name, None) for name in ('basic_tension', 'stress_table', 'deformation_sensitive_basis'))
    _validate_limits_selectors(table, values.get('quality_basis'), deformation)
    validate_pending_limits_inputs(values)
    if not selected:
        if deformation is not None or payload.get('stress_lookup') is not None or 'deformation_sensitive_selection' in payload:
            raise ValueError('Scalar limits are paired with unrelated lookup/selection evidence')
        return calculate_allowable_stress_limits(basic_tension=basic, stress_table=table, **values)
    name, declared = selected[0]
    table_name = 'IX-1A' if name.startswith('ix1a') else 'IX-4'
    if not isinstance(declared, Mapping) or basic is not None or table not in (None, table_name):
        raise ValueError('Stored stress lookup has conflicting scalar/table/input roles')
    from .stress_source_admission import validate_lookup_call_inputs
    validate_lookup_call_inputs(name, declared)
    lookup = payload.get('stress_lookup')
    if not isinstance(lookup, Mapping):
        raise ValueError('Stored limits lack their declared stress lookup')
    field = 'allowable_stress_psi' if table_name == 'IX-1A' else 'design_stress_psi'
    if field not in lookup:
        raise ValueError('Stored stress lookup has the wrong table scalar')
    from .stress_selector_binding import validate_selector_inventory
    validate_selector_inventory(lookup, declared, name)
    from .stress_missing_binding import validate_direct_missing_row
    validate_direct_missing_row(lookup, declared, name)
    basic = lookup[field]
    if basic is None and lookup.get('status') == 'met':
        raise ValueError('Pending stress lookup cannot claim met without its table scalar')
    row = lookup.get('source_row')
    source_name, source_declared = (name, declared)
    if row is not None and (not isinstance(row, Mapping) or row.get('table_label') != table_name):
        raise ValueError('Stored stress lookup has the wrong source-table identity')
    if basic is None and any((key in lookup for key in ('note29_annealed_substitution', 'note31_original_fitting_row_review'))):
        from .stress_lookup_handoff import effective_lookup_inputs
        source_name, source_declared = effective_lookup_inputs(lookup, declared, name, allow_unselected=True)
    if basic is not None:
        from .stress_lookup_handoff import effective_lookup_inputs
        source_name, source_declared = effective_lookup_inputs(lookup, declared, name)
        cell = lookup.get('source_cell')
        interpolation = lookup.get('interpolation')
        endpoints = interpolation.get('source_cells') if isinstance(interpolation, Mapping) else None
        has_cell = isinstance(cell, Mapping) and bool(cell)
        has_endpoints = isinstance(endpoints, (tuple, list)) and len(endpoints) == 2 and all((isinstance(value, Mapping) and bool(value) for value in endpoints))
        if source_declared.get('row_verified') is not True or source_declared.get('cell_and_notes_verified') is not True or (not isinstance(row, Mapping)) or (not (has_cell or has_endpoints)):
            raise ValueError('Resolved stress lookup lacks declared row/cell evidence')
        minimum = source_declared.get('minimum_temperature_met')
        evidence = lookup.get('evidence')
        if minimum is not None and type(minimum) is not bool or minimum is False or lookup.get('status') != 'met' or (not isinstance(evidence, Mapping)) or (set(evidence) != {'row_verified', 'cell_and_notes_verified', 'minimum_temperature_met'}) or any((value is not True for value in evidence.values())):
            raise ValueError('Resolved stress lookup has failed or unresolved source admission')
        if source_name in ('ix1a_lookup', 'ix4_lookup') and (type(row.get('row_in_block')) is not int or row['row_in_block'] != source_declared.get('row_in_block') or source_declared.get('pdf_page') not in row.get('pdf_pages', ())):
            raise ValueError('Resolved stress row contradicts declared page/row selection')
        _validate_lookup_row_selection(lookup, source_declared, source_name, table_name)
        from .stress_source_binding import validate_lookup_source_profile
        validate_lookup_source_profile(lookup)
        from .stress_source_admission import validate_source_admission
        validate_source_admission(lookup, source_declared)
        _validate_lookup_cell_arithmetic(lookup, source_declared, field)
        _validate_material_note_inputs(lookup, source_declared)
        if table_name == 'IX-4':
            from .stress_ix4_binding import validate_ix4_fields
            validate_ix4_fields(lookup, source_declared)
    elif isinstance(row, Mapping) and 'note28_substitution' not in lookup:
        _validate_lookup_row_selection(lookup, source_declared, source_name, table_name)
        from .stress_source_admission import validate_source_admission
        validate_source_admission(lookup, source_declared, require_resolved=False)
        if 'note_evidence' in lookup:
            from .stress_source_binding import validate_lookup_source_profile
            validate_lookup_source_profile(lookup, allow_pending=True)
        _validate_material_note_inputs(lookup, source_declared, require_resolved=False)
        if table_name == 'IX-4':
            from .stress_ix4_binding import validate_ix4_fields
            validate_ix4_fields(lookup, source_declared)
        if table_name == 'IX-1A':
            from .stress_source_admission import apply_note49_basis
            apply_note49_basis(lookup, source_declared, None, require_resolved=False)
    if deformation is not None:
        if table_name != 'IX-1A' or deformation not in ('from_ix1a', 'from_y1') or declared.get('deformation_sensitive') is not True:
            raise ValueError('Stored deformation-sensitive limits have the wrong selection roles')
        advisory = lookup.get('ip227_deformation_sensitive_review', {})
        if not isinstance(advisory, Mapping) or not isinstance(advisory.get('limits', {}), Mapping):
            raise ValueError('Stored deformation-sensitive advisory has the wrong shape')
        if advisory.get('status') == 'recommended_options':
            if source_declared.get('deformation_sensitive') is not True:
                raise ValueError('Adopted stress basis did not request deformation options')
            typography = lookup.get('note7_stress_typography', {})
            cells = typography.get('cells', ()) if isinstance(typography, Mapping) else ()
            if not any((isinstance(cell, Mapping) and (cell.get('italic') is True or cell.get('bold') is True) for cell in cells)):
                raise ValueError('Deformation options lack the recorded applicability typography')
            from .ip227_design_stress import validate_design_stress_stored_case
            validate_design_stress_stored_case(dict(wrapper='deformation_sensitive_stress_options', clause_id='IP-2.2.7', args=(), inputs=dict(table_ix1a_stress=basic, table_y1_yield=source_declared.get('table_y1_yield_psi')), result={k: v for k, v in advisory.items() if k != 'status'}))
        value = advisory.get('limits', {}).get(deformation)
        status = 'stress_lookup_incomplete' if basic is None else advisory.get('status', 'applicability_requires_review') if advisory.get('status') != 'recommended_options' else 'y1_yield_required' if value is None else 'selected'
        basic = value if status == 'selected' else None
        expected = {'basis': deformation, 'basic_tension_psi': basic, 'status': status}
        from .codec import native_codec
        if native_codec().dumps(payload.get('deformation_sensitive_selection')) != native_codec().dumps(expected):
            raise ValueError('Stored deformation-sensitive selection contradicts its declared advisory')
    elif 'deformation_sensitive_selection' in payload:
        raise ValueError('Stored limits have an undeclared deformation-sensitive selection')
    from .stress_nested_rule_binding import validate_nested_rule_source
    validate_nested_rule_source(lookup)
    if basic is None:
        return None
    return calculate_allowable_stress_limits(basic_tension=basic, stress_table=table_name, **values)

def _validate_limits_links(rows, expected, quality_basis, codec):
    from collections.abc import Mapping
    if expected is None:
        if rows not in (None, [], ()):
            raise ValueError('Pending limits have completed-calculation rule evidence')
        return
    groups = {'67c7133ffac9a1dbbe810e63': ('IP-2.2.6', ('tension', 'tension_times_quality_factor'), expected.findings[:_piping_reference_rc3('rc3:b3112.ip226_stress_limits:463:113')]), 'a3ac5abb0a1f974b033d6743': ('IP-2.2.6', ('shear', 'bearing'), None), '2bc14b916713181633dc0862': ('IP-2.2.6', None, expected.findings[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:465:73'):_piping_reference_rc3('rc3:b3112.ip226_stress_limits:465:75')]), 'b5ee92e82b2024a8173dd127': ('IP-2.2.6', ('compression_upper_bound',), expected.findings[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:466:97'):]), 'dea141b8fd32c9682b2f2df3': ('IP-2.2.7', ('tension_times_quality_factor',), None)}
    if quality_basis in ('casting', 'castings_joined_by_longitudinal_welds'):
        groups[_piping_reference_rc3('rc3:b3112.ip226_stress_limits:470:15')] = ('IP-2.2.6', ('tension_times_quality_factor',), None)
    if quality_basis in ('longitudinal_weld', 'castings_joined_by_longitudinal_welds'):
        groups['7e239b40ff302e8314aea496'] = ('IP-2.2.6', ('tension_times_quality_factor',), None)
    if not isinstance(rows, (tuple, list)) or len(rows) != len(groups):
        raise ValueError('Stored limits lack their applicable linked rule groups')
    seen = set()
    for row in rows:
        requirement = row.get('requirement') if isinstance(row, Mapping) else None
        key = requirement.get('id') if isinstance(requirement, Mapping) else None
        if not isinstance(key, str) or key not in groups or key in seen:
            raise ValueError('Stored limits have an invalid linked rule identity')
        seen.add(key)
        clause, names, findings = groups[key]
        if requirement.get('clause_id') != clause:
            raise ValueError('Stored limits have the wrong linked clause')
        sources = requirement.get('sources')
        if not isinstance(sources, (tuple, list)) or not sources or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip226_stress_limits:485:166') for line in sources)):
            raise ValueError('Stored limits rule lacks its applicable source page')
        values = None if names is None else {name: getattr(expected, name) for name in names}
        if codec.dumps(row.get('calculated_values')) != codec.dumps(values) or codec.dumps(row.get('findings')) != codec.dumps(findings):
            raise ValueError('Stored limits linked values/findings contradict the native result')

def validate_limits_stored_case(case):
    """Replay six fields from declared scalars or embedded lookup output; no source authentication."""
    from collections.abc import Mapping
    from .codec import native_codec
    payload = case.get('result')
    if case.get('wrapper') != 'calculate_ip_allowable_stress_limits':
        if isinstance(payload, Mapping) and isinstance(payload.get('limits'), AllowableStressLimits):
            raise ValueError('Allowable limits are paired with the wrong stored operation')
        return
    inputs, args = (case.get('inputs'), case.get('args', ()))
    if case.get('clause_id') != 'IP-2.2.6' or case.get('provider_bindings') or (not isinstance(payload, Mapping)) or (not isinstance(inputs, Mapping)) or (not isinstance(args, (tuple, list))) or args:
        raise ValueError('Stored limits have the wrong clause/input/result/provider roles')
    from .bolting_use import normalize_stored as normalize_bolting_stored
    inputs, payload = normalize_bolting_stored(inputs, payload)
    from .ix1a_metric import normalize_stored
    inputs, payload = normalize_stored(inputs, payload)
    expected = _resolved_limits_call(inputs, payload)
    from .material_assignment import validate_assignment_result
    validate_assignment_result(payload, inputs)
    if payload.get('stress_lookup') is not None and expected is not None:
        from .stress_source_binding import validate_lookup_release
        validate_lookup_release(case)
    codec = native_codec()
    if codec.dumps(payload.get('limits')) != codec.dumps(expected):
        raise ValueError('Stored allowable limits contradict their declared scalar/lookup output')
    lines = payload.get('source_lines')
    if not isinstance(lines, (tuple, list)) or not lines or any((not isinstance(line, Mapping) or type(line.get('pdf_page')) is not int or line['pdf_page'] != _piping_reference_rc3('rc3:b3112.ip226_stress_limits:519:158') for line in lines)):
        raise ValueError('Stored allowable limits lack their applicable source page')
    _validate_limits_links(payload.get('rule_evidence'), expected, inputs.get('quality_basis'), codec)
    from .stress_rule_binding import validate_root_rule_source
    validate_root_rule_source(payload, expected, inputs.get('quality_basis'))
