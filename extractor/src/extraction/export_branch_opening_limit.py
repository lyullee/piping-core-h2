"""Export the verified contour-deviation formula from Figure GR-3.4.3-9."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from extraction.api import Snapshot

def export(folder):
    snapshot = Snapshot(folder)
    figure_id = 'GR-3.4.3-9'
    page = snapshot.figure(figure_id)['pdf_page']
    words = {row['ordinal']: row for row in snapshot.page_geometry(page, kind='word')}
    tokens = _piping_reference('extraction.export_branch_opening_limit:14:13')
    if any((words[ordinal]['payload']['text'] != expected for ordinal, expected in tokens.items())):
        raise ValueError(f'Formula source changed: {figure_id}, PDF {page}')
    row = {'clause_id': 'GR-3.4.3', 'figure_id': figure_id, 'pdf_page': page, 'expression': 'min(cap, wall_multiplier * branch_wall)', 'caps': _piping_reference('extraction.export_branch_opening_limit:20:16'), 'wall_multiplier': _piping_reference_rc3('rc3:extraction.export_branch_opening_limit:22:102'), 'source_words': [words[ordinal] for ordinal in tokens]}
    (folder / 'branch_opening_limit.jsonl').write_text(json.dumps(row, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
