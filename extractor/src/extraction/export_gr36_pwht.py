"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
from .export_gr35_preheat import criterion
TABLE = 'GR-3.6.1-1'
GROUPS = _piping_reference('extraction.export_gr36_pwht:9:9')
COMPOSITIONS = {'≤3%Crand≤0.15%C': 'at_or_below_both_limits', '>3%Cror>0.15%C': 'above_either_limit'}

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == TABLE)
    rows = table['rows']
    notes_index, = [i for i, row in enumerate(rows) if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_gr36_pwht:19:73')]
    exemption_index, = [i for i, row in enumerate(rows) if row[0]['text'] == _piping_reference_rc3('rc3:extraction.export_gr36_pwht:20:77')]
    exemption_words = rows[exemption_index] + rows[exemption_index + 1]
    exemption_text = ''.join((word['text'] for word in exemption_words))
    if _piping_reference_rc3('rc3:extraction.export_gr36_pwht:23:7') not in exemption_text:
        raise ValueError(f'{TABLE}: unexpected Part PL exemption text')
    exemption = {'part': 'PL', 'material_group': _piping_reference_rc3('rc3:extraction.export_gr36_pwht:25:49'), 'maximum_thickness_mm': _piping_reference_rc3('rc3:extraction.export_gr36_pwht:25:78'), 'maximum_thickness_in': _piping_reference_rc3('rc3:extraction.export_gr36_pwht:26:41'), 'source_words': exemption_words}
    records = []
    for i, words in enumerate(rows[:notes_index]):
        if words[0]['text'] in GROUPS and len(words) > 1:
            group_words = words[:_piping_reference_rc3('rc3:extraction.export_gr36_pwht:30:33')]
        if len(words) < _piping_reference_rc3('rc3:extraction.export_gr36_pwht:31:24') or words[-1]['text'] not in {'...', _piping_reference_rc3('rc3:extraction.export_gr36_pwht:31:62')}:
            continue
        mm, inch, mpa, ksi, celsius, fahrenheit, min_per_mm, hr_per_in, min_hr = words[-_piping_reference_rc3('rc3:extraction.export_gr36_pwht:33:88'):]
        inch_text = inch['text']
        thickness_words = [inch]
        if inch_text.endswith('⁄'):
            denominator, = [word for word in rows[i + 1] if word['text'] in _piping_reference('extraction.export_gr36_pwht:35:76') and inch['x0'] < word['x0'] <= inch['x1'] + _piping_reference_rc3('rc3:extraction.export_gr36_pwht:38:72') and (0 < word['top'] - inch['top'] < _piping_reference_rc3('rc3:extraction.export_gr36_pwht:39:64'))]
            thickness_words.append(denominator)
            inch_text = inch_text.replace('⁄', '/') + denominator['text']
        temperatures = [w['text'].replace(',', '') for w in (celsius, fahrenheit)]
        holding = [w['text'] for w in (min_per_mm, hr_per_in, min_hr)]
        has_cycle = temperatures != ['None', 'None']
        composition = next((w['text'] for w in words[:-_piping_reference_rc3('rc3:extraction.export_gr36_pwht:45:55')] if _piping_reference_rc3('rc3:extraction.export_gr36_pwht:45:61') in w['text']), None)
        records.append({'table_label': TABLE, 'pdf_page': table['pdf_page'], 'material_groups': GROUPS[group_words[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:48:50')]['text']], 'group_words': group_words, 'composition_source': composition, 'composition_criteria': {'mode': COMPOSITIONS[composition], 'chromium_percent_limit': _piping_reference_rc3('rc3:extraction.export_gr36_pwht:50:99'), 'carbon_percent_limit': _piping_reference_rc3('rc3:extraction.export_gr36_pwht:51:62')} if composition else None, 'part_pl_exemption': exemption if group_words[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:52:58')]['text'] == _piping_reference_rc3('rc3:extraction.export_gr36_pwht:52:72') else None, 'criteria': {'SI': {'thickness': criterion(mm['text']), 'tensile_strength': criterion(mpa['text'])}, 'US': {'thickness': criterion(inch_text), 'tensile_strength': criterion(ksi['text'])}}, 'temperature_range_c': [int(n) for n in temperatures[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:55:65')].split('–')] if has_cycle else None, 'temperature_range_f': [int(n) for n in temperatures[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:56:65')].split('–')] if has_cycle else None, 'hold_min_per_mm': holding[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:57:39')] if has_cycle else None, 'hold_hr_per_in': holding[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:58:38')] if has_cycle else None, 'minimum_hold_hr': holding[_piping_reference_rc3('rc3:extraction.export_gr36_pwht:59:39')] if has_cycle else None, 'source_words': words, 'thickness_in_words': thickness_words, 'note_rows': rows[notes_index:]})
    if len(records) != _piping_reference_rc3('rc3:extraction.export_gr36_pwht:62:23'):
        raise ValueError(f'{TABLE}: expected 12 treatment rows, got {len(records)}')
    return records
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    records = extracted_rows(folder)
    (folder / 'gr36_pwht_requirements.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8', newline='\n')
