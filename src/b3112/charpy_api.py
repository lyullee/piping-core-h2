"""Charpy Snapshot entry contract and declared evidence boundary."""

from b3112._reference_data import reference_literal as _piping_reference
from copy import deepcopy

from . import gr213_impact as rules
from .charpy_evidence import owned_inputs,validate_binding,make_assessment
from .charpy_sources import CharpySources


ROUTES=_piping_reference('b3112.charpy_api:9:7')


def evaluate(source,kind,inputs,*,include_table_data=False,charpy_context=None,evidence_records=()):
    if not isinstance(kind,str) or kind not in ROUTES:raise ValueError('Unknown Charpy review kind')
    if type(include_table_data) is not bool:raise ValueError('include_table_data must be bool')
    if {'strength_limits','size_limits','include_details'}.intersection(inputs):raise ValueError('Snapshot Charpy criteria/details are source controlled; use the pure core for custom values')
    if kind == 'energy':
        for name in ('initial', 'retest'):
            if name in inputs and not (name == 'retest' and inputs[name] is None):
                rules._energy_reading_iterator(inputs[name])
    if kind == 'lateral_expansion':
        for name in ('initial', 'retest', 'after_reheat'):
            if name in inputs and not (name != 'initial' and inputs[name] is None):
                rules._lateral_reading_iterator(inputs[name])
    if kind == 'weld_energy_basis' and 'base_minimum_tensile_strengths' in inputs:
        rules._weld_basis_iterator(inputs['base_minimum_tensile_strengths'])
    if kind == 'weld_test_pieces':
        rules._validate_weld_piece_input_shapes(inputs)
    values=owned_inputs(inputs)
    release=dict(edition=source.edition,document_sha256=source.sha256,catalog_sha256=source.verified_catalog_sha256,staging_sha256=source.verified_staging_sha256)
    validate_binding(charpy_context,evidence_records,source_release=release,kind=kind,inputs=values)
    sources=CharpySources(source,kind,dict(charpy_context=charpy_context,charpy_inputs=values,evidence_records=tuple(evidence_records)))
    native_values=dict(values)
    has_pipeline_alternative='api5l_annex_g' in native_values
    pipeline_alternative=native_values.pop('api5l_annex_g',None)
    if has_pipeline_alternative:
        if kind!='procedure':raise ValueError('API5L permission selection belongs to the procedure route')
        from .gr213_pipeline_alternative import review_permission
        review_permission(pipeline_alternative)
    result=source._review_gr_charpy(kind,include_table_data=include_table_data,_sources=sources,**native_values)
    if has_pipeline_alternative:
        from .gr213_pipeline_alternative import assess
        result['api5l_annex_g_assessment']=assess(pipeline_alternative,result['source_lines'])
    result['charpy_assessment']=make_assessment(kind,charpy_context,values,evidence_records,result)
    result['evidence_coverage']=result['charpy_assessment'].coverage()
    return result
