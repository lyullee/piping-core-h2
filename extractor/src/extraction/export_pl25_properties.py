"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
TABLES = _piping_reference('extraction.export_pl25_properties:7:9')

def extracted_rows(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        tables = {r['table_label']: r for r in map(json.loads, source) if r['table_label'] in TABLES}
    records = []
    for label, (unit, property_heading, unit_heading, count) in TABLES.items():
        table = tables[label]
        rows = table['rows']
        heading, = [r for r in rows if [w['text'] for w in r] == [property_heading]]
        units, = [r for r in rows if [w['text'] for w in r] == ['Temperature,°F', unit_heading]]
        entries = []
        for words in rows:
            if len(words) != _piping_reference_rc3('rc3:extraction.export_pl25_properties:23:29'):
                continue
            temperature, value = (w['text'] for w in words)
            if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl25_properties:26:32'), temperature):
                continue
            if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl25_properties:28:32'), value):
                raise ValueError(f'{label}: invalid property at {temperature}°F: {value!r}')
            entries.append({'table_label': label, 'pdf_page': table['pdf_page'], 'temperature_f': int(temperature.replace('−', '-')), 'value': value, 'unit': unit, 'source_words': words, 'heading_rows': [heading, units]})
        temperatures = [r['temperature_f'] for r in entries]
        if len(entries) != count or temperatures != sorted(set(temperatures)):
            raise ValueError(f'{label}: expected {count} ascending, distinct temperature rows')
        records.extend(entries)
    return records
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    rows = extracted_rows(folder)
    (folder / 'pl25_steel_properties.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8', newline='\n')
