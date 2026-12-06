"""Export the positioned dimensions printed in Figure GR-3.4.7-3."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from extraction.api import Snapshot

def export(folder):
    snapshot = Snapshot(folder)
    label = 'GR-3.4.7-3'
    page = snapshot.figure(label)['pdf_page']
    words = {word['ordinal']: word for word in snapshot.page_geometry(page, kind='word')}
    anchors = _piping_reference('extraction.export_socket_weld_limits:14:14')
    if any((words[ordinal]['payload']['text'] != token for ordinal, token in anchors.items())):
        raise ValueError(f'Socket weld source changed on PDF page {page}')
    record = {'clause_id': 'GR-3.4.7', 'figure_id': label, 'pdf_page': page, 'wall_multiplier': _piping_reference_rc3('rc3:extraction.export_socket_weld_limits:21:27'), 'weld_dimension_floor': _piping_reference('extraction.export_socket_weld_limits:21:32'), 'approximate_preweld_gap': _piping_reference('extraction.export_socket_weld_limits:22:35'), 'source_words': [words[ordinal] for ordinal in sorted(anchors)]}
    (folder / 'socket_weld_limits.jsonl').write_text(json.dumps(record, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
    flange_label = 'GR-3.4.7-2'
    flange_page = snapshot.figure(flange_label)['pdf_page']
    flange_words = {word['ordinal']: word for word in snapshot.page_geometry(flange_page, kind='word')}
    anchors = _piping_reference('extraction.export_socket_weld_limits:30:14')
    if any((flange_words[ordinal]['payload']['text'] != token for ordinal, token in anchors.items())):
        raise ValueError(f'Slip-on flange source changed on PDF page {flange_page}')
    record = {'clause_id': 'GR-3.4.7', 'figure_id': flange_label, 'pdf_page': flange_page, 'front_or_face_dimension_cap': _piping_reference('extraction.export_socket_weld_limits:40:39'), 'recommended_toe_distance': _piping_reference('extraction.export_socket_weld_limits:41:36'), 'source_words': [flange_words[ordinal] for ordinal in sorted(anchors)]}
    (folder / 'slip_on_flange_limits.jsonl').write_text(json.dumps(record, ensure_ascii=False) + '\n', encoding='utf8', newline='\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
