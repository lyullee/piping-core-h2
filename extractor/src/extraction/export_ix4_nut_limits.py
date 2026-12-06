"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
import re
from pathlib import Path
from b3112.ix4_nut_temperature import GRADE_LIMITS, L7_THRESHOLDS, NOTE9_CONDITIONS

def extracted_rows(folder):
    notes = json.loads((folder / 'ix_stress_notes.json').read_text(encoding='utf-8-sig'))
    note, = (row for row in notes if row['table_label'] == 'IX-4' and row['label'] == _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:12:86'))
    threshold_source, = (line for line in note['lines'] if line['raw_text'].strip().startswith(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:13:95')))
    threshold_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:15:8'), threshold_source['raw_text'].strip().replace('−', '-'))
    if threshold_match is None:
        raise ValueError('Could not extract the Grade L7 trigger from IX-4 Note (10)(a)')
    threshold = list(map(int, threshold_match.groups()))
    note9, = (row for row in notes if row['table_label'] == 'IX-4' and row['label'] == _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:21:87'))
    note9_source, = note9['lines']
    note9_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:24:8'), note9_source['raw_text'].strip().replace('−', '-'))
    if note9_match is None:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:28:25'))
    note9_condition = [int(note9_match[_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:29:39')]), int(note9_match[_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:29:60')]), note9_match[_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:29:77')]]
    rows = {}
    for line in note['lines']:
        raw = line['raw_text'].replace('−', '-')
        match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:33:29'), raw.strip())
        if match is None:
            continue
        grades = re.sub('\\[.*?\\]', '', match[1]).replace('and', ',').split(',')
        lower_c, upper_c, lower_f, upper_f = (int(value.replace(',', '')) for value in match.groups()[1:])
        for grade in filter(None, map(str.strip, grades)):
            if grade in rows:
                raise ValueError(f'Duplicate IX-4 grade {grade}')
            rows[grade] = {'grade': grade, 'table_label': 'IX-4', 'note': _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:41:74'), 'limits_c': [lower_c, upper_c], 'limits_f': [lower_f, upper_f], 'source': line}
            if _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:43:15') in match[1]:
                rows[grade].update(l7_threshold=threshold, l7_threshold_source=threshold_source)
            if '[seeNote(9)]' in match[1]:
                rows[grade].update(note9_condition=note9_condition, note9_source=note9_source)
    values = {grade: (tuple(row['limits_c']), tuple(row['limits_f'])) for grade, row in rows.items()}
    if values != GRADE_LIMITS:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:49:25'))
    thresholds = {grade: tuple(row['l7_threshold']) for grade, row in rows.items() if 'l7_threshold' in row}
    if thresholds != L7_THRESHOLDS:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:52:25'))
    conditions = {grade: tuple(row['note9_condition']) for grade, row in rows.items() if 'note9_condition' in row}
    if conditions != NOTE9_CONDITIONS:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:55:25'))
    matched = set()
    with (folder / 'ix_stress_rows.jsonl').open(encoding='utf-8-sig') as source:
        for line in source:
            block = json.loads(line)
            if block['table_label'] != 'IX-4':
                continue
            for row_in_block, entry in enumerate(block['rows'], 1):
                if entry['spec_token'] != 'A194':
                    continue
                left = entry['left']
                grade_word, = (word for word in left['words'] if _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:66:65') <= word['x0'] < _piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:66:85'))
                for grade in grade_word['text'].split(','):
                    if grade in matched or grade not in rows:
                        raise ValueError(f'Unexpected or duplicate IX-4 tabulated grade {grade}')
                    matched.add(grade)
                    rows[grade]['source_product_row'] = {'pdf_page': left['pdf_page'], 'row_in_block': row_in_block, 'grade_word': grade_word}
    if matched != rows.keys():
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_ix4_nut_limits:75:25'))
    return list(rows.values())
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    with (folder / 'ix4_a194_nut_limits.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for row in extracted_rows(folder):
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
