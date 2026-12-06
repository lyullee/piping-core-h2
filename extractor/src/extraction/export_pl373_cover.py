"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path

def export(folder):
    criteria = _piping_reference('extraction.export_pl373_cover:9:15')
    casing_id = 'b3e0d8415e27b937954e2b57'
    with (folder / 'requirement_rule_links.jsonl').open(encoding='utf8') as source:
        crossing_findings = {row['id']: row['result_fields'] for row in map(json.loads, source) if row['clause_id'] == 'PL-3.7.3' and row['entry_point'] == 'review_crossing_protection' and (row['result_group'] == 'findings')}
    if len(crossing_findings) != _piping_reference_rc3('rc3:extraction.export_pl373_cover:19:33'):
        raise ValueError('Expected six PL-3.7.3(d) requirements linked to findings')
    with (folder / 'requirement_candidates.jsonl').open(encoding='utf8') as source:
        candidates = {row['id']: row for row in map(json.loads, source) if row['id'] in criteria or row['id'] == casing_id or row['id'] in crossing_findings}
    records = []
    for candidate_id, (suffix, fields) in criteria.items():
        candidate = candidates[candidate_id]
        raw_text = candidate['raw_text']
        values = re.findall(_piping_reference_rc3('rc3:extraction.export_pl373_cover:28:28'), raw_text)
        if len(values) != len(fields) or candidate['clause_id'] != 'PL-3.7.3':
            raise ValueError(f'Unexpected cover or clearance requirement: {candidate_id}')
        records.append({'clause_id': 'PL-3.7.3' + suffix, 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': raw_text, **dict(zip(fields, map(int, values), strict=True))})
    with (folder / 'pl373_cover_clearance_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for record in records:
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
    casing = candidates[casing_id]
    text = ' '.join(casing['raw_text'].split())
    requirements = _piping_reference('extraction.export_pl373_cover:48:19')
    table = re.search(_piping_reference_rc3('rc3:extraction.export_pl373_cover:44:22'), text)
    if table is None or any((phrase not in text for phrase in requirements.values())):
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_pl373_cover:46:25'))
    record = {'clause_id': 'PL-3.7.3(c)', 'candidate_id': casing_id, 'pdf_pages': sorted({source['pdf_page'] for source in casing['sources']}), 'raw_text': casing['raw_text'], 'railroad_and_highway_crossing_table': table[_piping_reference_rc3('rc3:extraction.export_pl373_cover:50:85')], 'required_findings': list(requirements)[:_piping_reference_rc3('rc3:extraction.export_pl373_cover:51:49')], 'recommended_findings': list(requirements)[_piping_reference_rc3('rc3:extraction.export_pl373_cover:52:51'):], 'applicability_conditions': _piping_reference('extraction.export_pl373_cover:64:36')}
    with (folder / 'pl373_casing_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        output.write(json.dumps(record, ensure_ascii=False) + '\n')
    with (folder / 'pl373_crossing_protection_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for candidate_id, finding_fields in crossing_findings.items():
            candidate = candidates[candidate_id]
            record = {'clause_id': 'PL-3.7.3(d)', 'candidate_id': candidate_id, 'pdf_pages': sorted({source['pdf_page'] for source in candidate['sources']}), 'raw_text': candidate['raw_text'], 'finding_fields': finding_fields}
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
