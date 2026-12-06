"""Extract PL-3.6.1-1 rules and positioned evidence from table words."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from collections import Counter
from pathlib import Path
TABLE = 'PL-3.6.1-1'

def building_range(text):
    match = re.fullmatch(_piping_reference_rc3('rc3:extraction.link_pl361_rows:15:25'), text)
    if match is None:
        raise ValueError(f'{TABLE}: unexpected building range {text!r}')
    return (int(match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:18:21')]), int(match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:18:36')]) if match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:18:49')] else None)

def link(folder):
    path = folder / 'pl361_location_changes.jsonl'
    linked = linked_rows(folder)
    path.write_text(''.join((json.dumps(row, separators=(',', ':')) + '\n' for row in linked)), encoding='utf-8', newline='\n')

def linked_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    rows = table['rows']
    notes = {}
    number = None
    for row in rows:
        if row[0]['top'] < _piping_reference_rc3('rc3:extraction.link_pl361_rows:35:27'):
            continue
        marker = row[0]['text']
        if marker in {'(1)', '(2)', '(3)', '(4)', '(5)'}:
            number = int(marker[1])
            if number in notes:
                raise ValueError(f'{TABLE}: duplicate note {number}')
            notes[number] = []
        if number is None:
            raise ValueError(f'{TABLE}: note continuation precedes its marker')
        notes[number].append(row)
    if set(notes) != _piping_reference('extraction.link_pl361_rows:44:21'):
        raise ValueError(f'{TABLE}: missing positioned notes')
    starts = [i for i, row in enumerate(rows) if _piping_reference_rc3('rc3:extraction.link_pl361_rows:48:49') < row[0]['top'] < _piping_reference_rc3('rc3:extraction.link_pl361_rows:48:71') and len(row) >= _piping_reference_rc3('rc3:extraction.link_pl361_rows:49:30') and row[0]['text'][0].isdigit()]
    if len(starts) != _piping_reference_rc3('rc3:extraction.link_pl361_rows:50:22'):
        raise ValueError(f'{TABLE}: expected 18 positioned rows, found {len(starts)}')
    linked = []
    headings = {}
    option = None
    for start, row in enumerate(rows):
        if (match := re.fullmatch(_piping_reference_rc3('rc3:extraction.link_pl361_rows:56:33'), row[0]['text'])):
            option, note = (match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:57:33')], int(match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:57:47')]))
            if option in headings or note != _piping_reference('extraction.link_pl361_rows:56:45')[option]:
                raise ValueError(f"{TABLE}: invalid option heading {row[0]['text']!r}")
            headings[option] = (row, note)
        if start not in starts:
            continue
        if option is None:
            raise ValueError(f'{TABLE}: data row precedes its option heading')
        original, old_count, current, new_count, pressure = (word['text'] for word in row[:_piping_reference_rc3('rc3:extraction.link_pl361_rows:65:91')])
        class_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.link_pl361_rows:66:35'), original)
        pressure_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.link_pl361_rows:67:38'), pressure)
        if not class_match or not re.fullmatch('[1-4]', current) or (not pressure_match):
            raise ValueError(f"{TABLE}: unexpected positioned row: {[w['text'] for w in row]}")
        old_min, old_max = building_range(old_count)
        multistory = new_count == 'Note(4)'
        new_min, new_max = (None, None) if multistory else building_range(new_count)
        multiplier = pressure_match[1]
        rule = {'table_label': TABLE, 'pdf_page': table['pdf_page'], 'option': option, 'original_class': int(class_match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:76:50')]), 'original_division': int(class_match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:76:92')]) if class_match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:76:111')] else None, 'original_min': old_min, 'original_max': old_max, 'current_class': int(current), 'current_min': new_min, 'current_max': new_max, 'multistory_prevalent': multistory, 'pressure_basis': 'test_pressure' if multiplier else 'previous_maop', 'test_multiplier': multiplier, 'sm_percent': int(pressure_match[_piping_reference_rc3('rc3:extraction.link_pl361_rows:80:80')])}
        rule['source_rows'] = [row] + [line for line in rows[start + 1:start + _piping_reference_rc3('rc3:extraction.link_pl361_rows:81:79')] if line[0]['top'] - row[0]['top'] < _piping_reference_rc3('rc3:extraction.link_pl361_rows:82:75')]
        rule['location_words'] = row[:_piping_reference_rc3('rc3:extraction.link_pl361_rows:83:38')]
        rule['pressure_words'] = row[_piping_reference_rc3('rc3:extraction.link_pl361_rows:84:37'):] + [word for line in rule['source_rows'][1:] for word in line]
        heading_words, option_note = headings[option]
        rule['option_heading_words'] = heading_words
        note_numbers = {_piping_reference_rc3('rc3:extraction.link_pl361_rows:87:24'), option_note, _piping_reference_rc3('rc3:extraction.link_pl361_rows:87:40')}
        if rule['multistory_prevalent']:
            note_numbers.add(_piping_reference_rc3('rc3:extraction.link_pl361_rows:89:29'))
        rule['notes'] = [{'number': n, 'source_rows': notes[n]} for n in sorted(note_numbers)]
        linked.append(rule)
    if Counter((rule['option'] for rule in linked)) != _piping_reference('extraction.link_pl361_rows:90:53'):
        raise ValueError(f'{TABLE}: expected nine rows per design option')
    return linked

def verify_links(folder, rules):
    expected_rows = linked_rows(folder)
    if len(rules) != len(expected_rows):
        raise ValueError(f'{TABLE}: stored row count differs from source')
    for ordinal, (stored, expected) in enumerate(zip(rules, expected_rows), 1):
        if stored != expected:
            raise ValueError(f'{TABLE}: stored values or source evidence differ in row {ordinal}')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    link(parser.parse_args().folder)
