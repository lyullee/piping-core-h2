"""Extract the lap-length expression and symbol definitions from Fig. GR-3.8-1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
from pathlib import Path
from .export_clause_review import read
FIGURE = 'GR-3.8-1'
SYMBOLS = ('C', 'D', 'F', 'J', 'L', 'T', 'th', 'W')

def extracted_formula(folder):
    span, = (row for row in read(folder, 'clause_spans') if row['clause_id'] == 'GR-3.8')
    lines = [line for line in span['lines'] if line['clause_label'] == 'GR-3.8.4' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:14:106')]
    start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:15:85'))))
    end = next((i for i in range(start, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:16:89'))))
    source = lines[start:end + 1]
    expression, = [line for line in source if line['search_text'].startswith('= [')]
    if ''.join(expression['search_text'].split()).replace('–', '-') != _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:19:73'):
        raise ValueError(f'{FIGURE}: unexpected lap expression')
    definitions = {}
    for line in source:
        symbol, sep, definition = line['search_text'].partition(' = ')
        if sep and symbol in SYMBOLS:
            if symbol in definitions:
                raise ValueError(f'{FIGURE}: duplicate definition for {symbol}')
            definitions[symbol] = {'definition': definition, 'source_line': line}
    if tuple(definitions) != SYMBOLS or definitions['J']['definition'] != _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:28:74'):
        raise ValueError(f'{FIGURE}: unexpected symbol definitions')
    return {'figure_id': FIGURE, 'pdf_page': _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:30:45'), 'expression': _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:30:63'), 'joint_integrity_factor': _piping_reference_rc3('rc3:extraction.export_brazed_lap_formula:31:38'), 'definitions': definitions, 'source_lines': source}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    (folder / 'brazed_lap_formula.jsonl').write_text(json.dumps(extracted_formula(folder), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
