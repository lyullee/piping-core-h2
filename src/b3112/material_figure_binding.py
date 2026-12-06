"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from collections.abc import Mapping
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
from inspect import signature
from .material_profile import PROFILE
from .provenance import provenance_sha256 as sha
RESULT_KEY = 'figure_impact_assessment'

def review_figure_note4(*, carbon_steel=None, design_minimum=None, unit='F', impact_test_met=None, note2_exception=None):
    """See the public API and extraction documentation."""
    for value in (carbon_steel, impact_test_met, note2_exception):
        if value is not None and type(value) is not bool:
            raise ValueError('Figure scope/test/exception flags require native bool or None')
    if type(unit) is not str or unit not in ('C', 'F'):
        raise ValueError('Figure impact unit requires C or F')
    if design_minimum is not None and (not isinstance(design_minimum, Decimal) or not design_minimum.is_finite()):
        raise ValueError('Figure design minimum requires finite Decimal or None')
    threshold = Decimal(-_piping_reference_rc3('rc3:b3112.material_figure_binding:29:25') if unit == 'C' else -_piping_reference_rc3('rc3:b3112.material_figure_binding:29:49'))
    below = None if design_minimum is None else design_minimum < threshold
    applies = False if False in (carbon_steel, below) else None if None in (carbon_steel, below) else True
    if applies is False:
        status = 'not_applicable'
    elif applies is None:
        status = 'needs_evidence'
    elif impact_test_met is True:
        status = 'met'
    elif note2_exception is True:
        status = 'needs_source_interpretation'
    elif note2_exception is False and impact_test_met is False:
        status = 'not_met'
    else:
        status = 'needs_evidence'
    return dict(schema='b3112.carbon-steel-figure-impact/1', clause_id='Fig. GR-2.1.2-1 Note (4)', pdf_page=36, applies=applies, design_minimum=design_minimum, temperature_unit=unit, threshold=threshold, impact_test_met=impact_test_met, numerical_note2_exception=note2_exception, exception_reference=_piping_reference_rc3('rc3:b3112.material_figure_binding:48:28'), status=status, record_authority='not_authenticated', engineering_approval='not_evaluated')

def evaluate_figure_impact(frame, parent_inputs, evidence):
    if not isinstance(evidence, Mapping) or any((type(k) is not str for k in evidence)) or set(evidence) - {'impact_test_met', 'note2_exception', 'note2_inputs'}:
        raise ValueError('figure_impact_inputs requires declared test/Note2 evidence only')
    if 'note2_inputs' in evidence and 'note2_exception' in evidence:
        raise ValueError('Supply Note2 detail or an exception declaration')
    from .gr21_serviceability import review_carbon_steel_general_minimum
    bound = signature(review_carbon_steel_general_minimum).bind(**parent_inputs)
    bound.apply_defaults()
    parent = bound.arguments
    review_figure_note4(carbon_steel=parent['carbon_steel'], design_minimum=parent['design_minimum'], unit=parent['unit'], impact_test_met=evidence.get('impact_test_met'), note2_exception=evidence.get('note2_exception'))
    note = next((r for r in frame.source('minimum_temperature_notes', kind='numbered') if r['note_label'] == '4'))
    expected = next((r for r in PROFILE['datasets']['gr_minimum_temperature_notes'] if r['kind'] == 'numbered' and r['note_label'] == '4'))
    if sha(note) != sha(expected):
        raise ValueError('Figure Note4 differs from the reviewed source')
    exception = evidence.get('note2_exception')
    child = None
    if 'note2_inputs' in evidence:
        values = evidence['note2_inputs']
        if not isinstance(values, Mapping) or values.get('units') != {'C': 'metric', 'F': 'customary'}[parent['unit']]:
            raise ValueError('Figure and Note2 evidence must share a temperature scale')
        from .gr213_impact import _measurement
        supplied = _measurement(values.get('design_minimum_temperature'), 'Note2 design minimum')
        temperature = parent['design_minimum']
        if supplied is not None and (temperature is None or supplied != Fraction(temperature)):
            raise ValueError(_piping_reference_rc3('rc3:b3112.material_figure_binding:81:29'))
        child = frame.source('review_gr_charpy', 'low_stress_impact_exemption', **dict(values) | dict(design_minimum_temperature=temperature))
        state = child['review']['status']
        exception = True if state == 'exemption_applies' else None if state == 'needs_evidence' else False
    result = review_figure_note4(carbon_steel=parent['carbon_steel'], design_minimum=parent['design_minimum'], unit=parent['unit'], impact_test_met=evidence.get('impact_test_met'), note2_exception=exception)
    result['source_note'] = deepcopy(note)
    if child is not None:
        result['note2_review'] = child
    return result

def validate_context(wrapper, inputs, unit_basis):
    if wrapper == 'review_carbon_steel_general_minimum' and 'figure_impact_inputs' in inputs:
        if unit_basis.get('temperature') not in (None, inputs.get('unit', 'F')):
            raise ValueError('Figure impact temperature unit conflicts with evaluation context')
