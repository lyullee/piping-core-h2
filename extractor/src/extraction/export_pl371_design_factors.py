"""Extract the printed F and T values and their source words."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
FACILITIES = _piping_reference('extraction.export_pl371_design_factors:8:13')
CROSSING_GROUPS = {'Crossingsofroads,railroadswithoutcasing:': 'uncased', 'Crossingsofroads,railroadswithcasing:': 'cased', 'Parallelencroachmentofpipelinesandmainsonroadsandrailroads:': 'parallel'}
ROAD_TYPES = _piping_reference('extraction.export_pl371_design_factors:20:13')

def facility_rows(fragment, option):
    heading, = [row for row in fragment['rows'] if ''.join((w['text'] for w in row)).endswith(f"{_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:20:94:f0')}{option})")]
    class_headers, = [row for row in fragment['rows'] if [w['text'] for w in row] == _piping_reference('extraction.export_pl371_design_factors:29:85')]
    class_one, = [row for row in fragment['rows'] if [w['text'] for w in row] == ['1,']]
    group = None
    group_words = []
    for words in fragment['rows']:
        label = ''.join((word['text'] for word in words))
        if label in CROSSING_GROUPS:
            group = CROSSING_GROUPS[label]
            group_words = words
            continue
        factors = [word['text'] for word in words[-_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:31:51'):]]
        if len(factors) != _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:32:27') or not all((re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:32:53'), f) for f in factors)):
            continue
        label = ''.join((word['text'] for word in words[:-_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:34:57')]))
        extra = {}
        if label in ROAD_TYPES and group:
            facility = f'{group}_{ROAD_TYPES[label]}'
            extra['group_source_words'] = group_words
        elif label.startswith(_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:39:30')):
            facility = 'people_concentration'
            printed_classes = label.split('LocationClass', 1)[1].split('(see', 1)[0]
            extra['printed_concentration_classes'] = [int(n) for n in re.findall(_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:42:81'), printed_classes)]
        else:
            facility = FACILITIES[label]
        yield {'table_label': fragment['table_label'], 'pdf_page': fragment['pdf_page'], 'option': option, 'facility': facility, 'class_factors': factors, 'source_words': words, 'option_heading_words': heading, 'factor_cells': [{'location_class': i, 'division': _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:50:50') if i == _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:50:60') else None, 'factor': word['text'], 'source_word': word, 'class_heading_words': class_one + [header] if i == _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:52:69') else [header]} for i, (header, word) in enumerate(zip(class_headers[_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:53:69'):], words[-_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:53:81'):]), _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:53:87'))], **extra}

def extracted_factors(folder):
    options = {'PL-3.7.1-1': 'A', 'PL-3.7.1-2': 'B', 'PL-3.7.1-3': None}
    rows = {label: [] for label in options}
    facilities = {'PL-3.7.1-5': [], 'PL-3.7.1-6': []}
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            fragment = json.loads(line)
            label = fragment['table_label']
            if label in facilities:
                facilities[label].extend(facility_rows(fragment, 'A' if label.endswith(_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:67:87')) else 'B'))
                continue
            if label not in options:
                continue
            option = options[label]
            context = {}
            if option:
                heading, = [words for words in fragment['rows'] if ''.join((word['text'] for word in words)) == f'(UsedWithOption{option})']
                context['option_heading_words'] = heading
            else:
                note_start, = [i for i, words in enumerate(fragment['rows']) if words[0]['text'] == _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:79:54')]
                note_rows = fragment['rows'][note_start:]
                if ''.join((word['text'] for row in note_rows for word in row)) != 'GENERALNOTE:Forintermediatetemperatures,interpolateforderatingfactor.':
                    raise ValueError(f'{label}: unexpected interpolation note')
                context['interpolation_note_rows'] = note_rows
            pattern = 'LocationClass([1-4])(?:,Division(\\d+))?' if option else '(\\d+)(orless)?'
            for words in fragment['rows']:
                if len(words) != _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:88:33'):
                    continue
                match = re.fullmatch(pattern, words[0]['text'])
                factor = words[1]['text']
                if match is None or not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_pl371_design_factors:92:53'), factor):
                    continue
                number, qualifier = match.groups()
                axes = {'option': option, 'location_class': int(number), 'division': int(qualifier) if qualifier else None} if option else {'temperature_f': int(number), 'or_less': bool(qualifier)}
                rows[label].append({'table_label': label, 'pdf_page': fragment['pdf_page'], **axes, 'factor': factor, 'source_words': words, **context})
    if [len(group) for group in rows.values()] != _piping_reference('extraction.export_pl371_design_factors:110:50'):
        raise ValueError('Unexpected row counts in Tables PL-3.7.1-1 through -3')
    if any((len(group) != _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:104:25') or len({row['facility'] for row in group}) != _piping_reference_rc3('rc3:extraction.export_pl371_design_factors:104:74') for group in facilities.values())):
        raise ValueError('Unexpected facility rows in Tables PL-3.7.1-5 and -6')
    return {'pl371_design_factors': [row for group in rows.values() for row in group], 'pl371_facility_factors': [row for group in facilities.values() for row in group]}

def export(folder):
    for dataset, records in extracted_factors(folder).items():
        with (folder / f'{dataset}.jsonl').open('w', encoding='utf8', newline='\n') as output:
            for row in records:
                output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
