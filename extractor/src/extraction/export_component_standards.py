"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
import re
from pathlib import Path
try:
    from .api import Snapshot
except ImportError:
    from api import Snapshot
DESIGNATION = re.compile(_piping_reference_rc3('rc3:extraction.export_component_standards:13:25'))
CATEGORIES = ('Bolting', _piping_reference_rc3('rc3:extraction.export_component_standards:15:15'), _piping_reference_rc3('rc3:extraction.export_component_standards:16:4'), 'Miscellaneous')

def extracted_rows(folder):
    snapshot = Snapshot(folder)
    page = snapshot.page(_piping_reference_rc3('rc3:extraction.export_component_standards:22:25'))
    body, notes = page['text_stream'].split(_piping_reference_rc3('rc3:extraction.export_component_standards:23:44'), 1)
    fragment, = [r for r in snapshot.table('IP-8.1.1-1') if r['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_component_standards:24:77')]
    rows_by_key = {}
    for words in fragment['rows']:
        key = ''.join((''.join(word['text'].split()) for word in words))
        rows_by_key.setdefault(key, []).append(words)
    category = None
    records = []
    for line in body.splitlines():
        line = line.strip()
        if line in CATEGORIES:
            category = line
            continue
        match = DESIGNATION.search(line)
        if not category or not match:
            continue
        key = ''.join(line.split())
        candidates = rows_by_key.get(key, [])
        if not candidates:
            suffix = ''.join(match[0].split())
            candidates = [words for key, rows in rows_by_key.items() if key.endswith(suffix) for words in rows]
        words = candidates[0] if len(candidates) == 1 else []
        records.append({'designation': match[_piping_reference_rc3('rc3:extraction.export_component_standards:46:33')], 'organization': match[_piping_reference_rc3('rc3:extraction.export_component_standards:46:59')], 'number': match[_piping_reference_rc3('rc3:extraction.export_component_standards:46:79')], 'category': category.split(' [Note', _piping_reference_rc3('rc3:extraction.export_component_standards:47:49'))[_piping_reference_rc3('rc3:extraction.export_component_standards:47:52')], 'description': line[:match.start()].strip(), 'pdf_page': _piping_reference_rc3('rc3:extraction.export_component_standards:48:24'), 'printed_page': page['printed_label'], 'table_label': 'IP-8.1.1-1', 'word_ordinals': [word['ordinal'] for word in words], 'bbox': [min((w['x0'] for w in words)), min((w['top'] for w in words)), max((w['x1'] for w in words)), max((w['bottom'] for w in words))] if words else None, 'note_numbers': [int(n) for n in re.findall(_piping_reference_rc3('rc3:extraction.export_component_standards:52:56'), line[:match.start()] + category)], 'status': 'extracted'})
    if len(records) != len({r['designation'] for r in records}) or not all((r['bbox'] for r in records)):
        raise ValueError('Duplicate designation or unresolved row coordinates')
    return records

def export(folder):
    records = extracted_rows(folder)
    (folder / 'component_standards.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in records)), encoding='utf8')
    print(len(records))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
