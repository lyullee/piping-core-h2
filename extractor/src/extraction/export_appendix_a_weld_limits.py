"""Export A-3.5 numeric weld limits with positioned paragraph evidence."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
from b3112.app_a_design_guidance import AUTOGENOUS_WELD_LIMITS
FINDING_FIELDS = _piping_reference('extraction.export_appendix_a_weld_limits:9:17')

def export(folder):
    with (folder / 'supplement_spans.jsonl').open(encoding='utf-8-sig') as source:
        appendix = next((row for row in map(json.loads, source) if row['section'] == 'A'))
    paragraphs = {}
    for line in appendix['lines']:
        if line['clause_label'] != 'A-3.5' or line['pdf_page'] != _piping_reference_rc3('rc3:extraction.export_appendix_a_weld_limits:19:66'):
            continue
        heading = re.match(_piping_reference_rc3('rc3:extraction.export_appendix_a_weld_limits:21:27'), line['search_text'])
        if heading:
            paragraph = paragraphs.setdefault(heading[1], [])
        paragraph.append(line)
    rows = []
    for category, (item, comparison, value, unit) in AUTOGENOUS_WELD_LIMITS.items():
        lines = paragraphs[item]
        token = value + (' in.' if unit == 'in' else '%')
        if not any((token in line['search_text'] for line in lines)):
            raise ValueError(f'A-3.5({item}): missing printed limit {token}')
        rows.append({'category': category, 'clause_id': f'A-3.5({item})', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_appendix_a_weld_limits:31:86'), 'comparison': comparison, 'value': value, 'unit': unit, 'source_lines': lines, 'finding_field': FINDING_FIELDS[category]})
    rows.append({'category': 'remaining_wall', 'clause_id': 'A-3.5(c)', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_appendix_a_weld_limits:35:75'), 'comparison': '>=', 'value': None, 'unit': 'in', 'reference_input': 'design_minimum_wall_in', 'source_lines': paragraphs['c'], 'finding_field': 'remaining_wall_at_least_design_minimum'})
    with (folder / 'appendix_a_weld_limits.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
