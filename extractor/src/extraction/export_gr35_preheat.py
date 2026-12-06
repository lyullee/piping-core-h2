"""Extract temperature criteria and positioned evidence from Table GR-3.5-1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLE = 'GR-3.5-1'
GROUPS = _piping_reference('extraction.export_gr35_preheat:8:9')

def criterion(text):
    if text == _piping_reference_rc3('rc3:extraction.export_gr35_preheat:14:15'):
        return {'operator': 'any', 'limit': None}
    match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr35_preheat:16:25'), text)
    if match is None:
        raise ValueError(f'{TABLE}: invalid criterion {text!r}')
    return {'operator': {'<': 'lt', '≥': 'ge', '≤': 'le', '>': 'gt'}[match[_piping_reference_rc3('rc3:extraction.export_gr35_preheat:19:79')]], 'limit': match[_piping_reference_rc3('rc3:extraction.export_gr35_preheat:19:99')]}

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    rows = table['rows']
    notes = [row for row in rows if re.fullmatch('\\([1-4]\\)', row[0]['text'])]
    if [row[0]['text'] for row in notes] != ['(1)', '(2)', '(3)', '(4)']:
        raise ValueError(f'{TABLE}: unexpected note markers')
    result = []
    group_words = None
    for index, words in enumerate(rows):
        if words[0]['text'] in GROUPS and len(words) >= _piping_reference_rc3('rc3:extraction.export_gr35_preheat:32:56'):
            group_words = words[:_piping_reference_rc3('rc3:extraction.export_gr35_preheat:33:33')]
        if len(words) < _piping_reference_rc3('rc3:extraction.export_gr35_preheat:34:24') or not all((w['text'].isdigit() for w in words[-_piping_reference_rc3('rc3:extraction.export_gr35_preheat:34:73'):])):
            continue
        thickness_mm, thickness_in, strength_mpa, strength_ksi, celsius, fahrenheit = words[-_piping_reference_rc3('rc3:extraction.export_gr35_preheat:36:93'):]
        if group_words is None or not all((re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr35_preheat:37:55'), w['text']) for w in words[-_piping_reference_rc3('rc3:extraction.export_gr35_preheat:38:58'):-_piping_reference_rc3('rc3:extraction.export_gr35_preheat:38:61')])):
            raise ValueError(f'{TABLE}: unexpected preheat criteria row')
        inch_text = thickness_in['text']
        inch_words = [thickness_in]
        if inch_text.endswith('⁄'):
            denominators = [w for w in rows[index + 1] if w['text'].isdigit() and thickness_in['x0'] < w['x0'] <= thickness_in['x1'] + _piping_reference_rc3('rc3:extraction.export_gr35_preheat:44:85') and (0 < w['top'] - thickness_in['top'] < _piping_reference_rc3('rc3:extraction.export_gr35_preheat:45:69'))]
            if len(denominators) != 1 or denominators[0]['text'] != _piping_reference_rc3('rc3:extraction.export_gr35_preheat:46:68'):
                raise ValueError(f'{TABLE}: unresolved denominator for {inch_text!r}')
            inch_words.extend(denominators)
            inch_text = inch_text.replace('⁄', '/') + denominators[0]['text']
        result.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], 'material_groups': GROUPS[group_words[_piping_reference_rc3('rc3:extraction.export_gr35_preheat:51:61')]['text']], 'group_words': group_words, 'thickness_mm': thickness_mm['text'], 'thickness_in_source': thickness_in['text'], 'thickness_in': inch_text, 'thickness_in_words': inch_words, 'minimum_tensile_strength_mpa': strength_mpa['text'], 'minimum_tensile_strength_ksi': strength_ksi['text'], 'criteria': {'SI': {'thickness': criterion(thickness_mm['text']), 'tensile_strength': criterion(strength_mpa['text'])}, 'US': {'thickness': criterion(inch_text), 'tensile_strength': criterion(strength_ksi['text'])}}, 'minimum_preheat_c': int(celsius['text']), 'minimum_preheat_f': int(fahrenheit['text']), 'source_words': words, 'note_rows': notes})
    if len(result) != _piping_reference_rc3('rc3:extraction.export_gr35_preheat:64:22'):
        raise ValueError(f'{TABLE}: expected nine criteria rows, got {len(result)}')
    return result
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    records = extracted_rows(folder)
    (folder / 'gr35_preheat_temperatures.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8', newline='\n')
