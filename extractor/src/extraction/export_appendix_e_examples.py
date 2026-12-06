"""Export the worked-example index for Appendix E."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
from pathlib import Path

def export(folder):
    with (folder / 'appendix_review_index.jsonl').open(encoding='utf-8-sig') as source:
        clauses = {row['clause_id']: row for row in map(json.loads, source) if row['section'] == 'E'}
    rows = []
    for example in range(1, _piping_reference_rc3('rc3:extraction.export_appendix_e_examples:11:28')):
        clause = clauses[f'E-{example + 1}']
        rows.append({'example': example, 'clause_id': clause['clause_id'], 'pdf_page': clause['pdf_page'], 'pdf_pages': clause['pdf_pages'], 'figure_labels': ['E-2-1'] if example != _piping_reference_rc3('rc3:extraction.export_appendix_e_examples:18:53') else [], 'python_module': 'b3112.app_e_branch_examples', 'entry_point': f'replay_example_{example}', 'wrapper': f'replay_appendix_e_example_{example}'})
    with (folder / 'appendix_e_examples.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
