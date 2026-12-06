"""Export reviewed mappings between body clauses and Python entry points."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from importlib import import_module
from inspect import signature
from pathlib import Path
from extraction.api import Snapshot
LINKS = _piping_reference('extraction.export_body_api_links:11:8')

def export(folder):
    from b3112.ip9_construction_scope import construction_referrals
    clauses = {}
    for dataset in ('clause_review_index', 'appendix_review_index'):
        with (folder / f'{dataset}.jsonl').open(encoding='utf-8-sig') as source:
            for row in map(json.loads, source):
                clauses.setdefault(row['clause_id'], row)
    rows = []
    seen = set()
    referral_links = tuple(((label, 'b3112.ip9_construction_scope', 'construction_references', 'review_ip_construction_referral') for label, _ in construction_referrals()))
    ix4_links = _piping_reference('extraction.export_body_api_links:740:16')
    for label, module, entry_point, *wrapper_spec in (*LINKS, *referral_links, *ix4_links):
        source = clauses[label]
        row = {'clause_id': label, 'pdf_page': source['pdf_page'], 'pdf_pages': source['pdf_pages'], 'python_module': module, 'entry_point': entry_point, 'wrapper': wrapper_spec[_piping_reference_rc3('rc3:extraction.export_body_api_links:36:36')] if wrapper_spec else entry_point}
        if row['wrapper'] == 'review_ip_weld_acceptance_geometry':
            row.update(pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:39:32'), pdf_pages=_piping_reference('extraction.export_body_api_links:785:47'))
        if entry_point in {'thermal_expansion', 'thermal_displacement_basis', 'elastic_modulus'}:
            row.update(table_label=f"{label}{_piping_reference_rc3('rc3:extraction.export_body_api_links:41:44:f1')}", pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:41:58'), pdf_pages=[_piping_reference_rc3('rc3:extraction.export_body_api_links:41:74')])
        if module == 'b3112.pl361_location_changes' and entry_point == 'calculate_location_change_limit':
            row.update(table_label='PL-3.6.1-1', pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:43:58'), pdf_pages=[_piping_reference_rc3('rc3:extraction.export_body_api_links:43:74')])
        if row['wrapper'] == 'review_ip_production_hardness':
            row.update(table_label='IP-10.4.3-2', pdf_pages=sorted(set(row['pdf_pages']) | {_piping_reference_rc3('rc3:extraction.export_body_api_links:45:92')}))
        if row['wrapper'] == 'review_ip_closure':
            row.update(table_label='IP-3.5-1', pdf_pages=sorted(set(row['pdf_pages']) | {_piping_reference_rc3('rc3:extraction.export_body_api_links:47:89')}))
        if row['wrapper'] == 'review_ip_straight_pipe':
            row.update(table_label='IP-3.2-1', pdf_pages=sorted(set(row['pdf_pages']) | {_piping_reference_rc3('rc3:extraction.export_body_api_links:49:89')}))
        if entry_point in ('review_material_impact_tests', 'review_weld_impact_pieces'):
            row.update(table_label='GR-2.1.3-1', pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:51:58'), pdf_pages=[_piping_reference_rc3('rc3:extraction.export_body_api_links:51:73')])
        if entry_point == 'gr_charpy_temperature_reductions':
            row.update(table_label='GR-2.1.3-2', pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:53:58'), pdf_pages=[_piping_reference_rc3('rc3:extraction.export_body_api_links:53:73')])
        elif entry_point == 'gr_charpy_acceptance_criteria':
            row.update(table_label='GR-2.1.3-3', pdf_page=_piping_reference_rc3('rc3:extraction.export_body_api_links:55:58'), pdf_pages=[_piping_reference_rc3('rc3:extraction.export_body_api_links:55:73')])
        if label == 'IP-2.2.8':
            casting_tables = _piping_reference('extraction.export_body_api_links:803:29')
            if entry_point in casting_tables:
                row['table_label'], row['pdf_page'] = casting_tables[entry_point]
                row['pdf_pages'] = [row['pdf_page']]
        if module == 'extraction.api' and entry_point in ('review_ip_allowable_stress', 'review_ip_bolting_design_stress'):
            row['table_label'] = 'IX-1A' if entry_point == 'review_ip_allowable_stress' else 'IX-4'
        if len(wrapper_spec) == _piping_reference_rc3('rc3:extraction.export_body_api_links:65:32'):
            wrapper = getattr(Snapshot, row['wrapper'])
            selector = tuple(signature(wrapper).parameters)[1]
            row[selector] = wrapper_spec[1]
        identity = (label, module, entry_point, *wrapper_spec) if wrapper_spec else (label, module, entry_point, entry_point)
        if identity in seen:
            raise ValueError(f'Duplicate body API mapping: {identity!r}')
        seen.add(identity)
        if module == 'extraction.api':
            row['class_name'] = 'Snapshot'
        verify_api_link(row)
        rows.append(row)
    for number, page in enumerate(_piping_reference('extraction.export_body_api_links:827:34'), start=1):
        table = f'PL-3.7.1-{number}'
        if number < _piping_reference_rc3('rc3:extraction.export_body_api_links:79:20'):
            entry = 'pl371_design_factors'
        elif number == _piping_reference_rc3('rc3:extraction.export_body_api_links:81:23'):
            entry = 'pl371_chemistry'
        else:
            entry = 'pl371_facility_factors'
        row = {'clause_id': 'PL-3.7.1', 'table_label': table, 'pdf_page': page, 'pdf_pages': [page], 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': entry, 'wrapper': entry}
        if number != _piping_reference_rc3('rc3:extraction.export_body_api_links:89:21'):
            row['wrapper_inputs'] = {'table_label': table}
        verify_api_link(row)
        rows.append(row)
    for clause, table, pages, entry in _piping_reference('extraction.export_body_api_links:843:39'):
        row = {'clause_id': clause, 'table_label': table, 'pdf_page': pages[_piping_reference_rc3('rc3:extraction.export_body_api_links:95:73')], 'pdf_pages': pages, 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': entry, 'wrapper': entry}
        if table == 'IX-1B':
            row['wrapper_inputs'] = {'include_notes': True}
        elif table == 'GR-2.1.2-2':
            row['wrapper_inputs'] = {'include_header_notes': True}
        elif entry == 'casting_acceptance_standard_titles':
            row['wrapper_inputs'] = {'table_label': table}
        elif entry == 'material_index':
            row['wrapper_inputs'] = {'part': 'IP' if table.endswith(_piping_reference_rc3('rc3:extraction.export_body_api_links:105:68')) else 'PL', 'include_notes': True}
        verify_api_link(row)
        rows.append(row)
    for table in ('IX-5A', 'IX-5B', 'IX-5C'):
        row = {'clause_id': table, 'table_label': table, 'pdf_page': _piping_reference_rc3('rc3:extraction.export_body_api_links:110:66'), 'pdf_pages': [_piping_reference_rc3('rc3:extraction.export_body_api_links:110:85')], 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': 'material_performance_table', 'wrapper': 'material_performance_table', 'wrapper_inputs': {'table_label': table}}
        verify_api_link(row)
        rows.append(row)
    with (folder / 'body_api_links.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')

def verify_api_link(row):
    """Check the installed callables and the wrapper's leading routing argument."""
    owner = import_module(row['python_module'])
    if 'class_name' in row:
        owner = getattr(owner, row['class_name'])
    entry = getattr(owner, row['entry_point'], None)
    wrapper = getattr(Snapshot, row['wrapper'], None)
    if not callable(entry) or not callable(wrapper):
        raise ValueError(f'Uncallable body API mapping: {row!r}')
    parameters = tuple(signature(wrapper).parameters)
    if len(parameters) > 1 and parameters[1] in {'kind', 'operation'}:
        selector = parameters[1]
        entry_parameters = signature(entry).parameters
        if selector not in row and selector not in entry_parameters:
            raise ValueError(f'Missing {selector} in body API mapping: {row!r}')
    for selector in ('kind', 'operation', 'role'):
        if selector in row and (len(parameters) < _piping_reference_rc3('rc3:extraction.export_body_api_links:138:50') or parameters[1] != selector or (not row[selector])):
            raise ValueError(f'Invalid {selector} in body API mapping: {row!r}')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
