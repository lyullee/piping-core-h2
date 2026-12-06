"""Join source rows on facing IX stress-table pages without discarding source tokens."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
SPEC = re.compile(_piping_reference_rc3('rc3:extraction.export_ix_stress_rows:9:18'))
PAIRS = {**{n: _piping_reference('extraction.export_ix_stress_rows:8:15') for n in range(_piping_reference('extraction.export_ix_stress_rows:8:41'), _piping_reference('extraction.export_ix_stress_rows:8:46'), _piping_reference('extraction.export_ix_stress_rows:8:51'))}, _piping_reference('extraction.export_ix_stress_rows:9:9'): _piping_reference('extraction.export_ix_stress_rows:9:14'), _piping_reference('extraction.export_ix_stress_rows:9:26'): _piping_reference('extraction.export_ix_stress_rows:9:31'), _piping_reference('extraction.export_ix_stress_rows:9:42'): _piping_reference('extraction.export_ix_stress_rows:9:47'), _piping_reference('extraction.export_ix_stress_rows:9:59'): _piping_reference('extraction.export_ix_stress_rows:9:64'), _piping_reference('extraction.export_ix_stress_rows:9:76'): _piping_reference('extraction.export_ix_stress_rows:9:81')}
SINGLE = _piping_reference('extraction.export_ix_stress_rows:10:9')

def anchors(fragment, limits):
    low, high = limits
    for row in fragment['rows']:
        for word in row:
            if low <= word['x0'] <= high and SPEC.fullmatch(word['text']):
                yield word

def source_row(fragment, anchor):
    words = [w for row in fragment['rows'] for w in row if abs(w['top'] - anchor['top']) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_rows:26:49')]
    return {'pdf_page': fragment['pdf_page'], 'anchor': anchor, 'words': sorted(words, key=lambda word: word['x0'])}

def export(folder):
    fragments = {}
    for line in (folder / 'tables_by_label.jsonl').read_text(encoding='utf8').splitlines():
        fragment = json.loads(line)
        if fragment['table_label'] in {'IX-1A', 'IX-4'}:
            fragments[fragment['pdf_page']] = fragment
    pairs = []
    for number, limits in PAIRS.items():
        left, right = (fragments[number], fragments[number + _piping_reference_rc3('rc3:extraction.export_ix_stress_rows:39:60')])
        right_anchors = list(anchors(right, _piping_reference('extraction.export_ix_stress_rows:38:44')))
        used = set()
        rows = []
        for word in anchors(left, limits):
            candidates = [w for w in right_anchors if w['text'] == word['text'] and abs(w['top'] - word['top']) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_rows:45:90')]
            counterpart = candidates[0] if len(candidates) == 1 else None
            if counterpart and counterpart['ordinal'] in used:
                raise ValueError(f'Duplicate right-side anchor on page {number + 1}')
            if counterpart:
                used.add(counterpart['ordinal'])
            rows.append({'spec_token': word['text'], 'left': source_row(left, word), 'right': source_row(right, counterpart) if counterpart else None, 'status': 'position_and_spec_match' if counterpart else 'unmatched_left'})
        rows.extend(({'spec_token': word['text'], 'left': None, 'right': source_row(right, word), 'status': 'unmatched_right'} for word in right_anchors if word['ordinal'] not in used))
        pairs.append({'table_label': left['table_label'], 'pdf_pages': [number, number + _piping_reference_rc3('rc3:extraction.export_ix_stress_rows:57:89')], 'rows': rows})
    for number, limits in SINGLE.items():
        fragment = fragments[number]
        pairs.append({'table_label': fragment['table_label'], 'pdf_pages': [number], 'rows': [{'spec_token': word['text'], 'left': source_row(fragment, word), 'right': None, 'status': 'single_page'} for word in anchors(fragment, limits)]})
    pairs.sort(key=lambda block: block['pdf_pages'])
    (folder / 'ix_stress_rows.jsonl').write_text(''.join((json.dumps(block, ensure_ascii=False) + '\n' for block in pairs)), encoding='utf8')
    for block in pairs:
        statuses = {}
        for row in block['rows']:
            statuses[row['status']] = statuses.get(row['status'], 0) + 1
        print(block['pdf_pages'], statuses)
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
