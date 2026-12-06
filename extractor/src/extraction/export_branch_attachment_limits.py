"""Export the reviewed GR-3.4.9 throat sizing rules with line provenance."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from extraction.api import Snapshot

def export(folder):
    lines = Snapshot(folder).clause('GR-3.4.9')['lines']
    cover, = [line for line in lines if _piping_reference('extraction.export_branch_attachment_limits:11:40') in line['search_text']]
    outer, = [line for line in lines if _piping_reference('extraction.export_branch_attachment_limits:12:40') in line['search_text']]
    denominator, = [line for line in lines if line['pdf_page'] == cover['pdf_page'] and line['word_ordinals'] == _piping_reference('extraction.export_branch_attachment_limits:14:49') and (line['search_text'].strip() == 'c b 4')]
    row = {'clause_id': 'GR-3.4.9', 'figure_id': 'GR-3.4.9-2', 'pdf_pages': sorted({cover['pdf_page'], outer['pdf_page']}), 'branch_wall_multiplier': _piping_reference_rc3('rc3:extraction.export_branch_attachment_limits:21:34'), 'cover_throat_caps': _piping_reference('extraction.export_branch_attachment_limits:19:63'), 'pad_wall_multiplier': _piping_reference_rc3('rc3:extraction.export_branch_attachment_limits:22:31'), 'source_lines': {'cover_throat': [cover, denominator], 'outer_pad_throat': [outer]}}
    (folder / 'branch_attachment_limits.jsonl').write_text(json.dumps(row, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
