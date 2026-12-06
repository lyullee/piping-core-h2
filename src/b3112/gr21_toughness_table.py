"""GR-2.1.2-1 groups 2/3; evidence declarations never authenticate suitability."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from collections.abc import Mapping
from decimal import Decimal
from inspect import signature
from .gr52_operations import _both_conditions, _work_control_finding
from .provenance import provenance_sha256 as sha
TABLE = 'GR-2.1.2-1'
TABLE_SHA256 = _piping_reference_rc3('rc3:b3112.gr21_toughness_table:12:15')
DOCUMENT_SHA256 = _piping_reference_rc3('rc3:b3112.gr21_toughness_table:13:18')
RESULT_KEY = 'toughness_table_assessment'
BOOL_FIELDS = _piping_reference('b3112.gr21_toughness_table:13:14')

def _any(values):
    return True if True in values else None if None in values else False

def _not(value):
    return None if value is None else not value

def review_table_toughness(*, design_minimum, reference_minimum, table_basis):
    """See the public API and extraction documentation."""
    for value in (design_minimum, reference_minimum):
        if not isinstance(value, Decimal) or not value.is_finite():
            raise ValueError('Toughness temperatures require finite Decimal values')
    if not isinstance(table_basis, Mapping):
        raise ValueError('table_basis requires a mapping')
    allowed = {'material_family', 'temperature_unit', 'carbon_percent', *BOOL_FIELDS}
    if any((type(key) is not str for key in table_basis)) or set(table_basis) - allowed:
        raise ValueError('Unknown toughness table evidence field')
    family = table_basis.get('material_family')
    unit = table_basis.get('temperature_unit')
    if type(family) is not str or family not in ('austenitic_stainless', 'nonferrous_group3'):
        raise ValueError('Select austenitic_stainless or nonferrous_group3')
    if type(unit) is not str or unit not in ('C', 'F'):
        raise ValueError('Toughness temperature_unit requires C or F')
    values = {name: table_basis.get(name) for name in BOOL_FIELDS}
    if any((value is not None and type(value) is not bool for value in values.values())):
        raise ValueError('Toughness evidence flags require native bool or None')
    carbon = table_basis.get('carbon_percent')
    if carbon is not None and (not isinstance(carbon, Decimal) or not carbon.is_finite() or (not Decimal(_piping_reference_rc3('rc3:b3112.gr21_toughness_table:52:46')) <= carbon <= Decimal(_piping_reference_rc3('rc3:b3112.gr21_toughness_table:52:70')))):
        raise ValueError('carbon_percent requires finite Decimal in [0,100] or None')
    column = 'A' if design_minimum >= reference_minimum else 'B'
    below = design_minimum < Decimal(-_piping_reference_rc3('rc3:b3112.gr21_toughness_table:55:38') if unit == 'C' else -_piping_reference_rc3('rc3:b3112.gr21_toughness_table:55:62'))
    checks = []

    def check(name, row, applies, supplied):
        checks.append(_work_control_finding(name, f'Table {TABLE} {row}', applies, supplied, page=35))
    if family == 'austenitic_stainless':
        except24 = _any((values['note2_exception'], values['note4_exception']))
        base_trigger = _both_conditions(_any((None if carbon is None else carbon > Decimal(_piping_reference_rc3('rc3:b3112.gr21_toughness_table:65:63')), _not(values['solution_heat_treated']))), below)
        base_applies = _both_conditions(True if column == 'B' else base_trigger, _not(except24))
        weld_applies = _both_conditions(True if column == 'B' else below, _not(_any((except24, values['weld_b6_exception']))))
        check('base_impact_test_met', 'B-2' if column == 'B' else 'A-2(a)', base_applies, values['base_impact_test_met'])
        check('weld_impact_test_met', 'B-2' if column == 'B' else 'A-2(b)', weld_applies, values['weld_impact_test_met'])
    else:
        check('group3_base_no_additional_table_tests', 'A-3(a)', column == 'A', True)
        route = True if column == 'B' else _not(values['filler_within_base_composition_range'])
        for name in ('base_note5_suitable', 'weld_note5_suitable', 'haz_note5_suitable'):
            check(name, 'B-3 via A-3(b)' if column == 'A' else 'B-3', route, values[name])
    status = 'not_met' if any((c.status == 'not_met' for c in checks)) else 'needs_evidence' if any((c.status == 'needs_evidence' for c in checks)) else 'met'
    return dict(schema='b3112.material-toughness-table/1', material_family=family, column=column, temperature_unit=unit, checks=tuple(checks), status=status, qualified={'not_met': False, 'needs_evidence': None, 'met': True}[status], material_specification_tests='not_evaluated', record_authority='not_authenticated', engineering_approval='not_evaluated')

def _effective(inputs, basis):
    from .gr21_serviceability import review_listed_low_temperature_use
    review_listed_low_temperature_use(**inputs)
    result = review_table_toughness(design_minimum=inputs['design_minimum'], reference_minimum=inputs['reference_minimum'], table_basis=basis)
    effective = dict(inputs)
    selected = 'column_' + result['column'].lower() + '_qualified'
    effective[selected] = _both_conditions(inputs.get(selected), result['qualified'])
    return (effective, result)

def bind_table_inputs(source, inputs, basis):
    effective, result = _effective(inputs, basis)
    if source.sha256 != DOCUMENT_SHA256 or sha(source.table(TABLE)) != TABLE_SHA256:
        raise ValueError('Toughness table source differs from reviewed PDF35 extraction')
    result['source'] = dict(table_label=TABLE, pdf_page=35, table_sha256=TABLE_SHA256, document_sha256=DOCUMENT_SHA256, qualification='local_source_review_not_engineering_approval')
    return (effective, result)

def validate_stored_case(case):
    if case.get('wrapper') != 'review_listed_low_temperature_use':
        return
    from .gr21_serviceability import review_listed_low_temperature_use
    from .material_runtime import call_frame
    arguments = call_frame(case['wrapper'], case['args'], case['inputs'])[0]
    original = dict(arguments['inputs'])
    result = case['result']
    if 'table_basis' not in original:
        if RESULT_KEY in result:
            raise ValueError('Unexpected toughness table assessment without original evidence')
        return
    basis = original.pop('table_basis')
    effective, expected = _effective(original, basis)
    expected['source'] = dict(table_label=TABLE, pdf_page=35, table_sha256=TABLE_SHA256, document_sha256=DOCUMENT_SHA256, qualification='local_source_review_not_engineering_approval')
    if sha(result.get(RESULT_KEY)) != sha(expected):
        raise ValueError('Stored toughness table result contradicts original evidence')
    calls = [c for c in result['native_calls'] if c.name == case['wrapper']]
    bound = signature(review_listed_low_temperature_use).bind(**effective)
    bound.apply_defaults()
    if len(calls) != 1 or sha(calls[0].arguments) != sha(bound.arguments):
        raise ValueError('Stored parent qualification differs from detailed table gate')
    if sha(result['checks']) != sha(review_listed_low_temperature_use(**effective)):
        raise ValueError('Stored parent checks contradict detailed table qualification')
    bindings = [b for b in result['material_proof_bindings'] if b['handler'] == case['wrapper']]
    canonical = lambda values: {key: values[key] for key in sorted(values)}
    if len(bindings) != 1 or sha(canonical(bindings[0]['inputs'])) != sha(canonical(effective)):
        raise ValueError('Stored table parent proof invocation differs')

def validate_context(wrapper, inputs, unit_basis):
    if wrapper != 'review_listed_low_temperature_use':
        return
    basis = inputs.get('table_basis')
    if isinstance(basis, Mapping) and unit_basis.get('temperature') not in (None, basis.get('temperature_unit')):
        raise ValueError('Toughness table temperature unit conflicts with evaluation context')
