"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from b3112.gr213_impact import A5_LOWER_THICKNESS_MULTIPLIER, A5_UPPER_OFFSET
ROWS = (_piping_reference('extraction.export_gr213_test_requirements:10:4'), ('B-1', 'material', 'B', 'test_count', {'basis': 'product_specification', 'notes': [_piping_reference('extraction.export_gr213_test_requirements:11:88')]}), _piping_reference('extraction.export_gr213_test_requirements:12:4'), ('A-3', 'material', 'A', 'testing_party', {'parties': ['manufacturer']}), ('B-3', 'material', 'B', 'testing_party', {'parties': ['fabricator', 'erector']}), _piping_reference('extraction.export_gr213_test_requirements:15:4'), ('A-5(a)', 'weld', 'A', 'thickness_range', {'pieces': _piping_reference('extraction.export_gr213_test_requirements:20:18'), 'lower_thickness_multiplier': A5_LOWER_THICKNESS_MULTIPLIER, 'upper_offset_mm': A5_UPPER_OFFSET['metric'], 'upper_offset_in': A5_UPPER_OFFSET['customary'], 'notes': [_piping_reference('extraction.export_gr213_test_requirements:22:18')]}), _piping_reference('extraction.export_gr213_test_requirements:24:4'), _piping_reference('extraction.export_gr213_test_requirements:29:4'), _piping_reference('extraction.export_gr213_test_requirements:31:4'), _piping_reference('extraction.export_gr213_test_requirements:35:4'), _piping_reference('extraction.export_gr213_test_requirements:37:4'), _piping_reference('extraction.export_gr213_test_requirements:39:4'), _piping_reference('extraction.export_gr213_test_requirements:40:4'), ('Note (2)', 'note', None, 'haz_substitution', {'haz_test_may_replace_base_metal_test_when_welded': True}), _piping_reference('extraction.export_gr213_test_requirements:43:4'), _piping_reference('extraction.export_gr213_test_requirements:45:4'))

def export(folder):
    with (folder / 'gr213_test_requirements.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for item, scope, column, subject, rule in ROWS:
            row = {'clause_id': 'GR-2.1.3', 'table_label': 'GR-2.1.3-1', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr213_test_requirements:39:85'), 'item': item, 'scope': scope, 'column': column, 'subject': subject, 'rule': rule}
            output.write(json.dumps(row) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
