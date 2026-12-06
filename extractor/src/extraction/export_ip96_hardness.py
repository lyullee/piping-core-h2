"""Extract printed hardness limits with their source rows and note."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLE = 'IP-9.6.3-1'

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    rows = table['rows']
    note, = [row for row in rows if row[0]['text'] == '(1)']
    headings = rows[1:_piping_reference_rc3('rc3:extraction.export_ip96_hardness:17:22')]
    scales = ('VickersHV', 'Rockwell15N')
    if [[w['text'] for w in row[-_piping_reference_rc3('rc3:extraction.export_ip96_hardness:19:33'):]] for row in headings] != [list(scales), ['Maximum'] * _piping_reference_rc3('rc3:extraction.export_ip96_hardness:19:91'), ['Hardness'] * _piping_reference_rc3('rc3:extraction.export_ip96_hardness:19:109')]:
        raise ValueError(f'{TABLE}: unexpected hardness column headings')
    result = []
    for i, words in enumerate(rows):
        if len(words) != _piping_reference_rc3('rc3:extraction.export_ip96_hardness:23:25') or not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ip96_hardness:23:47'), words[0]['text']):
            continue
        groups, _, vickers, rockwell = (word['text'] for word in words)
        continuation = rows[i + 1]
        source_rows = [words]
        if len(continuation) == 1 and continuation[0]['text'] in _piping_reference('extraction.export_ip96_hardness:26:65'):
            source_rows.append(continuation)
        for group in groups.split(','):
            result.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], 'group': group, 'vickers_hv_max': int(vickers), 'rockwell_15n_max': int(rockwell), 'source_rows': source_rows, 'note_words': note, 'scale_cells': {key: {'source_word': words[index], 'heading_words': [row[index] for row in headings]} for key, index in _piping_reference('extraction.export_ip96_hardness:35:49')}})
    if [row['group'] for row in result] != _piping_reference('extraction.export_ip96_hardness:37:43'):
        raise ValueError(f'{TABLE}: missing or duplicate material groups')
    return result
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    records = extracted_rows(folder)
    (folder / 'ip96_hardness_limits.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8', newline='\n')
