"""Extract the four wall-thickness bands and weld reinforcement limits."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
import re
from pathlib import Path
TABLE = 'GR-3.4.6-1'

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    rows = table['rows']
    note_index, = [i for i, row in enumerate(rows) if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:14:72')]
    records = []
    for i, row in enumerate(rows[:note_index]):
        if not row[0]['text'].startswith(('≤', '>')):
            continue
        denominators = rows[i + 1]
        wall = ''.join((w['text'] for w in row if w['x0'] < _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:20:59')))
        height = ''.join((w['text'] for w in row if w['x0'] >= _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:21:62')))
        wall_numbers = iter((w['text'] for w in denominators if w['x0'] < _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:22:73')))
        height_numbers = iter((w['text'] for w in denominators if w['x0'] >= _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:23:76')))
        wall = re.sub('⁄', lambda _: '/' + next(wall_numbers), wall)
        height = re.sub('⁄', lambda _: '/' + next(height_numbers), height)
        if list(wall_numbers) or list(height_numbers):
            raise ValueError(f'{TABLE}: unexpected fraction denominator')
        bounds = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:28:30'), wall)
        limit = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:29:29'), height)
        if not bounds or not limit or (not any(bounds.groups())):
            raise ValueError(f'{TABLE}: unexpected limits {wall!r}, {height!r}')
        records.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], 'wall_gt_mm': bounds[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:33:45')], 'wall_gt_in': bounds[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:33:70')], 'wall_le_mm': bounds[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:34:45')], 'wall_le_in': bounds[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:34:70')], 'maximum_height_mm': limit[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:35:51')], 'maximum_height_in': limit[_piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:35:82')], 'source_rows': [row, denominators], 'note_rows': rows[note_index + _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:36:91'):]})
    if len(records) != _piping_reference_rc3('rc3:extraction.export_gr346_reinforcement:37:23'):
        raise ValueError(f'{TABLE}: expected four thickness bands')
    return records
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    (folder / 'gr346_weld_reinforcement.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in extracted_rows(folder))), encoding='utf-8', newline='\n')
