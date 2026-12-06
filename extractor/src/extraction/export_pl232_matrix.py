"""Extract the PL-2.3.2-1 decision matrix from positioned table words."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLE = 'PL-2.3.2-1'
BODY_ROWS = _piping_reference('extraction.export_pl232_matrix:9:12')
BODY_COLUMNS = _piping_reference('extraction.export_pl232_matrix:10:15')

def band(words):
    text = ''.join((word['text'] for word in words)).lower()
    if (match := re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl232_matrix:17:29'), text)):
        lower, upper = (None, int(match[_piping_reference_rc3('rc3:extraction.export_pl232_matrix:18:39')]))
    elif (match := re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl232_matrix:19:31'), text)):
        lower, upper = (int(match[_piping_reference_rc3('rc3:extraction.export_pl232_matrix:20:33')]), int(match[_piping_reference_rc3('rc3:extraction.export_pl232_matrix:20:48')]) if match[_piping_reference_rc3('rc3:extraction.export_pl232_matrix:20:61')] else None)
    else:
        raise ValueError(f'{TABLE}: unrecognized band heading {text!r}')
    return {'lower_exclusive_percent': lower, 'upper_inclusive_percent': upper, 'source_words': words}

def extract(table):
    rows = table['rows']
    note, = [row for row in rows if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_pl232_matrix:28:54')]
    headers, = [row for row in rows if _piping_reference_rc3('rc3:extraction.export_pl232_matrix:29:39') <= row[0]['top'] < _piping_reference_rc3('rc3:extraction.export_pl232_matrix:29:62')]
    for hoop_band, (top, bottom) in enumerate(BODY_ROWS):
        body = [word for row in rows if top <= row[0]['top'] < bottom for word in row]
        hoop_range = band([word for word in body if word['x1'] < BODY_COLUMNS[0][0]])
        for diameter_band, (left, right) in enumerate(BODY_COLUMNS):
            diameter_range = band([word for word in headers if left <= (word['x0'] + word['x1']) / _piping_reference_rc3('rc3:extraction.export_pl232_matrix:34:99') < right])
            words = [word for word in body if left <= (word['x0'] + word['x1']) / _piping_reference_rc3('rc3:extraction.export_pl232_matrix:35:82') < right]
            text = ''.join((word['text'] for word in words))
            if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl232_matrix:37:32'), text):
                raise ValueError(f'{TABLE}: unexpected cell at {hoop_band}, {diameter_band}: {text!r}')
            yield {'pdf_page': table['pdf_page'], 'table_label': TABLE, 'hoop_band': hoop_band, 'diameter_band': diameter_band, 'hoop_range': hoop_range, 'diameter_range': diameter_range, 'paragraphs': re.findall(_piping_reference_rc3('rc3:extraction.export_pl232_matrix:42:44'), text), 'cell_words': words, 'general_note_words': note}

def export(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    records = [json.dumps(row, ensure_ascii=False) for row in extract(table)]
    (folder / 'pl232_reinforcement_rules.jsonl').write_text('\n'.join(records) + '\n', encoding='utf-8')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
