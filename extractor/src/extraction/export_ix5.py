"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
EXPECTED = _piping_reference('extraction.export_ix5:8:11')
STRENGTH_BOUNDS = _piping_reference('extraction.export_ix5:29:18')

def source(word):
    return {'word_ordinal': word['ordinal'], 'bbox': [word[key] for key in ('x0', 'top', 'x1', 'bottom')]}

def extract(fragment):
    label = fragment['table_label']
    rows = fragment['rows']
    texts = [[word['text'] for word in row] for row in rows]
    header, expected_rows = EXPECTED[label]
    axis_index = next((i for i, row in enumerate(texts) if row[:_piping_reference_rc3('rc3:extraction.export_ix5:25:63')] == ['Tensile', 'Yield']))
    if texts[axis_index][_piping_reference_rc3('rc3:extraction.export_ix5:26:25'):] != header.split():
        raise ValueError(f'{label} pressure axis changed: {texts[axis_index]}')
    axis = rows[axis_index][_piping_reference_rc3('rc3:extraction.export_ix5:28:28'):]
    result_rows = []
    for i, (expected, bounds) in enumerate(zip(expected_rows, STRENGTH_BOUNDS[label], strict=True)):
        start, end, yield_end = bounds
        words = rows[axis_index + i + 1]
        strength_text = f'{end}andunder' if start is None else f'Over{start}through{end}'
        if texts[axis_index + i + 1] != [strength_text, f'≤{yield_end}', *expected.split()]:
            raise ValueError(f'{label} data row {i + 1} changed')
        result_rows.append({'tensile_ksi': {'lower_exclusive': start, 'upper_inclusive': end, 'source': source(words[_piping_reference_rc3('rc3:extraction.export_ix5:37:101')])}, 'yield_ksi': {'upper_inclusive': yield_end, 'source': source(words[_piping_reference_rc3('rc3:extraction.export_ix5:38:79')])}, 'factors': [{'value': word['text'], 'source': source(word)} for word in words[_piping_reference_rc3('rc3:extraction.export_ix5:39:90'):]]})
    note_rows = rows[axis_index + len(result_rows) + 1:]
    notes = {}
    for row in note_rows:
        raw = ' '.join((word['text'] for word in row))
        match = re.match(_piping_reference_rc3('rc3:extraction.export_ix5:45:25'), raw)
        if match:
            notes[match[1]] = []
        if notes:
            notes[next(reversed(notes))].append({'text': raw, 'word_ordinals': [word['ordinal'] for word in row]})
    if set(notes) != {'a', 'b', 'c', 'd'}:
        raise ValueError(f'{label} requires four general notes')
    temperature_note = ''.join((row['text'].replace(' ', '') for row in notes['a']))
    ceiling = re.search(_piping_reference_rc3('rc3:extraction.export_ix5:56:24'), temperature_note)
    if ceiling is None:
        raise ValueError(f'{label} temperature guidance changed')
    coverage_note = ''.join((row['text'].replace(' ', '') for row in notes['d']))
    if re.search(_piping_reference_rc3('rc3:extraction.export_ix5:60:18'), temperature_note) is None or 'TableIX-1B' not in temperature_note or 'TableIX-1A' not in coverage_note:
        raise ValueError(f'{label} fallback references changed')
    return {'table_label': label, 'pdf_page': fragment['pdf_page'], 'printed_page': _piping_reference_rc3('rc3:extraction.export_ix5:65:80'), 'factor_symbol': 'Hf' if label == 'IX-5A' else 'Mf', 'source_region': fragment['bbox'], 'numeric_review': 'visually_cross_checked', 'pressure_axis_psig': [{'relation': 'le' if word['text'].startswith('≤') else 'eq', 'value': word['text'].removeprefix('≤').replace(',', ''), 'source': source(word)} for word in axis], 'strength_rows': result_rows, 'general_notes_raw': notes, 'application_guidance': {'temperature_basis': 'material_hydrogen_embrittlement_range', 'recommended_upper_temperature_c': int(ceiling[_piping_reference_rc3('rc3:extraction.export_ix5:76:59')]), 'recommended_upper_temperature_f': int(ceiling[_piping_reference_rc3('rc3:extraction.export_ix5:77:59')]), 'temperature_note': 'a', 'pressure_interpolation_note': 'c', 'outside_temperature_range_tables': {'IP': 'IX-1A', 'PL': 'IX-1B'}, 'uncovered_material_table': 'IX-1A', 'uncovered_material_note': 'd'}}

def export(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        fragments = [json.loads(line) for line in stream]
    results = [extract(f) for f in fragments if f['table_label'] in EXPECTED]
    if [result['table_label'] for result in results] != list(EXPECTED):
        raise ValueError('Expected one fragment per IX-5 table')
    (folder / 'ix5_factors.json').write_text(json.dumps(results, ensure_ascii=False, indent=_piping_reference_rc3('rc3:extraction.export_ix5:94:55')) + '\n', encoding='utf8')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
