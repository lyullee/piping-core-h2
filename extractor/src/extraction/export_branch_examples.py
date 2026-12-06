"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
EXAMPLES = _piping_reference('extraction.export_branch_examples:7:11')

def export(folder):
    with (folder / 'supplement_spans.jsonl').open(encoding='utf-8-sig') as stream:
        lines = next((row['lines'] for row in map(json.loads, stream) if row['section'] == 'F'))
    entries = []
    for example, steps in EXAMPLES.items():
        for step, (start, end, values) in steps.items():
            source = lines[start:end]
            clause, = {line['clause_label'] for line in source}
            if clause != example and (not clause.startswith(example + '.')):
                raise ValueError(f'{example}: incorrect source clause for {step}')
            entries.append({'example': example, 'step': step, 'clause_id': clause, 'pdf_page': source[_piping_reference_rc3('rc3:extraction.export_branch_examples:23:47')]['pdf_page'], 'status': 'transcribed', 'values': values, 'source_lines': [{k: line[k] for k in ('pdf_page', 'bbox', 'word_ordinals', 'search_text')} for line in source]})
    with (folder / 'branch_examples.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for entry in entries:
            output.write(json.dumps(entry, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
