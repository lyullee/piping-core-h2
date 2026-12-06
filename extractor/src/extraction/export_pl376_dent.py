"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    candidate_id = 'd8c450de521bad2d32476a5c'
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidate, = (row for row in map(json.loads, source) if row['id'] == candidate_id)
    text = candidate['raw_text']
    compact = re.sub(_piping_reference_rc3('rc3:extraction.export_pl376_dent:15:21'), '', text)
    limits = re.search(_piping_reference_rc3('rc3:extraction.export_pl376_dent:17:8'), compact)
    if limits is None or candidate['clause_id'] != 'PL-3.7.6':
        raise ValueError('Unexpected PL-3.7.6(c)(3) dent limits')
    numerator, nps, diameter_percent, denominator, stress_percent = map(int, limits.groups())
    rule = {'clause_id': 'PL-3.7.6(c)(3)', 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': text, 'hoop_stress_minimum_percent_of_smys': stress_percent, 'fixed_limit_maximum_nps': nps, 'fixed_maximum_depth_in': f'{numerator}/{denominator}', 'larger_pipe_maximum_depth_percent_of_nominal_diameter': diameter_percent}
    (folder / 'pl376_dent_rules.jsonl').write_text(json.dumps(rule, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    inspection_ids = _piping_reference('extraction.export_pl376_dent:35:21')
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in inspection_ids}
    inspection = []
    for identifier, suffix in inspection_ids.items():
        candidate = candidates[identifier]
        row = {'clause_id': 'PL-3.7.6' + suffix, 'candidate_id': identifier, 'raw_text': candidate['raw_text'], 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']})}
        if suffix in ('', '(d)(2)'):
            trigger = re.search(_piping_reference_rc3('rc3:extraction.export_pl376_dent:49:32'), row['raw_text'])
            if trigger is None:
                raise ValueError(f'Missing inspection stress trigger in {identifier}')
            row['hoop_stress_minimum_percent_of_smys'] = int(trigger[1])
        inspection.append(row)
    (folder / 'pl376_surface_inspection_rules.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in inspection)), encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
