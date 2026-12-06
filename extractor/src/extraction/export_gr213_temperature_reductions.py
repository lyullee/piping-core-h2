"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
from pathlib import Path
from b3112.gr213_impact import TEMPERATURE_REDUCTION_ROWS

def export(folder):
    path = folder / 'gr213_temperature_reductions.jsonl'
    with path.open('w', encoding='utf-8', newline='\n') as output:
        for row_no, (mm, inch, celsius, fahrenheit) in enumerate(reversed(TEMPERATURE_REDUCTION_ROWS), 1):
            row = {'table_label': 'GR-2.1.3-2', 'clause_id': 'GR-2.1.3', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr213_temperature_reductions:14:82'), 'row_no': row_no, 'thickness_or_width_mm': mm, 'thickness_or_width_in': inch, 'reduction_c': celsius, 'reduction_f': fahrenheit}
            output.write(json.dumps(row) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
