"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from fractions import Fraction
from .material_criteria import exact_number, temperature_value
from .codec import native_codec
from .stress_source_data import EDITION, DOCUMENT_SHA256
SOURCE_LINES = _piping_reference('b3112.ix1a_metric:13:15')
FACTOR = Fraction(_piping_reference_rc3('rc3:b3112.ix1a_metric:16:18'), _piping_reference_rc3('rc3:b3112.ix1a_metric:16:24'))

def celsius_to_fahrenheit(value):
    number = temperature_value(value, 'C', 'IX-1A temperature')
    if number is None:
        raise ValueError('IX-1A Celsius query requires a temperature')
    return number * Fraction(_piping_reference_rc3('rc3:b3112.ix1a_metric:23:29'), _piping_reference_rc3('rc3:b3112.ix1a_metric:23:32')) + 32

def stress_ksi_to_mpa(value):
    number = exact_number(value, 'IX-1A ksi stress')
    if number < 0:
        raise ValueError(_piping_reference_rc3('rc3:b3112.ix1a_metric:29:25'))
    return number * FACTOR

def normalize_inputs(inputs):
    """Translate only the explicit Celsius row query; retain all native guards."""
    values = dict(inputs)
    declared = values.pop('ix1a_metric_lookup', None)
    if declared is None:
        return (values, None)
    if not isinstance(declared, Mapping) or 'temperature_c' not in declared or 'temperature_f' in declared:
        raise ValueError('IX-1A metric lookup requires Celsius only')
    if any((values.get(key) is not None for key in _piping_reference('b3112.ix1a_metric:44:50'))):
        raise ValueError('Provide one stress table lookup')
    row = dict(declared)
    row['temperature_f'] = celsius_to_fahrenheit(row.pop('temperature_c'))
    values['ix1a_lookup'] = row
    return (values, declared)

def projection(payload, declared):
    from copy import deepcopy
    lookup = payload.get('stress_lookup')
    if not isinstance(lookup, Mapping) or 'allowable_stress_psi' not in lookup:
        raise ValueError('IX-1A metric conversion requires its native source lookup')
    psi = lookup['allowable_stress_psi']
    ksi = None
    if psi is not None:
        from .stress_lookup_handoff import effective_lookup_inputs
        from .stress_source_admission import apply_note49_basis
        native, _ = normalize_inputs({'ix1a_metric_lookup': declared})
        _, effective = effective_lookup_inputs(lookup, native['ix1a_lookup'], 'ix1a_lookup')
        cell = lookup.get('source_cell')
        if cell is not None:
            ksi = Fraction(cell['value_ksi'])
        else:
            interpolation = lookup['interpolation']
            low, high = interpolation['source_cells']
            ksi = Fraction(low['value_ksi']) + Fraction(interpolation['fraction']) * (Fraction(high['value_ksi']) - Fraction(low['value_ksi']))
        exact_psi = Fraction(apply_note49_basis(lookup, effective, ksi * _piping_reference_rc3('rc3:b3112.ix1a_metric:71:71')))
        small = lookup.get('note19_small_pipe_review')
        if isinstance(small, Mapping) and 'unadjusted_stress_psi' in small:
            exact_psi *= Fraction(small['factor'])
        ksi = exact_psi / 1000
    return dict(schema='b3112.ix1a-metric-conversion/1', temperature_c=exact_number(declared['temperature_c'], 'IX-1A temperature'), temperature_f=celsius_to_fahrenheit(declared['temperature_c']), temperature_unit='C', allowable_stress_ksi=ksi, allowable_stress_mpa=None if ksi is None else stress_ksi_to_mpa(ksi), native_lookup_stress_psi=psi, metric_arithmetic='exact_source_interpolation_and_note_adjustments', ksi_to_mpa_factor=FACTOR, stress_unit='MPa', limits_stress_unit='psi', source_table='IX-1A', source_note='General(d)', source_lines=deepcopy(SOURCE_LINES), edition=EDITION, document_sha256=DOCUMENT_SHA256, engineering_approval='not_evaluated')

def attach(source, payload, declared):
    notes = [n for n in source.stress_notes('IX-1A') if n['group'] == 'general' and n['label'] == 'd']
    if len(notes) != 1 or native_codec().dumps(notes[0]['lines']) != native_codec().dumps(SOURCE_LINES):
        raise ValueError('IX-1A General(d) differs from the pinned source profile')
    return {**payload, 'ix1a_metric_conversion': projection(payload, declared)}

def normalize_stored(inputs, payload):
    values, declared = normalize_inputs(inputs)
    if declared is None:
        if 'ix1a_metric_conversion' in payload:
            raise ValueError('IX-1A metric result has no Celsius request')
        return (values, payload)
    expected = projection(payload, declared)
    if native_codec().dumps(payload.get('ix1a_metric_conversion')) != native_codec().dumps(expected):
        raise ValueError('IX-1A metric conversion contradicts original Celsius request/source')
    native = dict(payload)
    native.pop('ix1a_metric_conversion')
    return (values, native)
