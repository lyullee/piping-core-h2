"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLE = 'PL-3.7.5-1'
SIZE_KEYS = _piping_reference('extraction.export_pl375_bends:8:12')

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    records = []
    for words in table['rows']:
        size = words[0]['text']
        if size in SIZE_KEYS:
            key, value = SIZE_KEYS[size]
        elif size in _piping_reference('extraction.export_pl375_bends:19:21'):
            key, value = ('nps', int(size))
        else:
            continue
        _, deflection, radius = (word['text'] for word in words)
        radius_match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl375_bends:26:36'), radius)
        if radius_match is None:
            raise ValueError(f'{TABLE}: unexpected radius {radius!r}')
        if key == 'nps_lt' and deflection == _piping_reference_rc3('rc3:extraction.export_pl375_bends:29:45'):
            deflection = None
        elif key == 'nps_lt' or not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl375_bends:31:49'), deflection):
            raise ValueError(f'{TABLE}: unexpected deflection {deflection!r}')
        records.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], key: value, 'minimum_radius_in_diameters': int(radius_match[_piping_reference_rc3('rc3:extraction.export_pl375_bends:34:72')]), 'maximum_deflection_deg': deflection, 'source_words': words})
    if [row['source_words'][0]['text'] for row in records] != _piping_reference('extraction.export_pl375_bends:34:62'):
        raise ValueError(f'{TABLE}: missing, duplicate, or misplaced size rows')
    return records

def factory_elbow_rule(folder):
    candidate_id = _piping_reference_rc3('rc3:extraction.export_pl375_bends:42:19')
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidate, = (row for row in map(json.loads, source) if row['id'] == candidate_id)
    text = candidate['raw_text']
    limits = re.search(_piping_reference_rc3('rc3:extraction.export_pl375_bends:46:23'), text)
    if limits is None or candidate['clause_id'] != 'PL-3.7.5':
        raise ValueError('Unexpected PL-3.7.5(b) elbow rule')
    return {'clause_id': 'PL-3.7.5(b)', 'candidate_id': candidate_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'minimum_crotch_arc_length_in': int(limits[_piping_reference_rc3('rc3:extraction.export_pl375_bends:52:51')]), 'minimum_applicable_nps': int(limits[_piping_reference_rc3('rc3:extraction.export_pl375_bends:52:93')])}

def direction_change_rule(folder):
    candidate_id = 'f3a929a4e8f4bf80d0ab83a8'
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidate, = (row for row in map(json.loads, source) if row['id'] == candidate_id)
    text = candidate['raw_text']
    methods = re.search(_piping_reference('extraction.export_pl375_bends:59:24'), text)
    if methods is None or candidate['clause_id'] != 'PL-3.7.5':
        raise ValueError('Unexpected PL-3.7.5(a) direction change rule')
    return {'clause_id': 'PL-3.7.5(a)', 'candidate_id': candidate_id, 'raw_text': text, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'permitted_methods': [method.removesuffix(_piping_reference_rc3('rc3:extraction.export_pl375_bends:67:50')) for method in methods.groups()], 'applicable_limitations_required': True}
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    rows = extracted_rows(folder)
    (folder / 'pl375_bend_limits.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8', newline='\n')
    (folder / 'pl375_factory_elbow_rules.jsonl').write_text(json.dumps(factory_elbow_rule(folder), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    (folder / 'pl375_direction_change_rules.jsonl').write_text(json.dumps(direction_change_rule(folder), ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
