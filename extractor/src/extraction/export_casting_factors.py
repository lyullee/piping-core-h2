"""Extract basic and supplementary casting factors with positioned source words."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
EXAMINATION_NOTES = _piping_reference('extraction.export_casting_factors:8:20')
CASTING_MATERIALS = _piping_reference('extraction.export_casting_factors:15:20')

def casting_note_rows(folder):
    with (folder / 'clause_spans.jsonl').open(encoding='utf-8-sig') as source:
        clause = next((record for record in map(json.loads, source) if record['clause_id'] == 'IP-2.2'))
    page_lines = [line for line in clause['lines'] if line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_casting_factors:17:74') and line.get('table_label') == 'IP-2.2.8-1']
    for code, start, end, prefix in EXAMINATION_NOTES:
        first = next((i for i, line in enumerate(page_lines) if line['word_ordinals'][0] == start))
        last = next((i for i, line in enumerate(page_lines) if line['word_ordinals'][0] == end))
        lines = page_lines[first:last + 1]
        if not lines or not lines[0]['search_text'].startswith(prefix) or lines[-1]['word_ordinals'][0] != end:
            raise ValueError(f'Unexpected IP-2.2.8-1 Note {code} source lines')
        note_text = ' '.join((line['search_text'] for line in lines))
        standards = re.findall(_piping_reference_rc3('rc3:extraction.export_casting_factors:26:31'), note_text)
        if not standards:
            raise ValueError(f'No referenced standards in IP-2.2.8-1 Note {code}')
        yield {'code': code, 'table_label': 'IP-2.2.8-1', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_casting_factors:30:67'), 'standards': standards, 'source_lines': [{key: line[key] for key in ('bbox', 'word_ordinals', 'search_text')} for line in lines]}

def export(folder):
    with (folder / 'casting_examination_notes.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for note in casting_note_rows(folder):
            output.write(json.dumps(note, ensure_ascii=False) + '\n')
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        tables = {r['table_label']: r for r in map(json.loads, source) if r['table_label'] in {'IX-2', 'IP-2.2.8-1', 'IP-2.2.8-2'}}
    entries = casting_factor_rows(tables['IX-2'], tables['IP-2.2.8-1'])
    with (folder / 'casting_quality_factors.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for entry in entries:
            output.write(json.dumps(entry, ensure_ascii=False) + '\n')
    with (folder / 'casting_acceptance_levels.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for record in casting_acceptance_rows(tables['IP-2.2.8-2']):
            output.write(json.dumps(record, ensure_ascii=False) + '\n')

def casting_factor_rows(basic, increased):
    data_rows = basic['rows']
    note_heading = next((index for index, row in enumerate(data_rows) if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_casting_factors:54:90')))
    notes = {}
    note = None
    for words in data_rows[note_heading + 1:]:
        label = re.fullmatch('\\(([1-4])\\)', words[0]['text'])
        if label:
            note = notes.setdefault(label[1], [])
        if note is not None:
            note.append(words)
    entries = []
    family = None
    for words in data_rows[:note_heading]:
        texts = [w['text'] for w in words]
        if len(words) == 1 and texts[0].endswith((_piping_reference_rc3('rc3:extraction.export_casting_factors:67:50'), _piping_reference_rc3('rc3:extraction.export_casting_factors:67:59'))):
            family = texts[0]
        if len(words) != _piping_reference_rc3('rc3:extraction.export_casting_factors:69:25') or not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_casting_factors:69:47'), texts[-_piping_reference_rc3('rc3:extraction.export_casting_factors:69:68')]):
            continue
        if family is None:
            raise ValueError('IX-2 factor precedes its material family')
        raw, description, factor, markers = texts
        spec, _, temper = raw.partition(_piping_reference_rc3('rc3:extraction.export_casting_factors:74:40'))
        labels = re.findall(_piping_reference_rc3('rc3:extraction.export_casting_factors:75:28'), markers)
        entries.append({'table_label': 'IX-2', 'pdf_page': basic['pdf_page'], 'specification': spec, 'temper': temper or None, 'material_family_raw': family, 'description_raw': description, 'factor': factor, 'note_labels': labels, 'notes': {label: notes[label] for label in [_piping_reference_rc3('rc3:extraction.export_casting_factors:79:68'), *labels]}, 'source_words': words})
    if len(entries) != _piping_reference_rc3('rc3:extraction.export_casting_factors:80:23') or set(notes) != set(_piping_reference_rc3('rc3:extraction.export_casting_factors:80:47')):
        raise ValueError('Unexpected IX-2 rows or notes')
    for words in increased['rows']:
        if words[0]['text'] == _piping_reference_rc3('rc3:extraction.export_casting_factors:84:31'):
            break
        if len(words) != _piping_reference_rc3('rc3:extraction.export_casting_factors:86:25') or not words[0]['text'].startswith('('):
            continue
        marker, factor = (word['text'] for word in words)
        groups = []
        for group in marker.split('and'):
            if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_casting_factors:91:32'), group):
                raise ValueError(f'Unexpected IP-2.2.8-1 note expression: {marker}')
            groups.append([alternative.replace('(', '').replace(')', '') for alternative in group.split('or')])
        entries.append({'table_label': 'IP-2.2.8-1', 'pdf_page': increased['pdf_page'], 'factor': factor, 'combination_raw': marker, 'required_groups': groups, 'source_words': words})
    if len(entries) != _piping_reference_rc3('rc3:extraction.export_casting_factors:97:23'):
        raise ValueError('Unexpected IP-2.2.8-1 rows')
    return entries

def casting_acceptance_rows(fragment):
    source_rows = []
    for row in fragment['rows']:
        if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_casting_factors:105:29'):
            break
        source_rows.append(row)
    starts = [index for index, row in enumerate(source_rows) if len(row) == _piping_reference_rc3('rc3:extraction.export_casting_factors:110:23') and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_casting_factors:110:42'), row[1]['text'])]
    if len(starts) != _piping_reference_rc3('rc3:extraction.export_casting_factors:112:22'):
        raise ValueError('Expected seven IP-2.2.8-2 acceptance rows')
    previous_inch_upper = None
    for first, stop in zip(starts, starts[1:] + [len(source_rows)]):
        rows = source_rows[first:stop]
        start = rows[0][0]['ordinal']
        material_text = rows[0][0]['text']
        if material_text == 'Aluminumand' and len(rows) > 1:
            material_text += rows[1][0]['text']
        material = CASTING_MATERIALS[material_text]
        standard = rows[0][1]['text'].removeprefix(_piping_reference_rc3('rc3:extraction.export_casting_factors:122:51'))
        printed_codes = rows[0][_piping_reference_rc3('rc3:extraction.export_casting_factors:123:32')]['text']
        classification = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_casting_factors:124:38'), printed_codes)
        if classification:
            prefix, code_text = classification.groups()
            kind = {'Types': 'type', 'Categories': 'category', 'Codes': 'code'}[prefix]
            codes = re.split(_piping_reference_rc3('rc3:extraction.export_casting_factors:128:29'), code_text)
        elif printed_codes == 'Showninreference' and rows[-1][-1]['text'] == _piping_reference_rc3('rc3:extraction.export_casting_factors:129:77'):
            kind, codes = ('reference_radiographs', [])
        else:
            raise ValueError(f'Unexpected discontinuity classification at word {start}')
        printed_level = rows[0][_piping_reference_rc3('rc3:extraction.export_casting_factors:133:32')]['text']
        level = None if printed_level == '...' else int(printed_level)
        mm = None
        inch = None
        if material == 'steel':
            thickness_text = ''.join((word['text'] for row in rows[1:] for word in row))
            bounds = re.match(_piping_reference_rc3('rc3:extraction.export_casting_factors:139:30'), thickness_text)
            if bounds is None:
                raise ValueError(f'No steel thickness interval at word {start}')
            lower, upper = bounds.groups()
            mm = [int(lower) if lower else None, int(upper)]
            inch_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_casting_factors:145:38'), thickness_text.split('(')[-1])
            if inch_match is None or bool(inch_match[_piping_reference_rc3('rc3:extraction.export_casting_factors:146:53')]) != bool(inch_match[_piping_reference_rc3('rc3:extraction.export_casting_factors:146:76')]):
                raise ValueError(f'Unsupported printed inch thickness at word {start}')
            inch_upper = inch_match[1] + (_piping_reference_rc3('rc3:extraction.export_casting_factors:148:42') if inch_match[_piping_reference_rc3('rc3:extraction.export_casting_factors:148:61')] else '')
            inch = [previous_inch_upper, inch_upper]
            previous_inch_upper = inch_upper
        yield {'table_label': fragment['table_label'], 'pdf_page': fragment['pdf_page'], 'material': material, 'thickness_mm': mm, 'thickness_in': inch, 'organization': 'ASTM', 'standard': standard, 'level_or_class': level, 'discontinuity_kind': kind, 'discontinuity_codes': codes, 'source_rows': rows}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
