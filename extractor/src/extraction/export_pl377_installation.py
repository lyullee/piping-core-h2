"""Extract ditch installation and backfill requirements from PL-3.7.7."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    candidate_id = 'b44ef4b9c65cbe8ebf5d00d6'
    handling_id = 'a306c8acd514731e8944aa34'
    backfill = _piping_reference('extraction.export_pl377_installation:11:15')
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in (candidate_id, handling_id) or row['id'] in backfill}
    handling = candidates[handling_id]
    handling_text = handling['raw_text']
    activities = re.search(_piping_reference('extraction.export_pl377_installation:21:27'), handling_text)
    if handling['clause_id'] != 'PL-3.7.7' or activities is None or _piping_reference_rc3('rc3:extraction.export_pl377_installation:21:15') not in handling_text or (_piping_reference('extraction.export_pl377_installation:24:15') not in handling_text):
        raise ValueError('Unexpected PL-3.7.7(a) pipe handling rule')
    handling_rule = {'clause_id': 'PL-3.7.7(a)', 'candidate_id': handling_id, 'pdf_pages': sorted({source['pdf_page'] for source in handling['sources']}), 'raw_text': handling_text, 'equipment_selection_in_scope': True, 'activities': list(activities.groups()), 'objective': 'prevent_pipe_damage'}
    (folder / 'pl377_handling_rules.jsonl').write_text(json.dumps(handling_rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    candidate = candidates[candidate_id]
    text = candidate['raw_text']
    threshold = re.search(_piping_reference_rc3('rc3:extraction.export_pl377_installation:35:26'), text)
    if threshold is None or candidate['clause_id'] != 'PL-3.7.7':
        raise ValueError('Unexpected PL-3.7.7(b) installation rule')
    rule = {'clause_id': 'PL-3.7.7(b)', 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': text, 'ditch_hoop_stress_operator': '>=', 'ditch_hoop_stress_minimum_percent_of_smys': int(threshold[_piping_reference_rc3('rc3:extraction.export_pl377_installation:44:67')])}
    (folder / 'pl377_ditch_installation_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    rules = []
    for identifier, (number, condition, requirement) in backfill.items():
        candidate = candidates[identifier]
        raw_text = candidate['raw_text']
        if candidate['clause_id'] != 'PL-3.7.7' or requirement not in raw_text:
            raise ValueError(f'Unexpected PL-3.7.7(c) backfill requirement: {identifier}')
        row = {'clause_id': f'PL-3.7.7(c)({number})', 'candidate_id': identifier, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': raw_text, 'applies_if': condition}
        if number == _piping_reference_rc3('rc3:extraction.export_pl377_installation:62:21'):
            options = _piping_reference('extraction.export_pl377_installation:65:22')
            if any((phrase not in raw_text for phrase in options.values())):
                raise ValueError('Unexpected backfill coating protection examples')
            row['protection_examples'] = list(options)
        rules.append(row)
    (folder / 'pl377_backfill_rules.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rules)), encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
