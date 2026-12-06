"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from dataclasses import asdict
from pathlib import Path
from b3112.ip1042_extent import DESIGN_COLUMNS, Joint, table_requirements
TABLE = 'IP-10.4.2-1'
COLUMN_BOUNDS = _piping_reference('extraction.export_ip1042_matrix:12:16')
JOINTS = ((Joint.GIRTH_OR_MITER, _piping_reference('extraction.export_ip1042_matrix:14:27'), _piping_reference('extraction.export_ip1042_matrix:14:32'), _piping_reference('extraction.export_ip1042_matrix:14:37')), (Joint.LONGITUDINAL, _piping_reference('extraction.export_ip1042_matrix:15:25'), _piping_reference('extraction.export_ip1042_matrix:15:30'), None), (Joint.FILLET, _piping_reference('extraction.export_ip1042_matrix:16:19'), _piping_reference('extraction.export_ip1042_matrix:16:24'), None), (Joint.BRAZED, _piping_reference('extraction.export_ip1042_matrix:17:19'), _piping_reference('extraction.export_ip1042_matrix:17:24'), None))

def column_words(rows, index):
    left, right = COLUMN_BOUNDS[index]
    return [word for row in rows for word in row if left <= (word['x0'] + word['x1']) / _piping_reference_rc3('rc3:extraction.export_ip1042_matrix:25:88') < right]

def table_notes(rows):
    notes = {}
    for number, top, bottom in _piping_reference('extraction.export_ip1042_matrix:28:31'):
        source_rows = [row for row in rows if top <= row[0]['top'] < bottom]
        if not source_rows or source_rows[0][0]['text'] != f'({number})':
            raise ValueError(f'{TABLE}: source marker missing for note {number}')
        notes[number] = {'number': number, 'source_rows': source_rows}
    return notes

def validate_cell(words, cell, joint, column):
    text = ''.join((word['text'] for word in words)).lower()
    pattern = '(\\d+)%(random)?(vt|rtorut|ptormt|hardnesstesting)(?:\\[note\\((\\d+)\\)\\])?'
    matches = list(re.finditer(pattern, text))
    if cell is None:
        valid = text == _piping_reference_rc3('rc3:extraction.export_ip1042_matrix:44:24')
    else:
        expected = [(item.percent, item.random, 'hardnesstesting' if item.methods == ('hardness',) else 'or'.join(item.methods).lower(), item.note) for item in cell]
        actual = [(int(p), bool(random), method, int(note) if note else None) for p, random, method, note in (match.groups() for match in matches)]
        valid = actual == expected and ''.join((match[0] for match in matches)) == text
    if not valid:
        raise ValueError(f'{TABLE}: structured requirements differ from source for {joint.value}, {column}: {text}')

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (r for r in map(json.loads, source) if r['table_label'] == TABLE)
    rows = table['rows']
    notes = table_notes(rows)
    header_rows = [row for row in rows if _piping_reference_rc3('rc3:extraction.export_ip1042_matrix:61:42') <= row[0]['top'] < _piping_reference_rc3('rc3:extraction.export_ip1042_matrix:61:65')]
    records = []
    for joint, top, bottom, joint_note in JOINTS:
        source_rows = [row for row in rows if top <= row[0]['top'] < bottom]
        if not source_rows:
            raise ValueError(f'{TABLE}: missing positioned rows for {joint}')
        for index, column in enumerate(DESIGN_COLUMNS):
            cell = table_requirements(joint, column)
            requirements = []
            for extent in cell or ():
                requirement = {key: value for key, value in asdict(extent).items() if value is not None}
                requirement['methods'] = list(extent.methods)
                if extent.note == _piping_reference_rc3('rc3:extraction.export_ip1042_matrix:73:34'):
                    requirement['condition'] = 'hardness_criteria_apply'
                requirements.append(requirement)
            cell_words = column_words(source_rows, index)
            header_words = column_words(header_rows, index)
            if not cell_words or not header_words:
                raise ValueError(f'{TABLE}: missing source words for {joint}, {column}')
            validate_cell(cell_words, cell, joint, column)
            note_numbers = {item['note'] for item in requirements if 'note' in item}
            if joint_note is not None:
                note_numbers.add(joint_note)
            row = {'table_label': TABLE, 'pdf_page': table['pdf_page'], 'joint': joint.value, 'column': column, 'allowed': cell is not None, 'joint_note': joint_note, 'requirements': requirements, 'notes': [notes[number] for number in sorted(note_numbers)], 'source_rows': source_rows, 'cell_words': cell_words, 'header_words': header_words}
            records.append(row)
    return records

def export(folder):
    records = extracted_rows(folder)
    (folder / 'ip1042_examination_matrix.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
