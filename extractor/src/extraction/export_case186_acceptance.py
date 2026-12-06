"""Extract Code Case 186's printed flaw acceptance table values."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as stream:
        tables = {row['table_label']: row for row in map(json.loads, stream) if row['table_label'].startswith(_piping_reference_rc3('rc3:extraction.export_case186_acceptance:14:51'))}
    thin = tables['Case 186 Table 1']
    thick = tables['Case 186 Table 2']
    heading = [word['text'] for word in thin['rows'][1]]
    if heading != [_piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:19'), _piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:32'), _piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:40'), _piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:48'), _piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:54'), '(1', _piping_reference_rc3('rc3:extraction.export_case186_acceptance:18:66')]:
        raise ValueError('Unexpected Case 186 Table 1 weld thickness heading')
    entries = []
    for kind, first_word, ratio in _piping_reference('extraction.export_case186_acceptance:19:35'):
        row, = (row for row in thin['rows'] if row[0]['ordinal'] == first_word)
        if [word['text'] for word in row][1:] != [f'≤{ratio}', '≤6.4mm(0.25in.)']:
            raise ValueError('Unexpected Case 186 Table 1 row')
        entries.append({'table_label': thin['table_label'], 'pdf_page': thin['pdf_page'], 'flaw_type': kind, 'max_depth_ratio': ratio, 'max_length_mm': _piping_reference_rc3('rc3:extraction.export_case186_acceptance:28:29'), 'max_length_in': _piping_reference_rc3('rc3:extraction.export_case186_acceptance:28:53'), 'source_words': row})
    thick_entries = []
    headings = [[word['text'] for word in row] for row in thick['rows'][:_piping_reference_rc3('rc3:extraction.export_case186_acceptance:31:73')]]
    if headings[_piping_reference_rc3('rc3:extraction.export_case186_acceptance:32:16'):_piping_reference_rc3('rc3:extraction.export_case186_acceptance:32:18')] != _piping_reference('extraction.export_case186_acceptance:30:24'):
        raise ValueError('Unexpected Case 186 Table 2 weld thickness headings')
    for row in thick['rows']:
        values = [word['text'] for word in row]
        if len(values) != _piping_reference_rc3('rc3:extraction.export_case186_acceptance:36:26') or not all((re.fullmatch(_piping_reference_rc3('rc3:extraction.export_case186_acceptance:36:52'), value) for value in values)):
            continue
        aspect, thin_surface, thin_subsurface, thick_surface, thick_subsurface = values
        thick_entries.append({'table_label': thick['table_label'], 'pdf_page': thick['pdf_page'], 'aspect_ratio': aspect, 'lower_band': {'thickness_mm': _piping_reference('extraction.export_case186_acceptance:43:43'), 'thickness_in': _piping_reference('extraction.export_case186_acceptance:43:69'), 'surface': thin_surface, 'subsurface': thin_subsurface}, 'upper_band': {'thickness_mm': _piping_reference('extraction.export_case186_acceptance:45:43'), 'thickness_in': _piping_reference('extraction.export_case186_acceptance:45:71'), 'surface': thick_surface, 'subsurface': thick_subsurface}, 'source_words': row})
    if [Decimal(row['aspect_ratio']) for row in thick_entries] != [Decimal(_piping_reference_rc3('rc3:extraction.export_case186_acceptance:47:75')) * i for i in range(_piping_reference_rc3('rc3:extraction.export_case186_acceptance:47:102'))]:
        raise ValueError('Unexpected Case 186 Table 2 aspect-ratio axis')
    return entries + thick_entries

def export(folder):
    rows = extracted_rows(folder)
    with (folder / 'case186_acceptance.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
