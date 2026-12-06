"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
MATERIALS = _piping_reference('extraction.export_appendix_a_materials:7:12')

def material_rows(table):
    entries = []
    classifications = {'Acceptable': 'acceptable', 'Notacceptable': 'not_acceptable'}
    for row in table['rows']:
        if not _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:16:15') <= row[0]['top'] < _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:16:38'):
            continue
        cells = [[], [], [], []]
        for word in row:
            x = word['x0']
            cells[0 if x < _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:21:27') else 1 if x < _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:21:45') else _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:21:54') if x < _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:21:63') else _piping_reference_rc3('rc3:extraction.export_appendix_a_materials:21:72')].append(word)
        if cells[1] and cells[_piping_reference_rc3('rc3:extraction.export_appendix_a_materials:22:30')]:
            entries.append(cells)
        elif entries and (not cells[1]) and (not cells[_piping_reference_rc3('rc3:extraction.export_appendix_a_materials:24:52')]):
            for column, words in zip(entries[-1], cells, strict=True):
                column.extend(words)
        else:
            raise ValueError('Unexpected A-2-1 table row')
    for material, (name, gas, liquid, notes) in zip(MATERIALS, entries, strict=True):
        yield {'table_label': 'A-2-1', 'pdf_page': table['pdf_page'], 'category': material, 'gas': classifications[''.join((word['text'] for word in gas))], 'liquid': classifications[''.join((word['text'] for word in liquid))], 'source_cells': dict(material=name, gas=gas, liquid=liquid, notes=notes)}

def export(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table, = (row for row in map(json.loads, source) if row['table_label'] == 'A-2-1')
    with (folder / 'appendix_a_materials.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in material_rows(table):
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
