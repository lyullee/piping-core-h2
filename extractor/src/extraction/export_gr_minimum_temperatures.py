"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path
IMPACT_TEST_NOTES = _piping_reference('extraction.export_gr_minimum_temperatures:11:20')
TEMPERATURE_LIMIT = re.compile(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:14:31'))

def reduction_curve(folder):
    uri = (folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        geometry = {(kind, ordinal): json.loads(payload) for kind, ordinal, payload in db.execute("SELECT kind,ordinal,content_json FROM geometry\n                   WHERE pdf_page=38 AND kind IN ('curve','rect','line')")}
    path = geometry['curve', _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:27:29')]['path']
    frame = geometry['rect', _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:28:29')]
    if [command[0] for command in path] != ['m', 'l', 'v', 'c', 'c', 'c']:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:30:25'))
    axes = {'temperature_reduction_c': [{'value': _piping_reference('extraction.export_gr_minimum_temperatures:34:22'), 'x': frame['x0']}, *({'value': value, 'x': geometry['line', ordinal]['x0']} for ordinal, value in enumerate(range(_piping_reference('extraction.export_gr_minimum_temperatures:36:52'), _piping_reference('extraction.export_gr_minimum_temperatures:36:56'), _piping_reference('extraction.export_gr_minimum_temperatures:36:61')), _piping_reference('extraction.export_gr_minimum_temperatures:36:66'))), {'value': _piping_reference('extraction.export_gr_minimum_temperatures:37:22'), 'x': frame['x1']}], 'temperature_reduction_f': [{'value': _piping_reference('extraction.export_gr_minimum_temperatures:40:22'), 'x': frame['x0']}, *({'value': value, 'x': geometry['line', ordinal]['x0']} for ordinal, value in enumerate(range(_piping_reference('extraction.export_gr_minimum_temperatures:42:52'), _piping_reference('extraction.export_gr_minimum_temperatures:42:56'), _piping_reference('extraction.export_gr_minimum_temperatures:42:61')), _piping_reference('extraction.export_gr_minimum_temperatures:42:66'))), {'value': _piping_reference('extraction.export_gr_minimum_temperatures:43:22'), 'x': frame['x1']}], 'stress_ratio': [{'value': _piping_reference('extraction.export_gr_minimum_temperatures:46:22'), 'top': frame['top']}, *({'value': f"{_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:46:26:f0')}{_piping_reference('extraction.export_gr_minimum_temperatures:47:29') - ordinal}", 'top': geometry['line', ordinal]['top']} for ordinal in range(_piping_reference('extraction.export_gr_minimum_temperatures:48:35'), _piping_reference('extraction.export_gr_minimum_temperatures:48:38'))), {'value': _piping_reference('extraction.export_gr_minimum_temperatures:49:22'), 'top': frame['bottom']}]}
    return {'figure_id': 'GR-2.1.2-2', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:52:47'), 'curve_geometry_ordinal': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:52:77'), 'frame_geometry_ordinal': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:53:34'), 'path': path, 'axes': axes}

def export_reduction_curve(folder):
    (folder / 'gr_stress_ratio_curve.jsonl').write_text(json.dumps(reduction_curve(folder), ensure_ascii=False) + '\n', encoding='utf8', newline='\n')

def export_weld_impact_rules(folder, text):
    start = text.index(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:64:23'))
    end = text.index(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:65:21'), start)
    block = text[start:end]
    labels = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:67:30'), block))
    if [m['label'] for m in labels] != _piping_reference('extraction.export_gr_minimum_temperatures:69:39'):
        raise ValueError('Unexpected GR-2.1.2(b)(6) subparagraphs')
    branches = _piping_reference('extraction.export_gr_minimum_temperatures:71:15')
    records = []
    for index, suffix, material, filler_used in branches:
        stop = labels[index + 1].start() if index + 1 < len(labels) else len(block)
        raw = block[labels[index].start():stop].strip()
        carbon = re.search(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:75:27'), raw)
        temperature = re.search(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:76:32'), raw)
        aws = re.findall(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:77:25'), raw)
        if carbon is None or temperature is None or (filler_used and len(aws) != _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:78:81')):
            raise ValueError(f'Unexpected weld impact conditions in {suffix}')
        c, f = (int(value.replace('−', '-')) for value in temperature.groups())
        records.append({'clause_id': 'GR-2.1.2(b)(6)' + suffix, 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:82:64'), 'raw_text': raw, 'material': material, 'filler_used': filler_used, 'carbon_percent': carbon[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:84:37')], 'carbon_operator': '>' if carbon[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:84:74')] == 'exceeding' else '<=', 'minimum_temperature_c': c, 'minimum_temperature_f': f, 'filler_standards': [f'AWS {designation}' for designation in aws]})
    with (folder / 'gr_weld_impact_rules.jsonl').open('w', encoding='utf8', newline='\n') as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')

def extract_temperature_rows(fragment):
    header, = [words for words in fragment['rows'] if [word['text'] for word in words] == ['[Note(5)]', '[Note(1)]', '[Note(2)]', '[Note(2)]', 'CurveD']]
    rows = []
    for words in fragment['rows']:
        tokens = [word['text'] for word in words]
        if len(tokens) != _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:100:26') or not tokens[0][0].isdigit():
            continue
        values = [token.replace('−', '-') for token in tokens]
        for value in values:
            Decimal(value)
        for offset, curve in zip(range(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:105:39'), _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:105:42'), _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:105:46')), 'ABCD', strict=True):
            rows.append({'table_label': fragment['table_label'], 'pdf_page': fragment['pdf_page'], 'curve': curve, 'thickness_mm': values[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:108:55')], 'thickness_in': values[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:108:82')], 'temperature_c': values[offset], 'temperature_f': values[offset + _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:109:82')], 'source_words': words[:_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:110:39')] + words[offset:offset + _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:110:66')], 'figure_id': 'GR-2.1.2-1', 'header_note_references': [{'column': column, 'note_label': word['text'][_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:113:66'):-_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:113:69')], 'source_word': word} for column, word in (('thickness', header[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:114:62')]), ('curve', header[offset // _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:114:94')])) if word['text'].startswith(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:115:47'))]})
    if len(rows) != _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:118:20') or len({(r['curve'], r['thickness_mm']) for r in rows}) != len(rows):
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:119:25'))
    return rows

def export(folder):
    export_reduction_curve(folder)
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        fragments = {row['table_label']: row for line in stream if (row := json.loads(line))['table_label'] in {'GR-2.1.2-1', 'GR-2.1.2-2'}}
    fragment = fragments['GR-2.1.2-2']
    exception_table = fragments['GR-2.1.2-1']
    table_rows = exception_table['rows']
    cell_start, = [i for i, words in enumerate(table_rows) if any((w['text'].startswith(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:132:47')) for w in words))]
    note_start, = [i for i, words in enumerate(table_rows) if any((w['text'].startswith(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:134:47')) for w in words))]
    exceptions = {_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:136:8'): ('A-3(b)', [w for row in table_rows[cell_start:cell_start + _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:136:73')] for w in row if _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:137:41') < w['x0'] < _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:137:57')]), _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:138:8'): ('Note (2)', table_rows[note_start] + table_rows[note_start + _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:138:75')])}
    rows = extract_temperature_rows(fragment)
    with (folder / 'gr_minimum_temperatures.jsonl').open('w', encoding='utf8', newline='\n') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (folder / 'pages.jsonl').open(encoding='utf8') as stream:
        pages = {row['pdf_page']: row for line in stream if (row := json.loads(line))['pdf_page'] in _piping_reference('extraction.export_gr_minimum_temperatures:151:61')}
    export_weld_impact_rules(folder, pages[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:147:43')]['text_stream'])
    text = pages[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:148:17')]['text_stream']
    general, numbered = text.split(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:149:35'), 1)[1].split('\nNOTES:\n', 1)
    notes = []
    for kind, source, labels in (('general', general, 'abc'), ('numbered', numbered, _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:151:85'))):
        matches = list(re.finditer(f"{_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:152:38:f0')}{labels}])\\) ", source))
        if ''.join((m['label'] for m in matches)) != labels:
            raise ValueError(f"Unexpected {kind}{_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:154:48:f2')}")
        for i, match in enumerate(matches):
            end = matches[i + 1].start() if i + 1 < len(matches) else len(source)
            note = {'figure_id': 'GR-2.1.2-1', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:158:55'), 'kind': kind, 'note_label': match['label'], 'raw_text': source[match.start():end].strip().removesuffix('\n20')}
            if kind == 'numbered' and match['label'] in IMPACT_TEST_NOTES:
                scope, exception = IMPACT_TEST_NOTES[match['label']]
                limit = TEMPERATURE_LIMIT.search(note['raw_text'])
                if limit is None or exception not in note['raw_text']:
                    raise ValueError(f"Unexpected impact testing note {match['label']}")
                celsius, fahrenheit = (int(value.replace('−', '-')) for value in limit.groups())
                note['impact_test_trigger'] = {'scope': scope, 'comparison': 'below', 'temperature_c': celsius, 'temperature_f': fahrenheit, 'exception_reference': exception}
                item, words = exceptions[match['label']]
                note['impact_test_trigger']['exception_source'] = {'table_label': exception_table['table_label'], 'item': item, 'pdf_page': exception_table['pdf_page'], 'source_words': words}
                if match['label'] == _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:178:37'):
                    printed = ''.join((word['text'] for word in words))
                    bounds = re.search(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:181:24'), printed)
                    if bounds is None or 'doesnotexceed0.3timesS' not in printed:
                        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:185:41'))
                    upper_c, upper_f, lower_c, lower_f = (int(value.replace('−', '-')) for value in bounds.groups())
                    note['impact_test_trigger']['exception_source']['conditions'] = {'temperature_c': {'minimum_inclusive': lower_c, 'maximum_exclusive': upper_c}, 'temperature_f': {'minimum_inclusive': lower_f, 'maximum_exclusive': upper_f}, 'stress_comparison': _piping_reference('extraction.export_gr_minimum_temperatures:197:45')}
            notes.append(note)
    with (folder / 'gr_minimum_temperature_notes.jsonl').open('w', encoding='utf8', newline='\n') as stream:
        for note in notes:
            stream.write(json.dumps(note, ensure_ascii=False) + '\n')
    stress_notes = pages[_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:198:25')]['text_stream'].split(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:198:50'), 1)[1]
    entries = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:199:31'), stress_notes))
    if [entry['label'] for entry in entries] != list('a123b'):
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:201:25'))
    with (folder / 'gr_stress_ratio_notes.jsonl').open('w', encoding='utf8', newline='\n') as stream:
        for i, entry in enumerate(entries):
            end = entries[i + 1].start() if i + 1 < len(entries) else len(stress_notes)
            label = entry['label']
            stream.write(json.dumps({'figure_id': 'GR-2.1.2-2', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_minimum_temperatures:207:55'), 'note_label': f'a({label})' if label.isdigit() else label, 'raw_text': stress_notes[entry.start():end].strip().removesuffix('\n22')}, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
