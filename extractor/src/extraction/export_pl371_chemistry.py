"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLE = 'PL-3.7.1-4'
FAMILIES = _piping_reference('extraction.export_pl371_chemistry:8:11')

def bounds(text):
    match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:14:25'), text)
    if match is None:
        raise ValueError(f'{TABLE}: invalid chemistry interval {text!r}')
    return (match[_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:17:17')], match[_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:17:27')] or match[_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:17:39')])

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    records = []
    family_heading = None
    for row in table['rows']:
        label = row[0]['text']
        if label in FAMILIES:
            family_heading = row
        if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:29:28'), label):
            continue
        if family_heading is None or FAMILIES[family_heading[0]['text']][0] != label[0]:
            raise ValueError(f'{TABLE}: unexpected family for group {label}')
        _, carbon, sulfur = row
        carbon_gt, carbon_le = bounds(carbon['text'])
        sulfur_gt, sulfur_le = bounds(sulfur['text'])
        records.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], 'family': FAMILIES[family_heading[_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:37:58')]['text']][_piping_reference_rc3('rc3:extraction.export_pl371_chemistry:37:70')], 'group': label, 'carbon_gt': carbon_gt, 'carbon_le': carbon_le, 'sulfur_gt': sulfur_gt, 'sulfur_le': sulfur_le, 'source_words': row, 'family_heading_words': family_heading})
    if [row['group'] for row in records] != [f'{family}{n}' for family in 'AB' for n in range(1, _piping_reference_rc3('rc3:extraction.export_pl371_chemistry:41:97'))]:
        raise ValueError(f'{TABLE}: missing, duplicate or misplaced group rows')
    return records

def export(folder):
    records = extracted_rows(folder)
    (folder / 'pl371_chemistry.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
