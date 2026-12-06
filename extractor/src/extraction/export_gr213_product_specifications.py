"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
from pathlib import Path
from b3112.gr213_impact import PRODUCT_SPECIFICATIONS

def export(folder):
    with (folder / 'gr213_product_specifications.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for ordinal, (product_form, designation) in enumerate(PRODUCT_SPECIFICATIONS.items(), 1):
            row = {'clause_id': 'GR-2.1.3', 'item': '(b)', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr213_product_specifications:13:68'), 'row_no': ordinal, 'product_form': product_form, 'organization': 'ASTM', 'designation': designation}
            output.write(json.dumps(row) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
