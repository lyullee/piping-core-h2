"""Extract wall limits and positioned evidence from Figure GR-3.4.5-1."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
import re
from pathlib import Path
from extraction.api import Snapshot

def export(folder):
    snapshot = Snapshot(folder)
    label = 'GR-3.4.5-1'
    page = snapshot.figure(label)['pdf_page']
    lines = [line for line in snapshot.clause('GR-3.4.5')['lines'] if line['pdf_page'] == page]
    order_rows = {}
    for basis in ('minimum', 'nominal'):
        line, = [line for line in lines if f"{_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:17:45:f0')}{basis}{_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:17:66:f2')}" in line['search_text']]
        match = re.search(_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:18:26'), line['search_text'])
        if match is None:
            raise ValueError(f'Cannot read {basis} order limits')
        order_rows[basis] = (match.groups(), line)
    (mm, inches, minimum_factor), minimum_line = order_rows['minimum']
    (nominal_mm, nominal_inches, nominal_factor), nominal_line = order_rows['nominal']
    if (mm, inches) != (nominal_mm, nominal_inches):
        raise ValueError('The two order bases use different wall additions')
    schedule, = [line for line in lines if _piping_reference_rc3('rc3:extraction.export_weld_end_envelope:26:43') in line['search_text']]
    factor = re.search(_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:27:23'), schedule['search_text'])[1]
    start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:28:85'))))
    end = next((i for i in range(start + 1, len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_weld_end_envelope:29:93'))))
    source_lines = lines[start:end]
    assert all((line in source_lines for line in (minimum_line, nominal_line, schedule)))
    record = {'clause_id': 'GR-3.4.5', 'figure_id': label, 'pdf_page': page, 'wall_additions': {'mm': mm, 'in': inches}, 'order_multipliers': {'minimum': minimum_factor, 'nominal': nominal_factor}, 'schedule_minimum_multiplier': factor, 'source_lines': source_lines}
    (folder / 'weld_end_envelope.jsonl').write_text(json.dumps(record, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
