"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
ROWS = _piping_reference('extraction.export_ip_joint_factors:7:7')
LABEL = 'IP-2.2.9-1'

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        fragment, = (record for record in map(json.loads, source) if record['table_label'] == LABEL)
    rows = {row[0]['ordinal']: row for row in fragment['rows']}
    note_rows = [row for ordinal, row in rows.items() if _piping_reference_rc3('rc3:extraction.export_ip_joint_factors:17:57') <= ordinal <= _piping_reference_rc3('rc3:extraction.export_ip_joint_factors:17:74')]
    entries = []
    for joint, examination, factor, start, end in ROWS:
        row_slice = [row for ordinal, row in rows.items() if start <= ordinal <= end]
        value_word, = (word for word in rows[start] if word['text'] == factor)
        entries.append({'table_label': LABEL, 'pdf_page': fragment['pdf_page'], 'joint': joint, 'examination': examination, 'factor': value_word['text'], 'source_rows': row_slice, 'factor_source_word': value_word, 'note_rows': note_rows if examination == 'spot_radiography' else []})
    return entries

def export(folder):
    entries = extracted_rows(folder)
    with (folder / 'ip_longitudinal_joint_factors.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for entry in entries:
            output.write(json.dumps(entry, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
