"""Extract IX stress-table notes and link printed material-row note references."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from collections import Counter
from pathlib import Path
LABEL = re.compile(_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:10:19'))
ROW_NOTES = re.compile(_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:11:23'))
NOTE_X = {**dict.fromkeys(range(_piping_reference('extraction.export_ix_stress_notes:10:32'), _piping_reference('extraction.export_ix_stress_notes:10:37'), _piping_reference('extraction.export_ix_stress_notes:10:42')), _piping_reference('extraction.export_ix_stress_notes:10:46')), _piping_reference('extraction.export_ix_stress_notes:10:52'): _piping_reference('extraction.export_ix_stress_notes:10:57'), _piping_reference('extraction.export_ix_stress_notes:10:62'): _piping_reference('extraction.export_ix_stress_notes:10:67'), _piping_reference('extraction.export_ix_stress_notes:11:10'): _piping_reference('extraction.export_ix_stress_notes:11:15'), _piping_reference('extraction.export_ix_stress_notes:11:20'): _piping_reference('extraction.export_ix_stress_notes:11:25'), _piping_reference('extraction.export_ix_stress_notes:11:30'): _piping_reference('extraction.export_ix_stress_notes:11:35'), _piping_reference('extraction.export_ix_stress_notes:11:40'): _piping_reference('extraction.export_ix_stress_notes:11:45'), _piping_reference('extraction.export_ix_stress_notes:11:50'): _piping_reference('extraction.export_ix_stress_notes:11:55'), _piping_reference('extraction.export_ix_stress_notes:11:60'): _piping_reference('extraction.export_ix_stress_notes:11:65'), _piping_reference('extraction.export_ix_stress_notes:11:70'): _piping_reference('extraction.export_ix_stress_notes:11:75')}
NOTE_PAGES = _piping_reference('extraction.export_ix_stress_notes:12:13')

def load_lines(path):
    with path.open(encoding='utf8') as stream:
        for line in stream:
            yield json.loads(line)

def extract_notes(folder):
    notes = {}
    for fragment in load_lines(folder / 'tables_by_label.jsonl'):
        table = fragment['table_label']
        page = fragment['pdf_page']
        if page not in NOTE_PAGES.get(table, ()):
            continue
        group = None
        current = None
        for row in fragment['rows']:
            text = ' '.join((w['text'] for w in row))
            if text.startswith(_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:34:31')):
                group, current = ('general', None)
                continue
            if text.startswith((_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:37:32'), _piping_reference_rc3('rc3:extraction.export_ix_stress_notes:37:42'))):
                group, current = ('numbered', None)
                continue
            if group is None or (len(row) == 1 and text == str(page - _piping_reference_rc3('rc3:extraction.export_ix_stress_notes:40:70'))):
                continue
            label = LABEL.match(text)
            if label and (group == 'general' or label[1][0].isdigit()):
                key = (table, group, label[_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:44:43')])
                if key in notes:
                    raise ValueError(f'Duplicate note {key}')
                current = {'table_label': table, 'group': group, 'label': label[_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:47:80')], 'lines': []}
                notes[key] = current
            if current:
                current['lines'].append({'pdf_page': page, 'raw_text': text, 'word_ordinals': [w['ordinal'] for w in row]})
    return notes

def resolve_reference(notes, table, label):
    if (table, 'numbered', label) in notes:
        return (label, 'note_label_match')
    parent = label.rstrip('abcdefghijklmnopqrstuvwxyz')
    if parent != label and (table, 'numbered', parent) in notes:
        return (parent, 'subparagraph_candidate')
    return (None, 'unresolved')

def export(folder):
    notes = extract_notes(folder)
    (folder / 'ix_stress_notes.json').write_text(json.dumps(list(notes.values()), ensure_ascii=False, indent=_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:68:68')) + '\n', encoding='utf8')
    cell_rows = {(tuple(row['pdf_pages']), row['row_in_block']): row for row in load_lines(folder / 'ix_stress_cells.jsonl')}
    counts = Counter()
    with (folder / 'ix_stress_note_links.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for block in load_lines(folder / 'ix_stress_rows.jsonl'):
            table = block['table_label']
            for index, row in enumerate(block['rows'], 1):
                side = row['left']
                if side is None:
                    continue
                page = side['pdf_page']
                refs = []
                for word in side['words']:
                    if abs(word['x0'] - NOTE_X[page]) > _piping_reference_rc3('rc3:extraction.export_ix_stress_notes:84:56') or not ROW_NOTES.fullmatch(word['text']):
                        continue
                    for label in re.findall(_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:86:44'), word['text']):
                        target, status = resolve_reference(notes, table, label)
                        ref = {'printed_label': label, 'target_note': target, 'status': status, 'pdf_page': page, 'source_word': word}
                        if status == 'subparagraph_candidate':
                            sublabel = label[len(target):]
                            lines = notes[table, 'numbered', target]['lines']
                            starts = [i for i, line in enumerate(lines) if line['raw_text'].startswith(f'({sublabel})')]
                            if len(starts) == 1:
                                start = starts[0]
                                end = next((i for i in range(start + 1, len(lines)) if LABEL.match(lines[i]['raw_text'])), len(lines))
                                ref.update(status='subparagraph_label_match', target_subparagraph=sublabel, target_lines=lines[start:end])
                        refs.append(ref)
                        status = ref['status']
                        counts[status] += 1
                cells = cell_rows[tuple(block['pdf_pages']), index]['cells']
                marker_note = _piping_reference_rc3('rc3:extraction.export_ix_stress_notes:105:30') if table == 'IX-1A' else _piping_reference_rc3('rc3:extraction.export_ix_stress_notes:105:59')
                markers = [{'pdf_page': cell['pdf_page'], 'temperature_f': cell['temperature_f'], 'marks': cell['marks'], 'legend_note': marker_note, 'source_words': cell['source_words'], 'status': 'scope_review_required'} for cell in cells if cell['marks']]
                for marker in markers:
                    printed = ''.join((word['text'] for word in sorted(marker['source_words'], key=lambda word: word['x0'])))
                    first_mark, last_mark = (marker['marks'][_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:116:60')], marker['marks'][-_piping_reference_rc3('rc3:extraction.export_ix_stress_notes:116:81')])
                    at_left = printed.startswith(first_mark)
                    at_right = printed.endswith(last_mark)
                    if at_left != at_right:
                        marker['printed_side'] = 'left' if at_left else 'right'
                        double_bar = '(cid:2)' in marker['marks']
                        marker['legend_temperature_direction'] = 'below' if at_left and (not double_bar) else 'above'
                if markers and (table, 'numbered', marker_note) not in notes:
                    raise ValueError(f'Missing marker legend for {table}')
                counts['marker_legend_candidate'] += len(markers)
                output.write(json.dumps({'table_label': table, 'pdf_pages': block['pdf_pages'], 'row_in_block': index, 'spec_token': row['spec_token'], 'refs': refs, 'marker_legend_links': markers}, ensure_ascii=False) + '\n')
    print(Counter(((table, group) for table, group, _ in notes)))
    print(counts)
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
