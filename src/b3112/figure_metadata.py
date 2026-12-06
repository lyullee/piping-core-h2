"""Derived corrections for three independently reviewed2014 source locators.

The frozen extraction/catalog stays untouched. These are source normalization
corrections, not changes to calculation inputs or engineering qualification.
"""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
from copy import deepcopy
PROFILE = ('B31.12-2014', _piping_reference_rc3('rc3:b3112.figure_metadata:10:23'), _piping_reference_rc3('rc3:b3112.figure_metadata:11:4'), 'c99567ebbd170b320667e84504eb2af6acd9c972f0b2cecfe9c4bae00392bedc')

def corrected_figure(row, profile):
    figure = row['figure_id']
    pages = _piping_reference('b3112.figure_metadata:15:10')
    if figure not in pages or tuple(profile) != PROFILE:
        return row
    result = deepcopy(row)
    regions = [r for r in result.get('regions', ()) if r.get('pdf_page') == pages[figure]]
    if len(regions) != 1:
        raise ValueError('Fixed source figure requires one region for metadata correction')
    region = regions[0]
    if figure == 'GR-3.4.3-9':
        old = _piping_reference('b3112.figure_metadata:21:12')
        new = _piping_reference('b3112.figure_metadata:21:48')
        if region['bbox'] not in (old, new):
            raise ValueError('Unexpected branch-preparation figure source extent')
        region['bbox'] = new
        change = dict(field='regions.bbox', original_value=old, corrected_value=new, basis='PDF51 independent graphic/formula end near430pt;432pt retains the whole block and excludes following body paragraphs', review_id='T06-G003')
    elif figure == 'F-2.1.5-1':
        labels = [l for l in region['labels'] if l['text'] == 'L']
        old = _piping_reference('b3112.figure_metadata:28:12')
        new = _piping_reference('b3112.figure_metadata:28:34')
        if len(labels) != 1 or labels[0]['bbox'] not in (old, new):
            raise ValueError('Unexpected F2.1.5 L source locator')
        labels[0]['bbox'] = new
        change = dict(field='regions.labels[L].bbox', original_value=old, corrected_value=new, basis='PDF256 original word7/character48 L bbox, independently reviewed visual window154,220,178,244', review_id='T06-G007')
    else:
        box = _piping_reference('b3112.figure_metadata:34:12')
        labels = [l for l in region['labels'] if l['bbox'] == box]
        if len(labels) != 1 or labels[0]['text'] not in ('t_h', 'T_h'):
            raise ValueError('Unexpected nominal-header symbol location')
        labels[0]['text'] = 'T_h'
        labels[0]['printed_symbol'] = 'T_h with overbar'
        labels[0]['source_role'] = 'nominal_header_wall'
        change = dict(field='regions.labels[bbox333,592,347,606]', original_value='t_h', corrected_value='T_h', basis='PDF101 independently reviewed overbar nominal-header symbol; required-wall t_h at321,561,335,578 remains distinct', review_id='T06-G006')
    result['source_metadata_corrections'] = dict(schema='b3112.figure-source-corrections/1', source_release=dict(zip(('edition', 'document_sha256', 'catalog_sha256', 'staging_sha256'), PROFILE)), changes=(change,), raw_extraction_retained=True, scope='source_normalization_only_not_parametric_geometry_or_engineering_approval')
    return result
