"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
LABEL = 'IX-3A'
FAMILIES = _piping_reference('extraction.export_ix_basic_joint_factors:8:11')

def extract_rows(fragment, notes):
    family = specification_word = None
    for row in fragment['rows']:
        values = [word['text'] for word in row]
        if values[0] in FAMILIES:
            family, specification_word = (FAMILIES[values[_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:18:57')]], None)
            continue
        if len(values) < _piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:20:25') or not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:20:47'), values[-_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:20:69')]):
            continue
        description, factor, note_text = values[-_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:22:49'):]
        prefix = values[:-_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:23:26')]
        if prefix and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:24:35'), prefix[0]):
            specification_word = row[0]
            prefix = prefix[1:]
        if family is None or specification_word is None or len(prefix) > 1:
            raise ValueError(f"Unrecognized IX-3A row on page {fragment['pdf_page']}: {values}")
        printed_spec = specification_word['text']
        organization, specification = ('API', '5L') if printed_spec == 'API5L' else ('ASTM', printed_spec)
        note_labels = re.findall(_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:31:33'), note_text)
        yield {'table_label': LABEL, 'pdf_page': fragment['pdf_page'], 'material_family': family, 'organization': organization, 'specification': specification, 'class_raw': prefix[_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:35:32')] if prefix else None, 'description_raw': description, 'factor': factor, 'note_labels': note_labels, 'notes': [notes[label] for label in note_labels], 'source_words': row, 'specification_source_word': specification_word}

def extracted_records(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as stream:
        first, second, continuation = (r for r in map(json.loads, stream) if r['table_label'] == LABEL)
    notes = {}
    label = None
    for row in continuation['rows']:
        if len(row) == 1 and row[0]['text'].isdigit():
            continue
        match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:49:29'), row[0]['text'])
        if match:
            label = match[1]
            notes[label] = {'pdf_page': continuation['pdf_page'], 'label': label, 'source_rows': []}
        if label is not None:
            notes[label]['source_rows'].append(row)
    entries = [entry for fragment in (first, second) for entry in extract_rows(fragment, notes)]
    if len(entries) != _piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:56:23') or set(notes) != set(_piping_reference_rc3('rc3:extraction.export_ix_basic_joint_factors:56:47')):
        raise ValueError('Unexpected IX-3A factor or note count')
    return (entries, list(notes.values()))

def export(folder):
    entries, notes = extracted_records(folder)
    for name, rows in (('ix_basic_joint_factors', entries), ('ix_basic_joint_notes', notes)):
        with (folder / f'{name}.jsonl').open('w', encoding='utf-8', newline='\n') as output:
            for row in rows:
                output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
