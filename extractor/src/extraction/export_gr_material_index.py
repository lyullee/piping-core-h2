"""See the public API and extraction documentation."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
from fractions import Fraction
PRESSURE_QUALIFIERS = _piping_reference('extraction.export_gr_material_index:9:22')
PRESSURE_LIMIT = re.compile(_piping_reference_rc3('rc3:extraction.export_gr_material_index:13:4'))
USE_CONDITIONS = _piping_reference('extraction.export_gr_material_index:19:17')

def extract_pipeline_joint_factors(fragment):
    rows = []
    spec_word = None
    process_word = None
    for words in fragment['rows']:
        if not words:
            continue
        match = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr_material_index:26:29'), words[0]['text'])
        if match:
            organization, designation = match.groups()
            spec_word = words[0]
        entry = words[1:] if match else words
        if spec_word is None:
            continue
        if len(entry) == 1:
            if match:
                process_word = entry[0]
            continue
        condition, factor = entry
        classes = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr_material_index:38:31'), condition['text'])
        rows.append({'pdf_page': fragment['pdf_page'], 'table_label': 'IX-3B', 'organization': organization, 'specification': designation, 'pipe_type': (process_word if classes else condition)['text'], 'pipe_classes': list(map(int, classes[_piping_reference_rc3('rc3:extraction.export_gr_material_index:43:50')].split(','))) if classes else [], 'factor': factor['text'], 'source_words': words, 'specification_source_word': spec_word, 'process_source_word': process_word if classes else condition})
    return rows
MATERIAL_INDEX_PARTS = {'GR-2.1.1-1': 'IP', 'GR-2.1.1-2': 'PL'}

def extract_yield_rows(fragment):
    label = fragment['table_label']
    identity = None
    for words in fragment['rows']:
        if not words:
            continue
        tokens = [word['text'] for word in words]
        if tokens[0] == 'GENERALNOTE:':
            break
        spec = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr_material_index:63:28'), tokens[0])
        if spec:
            identity = (spec[_piping_reference_rc3('rc3:extraction.export_gr_material_index:65:29')], spec[_piping_reference_rc3('rc3:extraction.export_gr_material_index:65:38')], words[_piping_reference_rc3('rc3:extraction.export_gr_material_index:65:48')])
        if identity is None:
            continue
        grade, pipe_type, strength = tokens[-_piping_reference_rc3('rc3:extraction.export_gr_material_index:68:45'):]
        if not re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr_material_index:69:28'), strength):
            raise ValueError(f'Unexpected IX-1B strength {strength!r}')
        yield {'pdf_page': fragment['pdf_page'], 'table_label': label, 'organization': identity[_piping_reference_rc3('rc3:extraction.export_gr_material_index:73:37')], 'specification': identity[_piping_reference_rc3('rc3:extraction.export_gr_material_index:73:67')], 'grade': '...' if grade.startswith(_piping_reference_rc3('rc3:extraction.export_gr_material_index:74:47')) else grade, 'material_class': grade.removeprefix(_piping_reference_rc3('rc3:extraction.export_gr_material_index:75:49')) if grade.startswith(_piping_reference_rc3('rc3:extraction.export_gr_material_index:75:78')) else None, 'pipe_types': pipe_type.split(','), 'smys_psi': int(strength.replace(',', '')) if strength[_piping_reference_rc3('rc3:extraction.export_gr_material_index:77:59')].isdigit() else None, 'strength_raw': strength, 'source_words': words, 'specification_source_word': identity[_piping_reference_rc3('rc3:extraction.export_gr_material_index:79:99')], 'note_labels': [_piping_reference_rc3('rc3:extraction.export_gr_material_index:80:28')] + ([_piping_reference_rc3('rc3:extraction.export_gr_material_index:80:37')] if identity[_piping_reference_rc3('rc3:extraction.export_gr_material_index:80:54')] == 'API' else []) + ([_piping_reference_rc3('rc3:extraction.export_gr_material_index:81:16')] if strength == 'SeeNote(3)' else [])}

def extract_material_index_rows(fragment):
    label = fragment['table_label']
    part = MATERIAL_INDEX_PARTS[label]
    rows = []
    organization = None
    current = None
    for words in fragment['rows']:
        if not words:
            continue
        first = words[0]['text']
        if first in {'GENERALNOTES:', 'NOTES:', 'NOTE:'}:
            break
        if first.startswith(_piping_reference_rc3('rc3:extraction.export_gr_material_index:97:28')) or first == 'API':
            organization = 'ASTM' if first.startswith(_piping_reference_rc3('rc3:extraction.export_gr_material_index:98:54')) else 'API'
            current = None
            continue
        if organization and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_gr_material_index:101:41'), first):
            current = {'table_label': label, 'part': part, 'pdf_page': fragment['pdf_page'], 'organization': organization, 'specification': first.removeprefix(_piping_reference_rc3('rc3:extraction.export_gr_material_index:104:82')), 'grade': words[_piping_reference_rc3('rc3:extraction.export_gr_material_index:105:31')]['text'] if part == 'PL' else None, 'source_lines': [words]}
            if part == 'PL' and first == 'A381':
                material_class = re.match(_piping_reference_rc3('rc3:extraction.export_gr_material_index:109:42'), words[_piping_reference_rc3('rc3:extraction.export_gr_material_index:109:67')]['text'])
                if material_class is None:
                    raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_material_index:111:37'))
                current['material_class'] = material_class[1]
            rows.append(current)
        elif current and words[0]['x0'] > current['source_lines'][0][0]['x0'] + _piping_reference_rc3('rc3:extraction.export_gr_material_index:114:80') and (not first.isdigit()):
            current['source_lines'].append(words)
    return rows

def enrich_material_index_row(row, yield_rows):
    source = ''.join((word['text'] for line in row['source_lines'] for word in line))
    if row['part'] == 'PL':
        description = row['source_lines'][0][_piping_reference_rc3('rc3:extraction.export_gr_material_index:122:45'):]
        strength = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:124:12'), ''.join((word['text'] for word in description)))
        if strength is None:
            raise ValueError(f"Missing printed strength for {row['specification']} {row['grade']}")
        row['printed_strength_psi'] = int(strength[1].replace(',', ''))
        row['strength_source_words'] = description
        matches = [candidate for candidate in yield_rows if all((row.get(key) == candidate.get(key) for key in ('organization', 'specification', 'grade', 'material_class')))]
        if len(matches) != 1:
            raise ValueError(f"Unexpected IX-1B matches for {row['specification']} {row['grade']}")
        candidate = matches[0]
        row['ix1b_strength_evidence'] = candidate
        row['strength_comparison'] = 'value_match' if candidate['smys_psi'] == row['printed_strength_psi'] else 'value_differs'
    labels = [label for group in re.findall(_piping_reference_rc3('rc3:extraction.export_gr_material_index:142:44'), source) for label in re.findall(_piping_reference_rc3('rc3:extraction.export_gr_material_index:143:38'), group)]
    row['numbered_note_labels'] = list(dict.fromkeys(labels))

def export(folder):
    rows = []
    yield_rows = []
    joint_rows = []
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            fragment = json.loads(line)
            label = fragment['table_label']
            if label == 'IX-3B':
                joint_rows.extend(extract_pipeline_joint_factors(fragment))
                continue
            if label == 'IX-1B':
                yield_rows.extend(extract_yield_rows(fragment))
            elif label in MATERIAL_INDEX_PARTS:
                rows.extend(extract_material_index_rows(fragment))
    if {row['part'] for row in rows} != {'IP', 'PL'}:
        raise ValueError('Both GR material indexes must be present')
    notes = {}
    yield_notes = []
    basis_rules = []
    pressure_test_rule = None
    wall_rules = []
    factor_references = []
    option_b_rules = []
    toughness_sources = {}
    with (folder / 'pages.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            page = json.loads(line)
            number = page['pdf_page']
            if number in _piping_reference('extraction.export_gr_material_index:184:25'):
                text = page['text_stream']
                toughness_sources[number] = text
                if number == _piping_reference_rc3('rc3:extraction.export_gr_material_index:179:29'):
                    match = re.search(_piping_reference('extraction.export_gr_material_index:188:38'), text)
                    details = {'option': 'A', 'clause_id': 'PL-3.7.1(a)', 'table_label': 'IX-5A'}
                else:
                    match = re.search(_piping_reference('extraction.export_gr_material_index:192:24'), text)
                    details = _piping_reference('extraction.export_gr_material_index:196:30')
                if match is None:
                    raise ValueError(f'Missing Hf rule on PDF page {number}')
                factor_references.append({**details, 'symbol': 'Hf', 'pdf_page': number, 'raw_text': match[_piping_reference_rc3('rc3:extraction.export_gr_material_index:191:85')]})
                if number == _piping_reference_rc3('rc3:extraction.export_gr_material_index:193:29'):
                    block = text[text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:194:44')):text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:194:89'))]
                    markers = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:195:47'), block))
                    if [marker[1] for marker in markers] != list('defgh'):
                        raise ValueError('Unexpected Option B fracture and strength rules')
                    for i, marker in enumerate(markers):
                        stop = markers[i + 1].start() if i + 1 < len(markers) else len(block)
                        raw = block[marker.start():stop].strip()
                        limit = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:201:42'), raw)
                        condition = {'reference_clause': f"PL-3.7.1(b)(1)(-{('a' if marker[_piping_reference_rc3('rc3:extraction.export_gr_material_index:203:83')] == 'd' else 'b')})"} if marker[1] in 'de' else {'operator': '<=', 'limit_ksi': int(limit[_piping_reference_rc3('rc3:extraction.export_gr_material_index:205:75')])}
                        option_b_rules.append({'clause_id': f"PL-3.7.1(b)(2)(-{marker[_piping_reference_rc3('rc3:extraction.export_gr_material_index:208:67')]})", 'pdf_page': number, 'raw_text': raw, **condition})
            if number == _piping_reference_rc3('rc3:extraction.export_gr_material_index:211:25'):
                text = page['text_stream']
                start = text.index(_piping_reference('extraction.export_gr_material_index:223:35'))
                first = toughness_sources[_piping_reference_rc3('rc3:extraction.export_gr_material_index:214:42')].split(_piping_reference_rc3('rc3:extraction.export_gr_material_index:214:53'), 1)[1]
                continuation = text[text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:215:47')):start].strip()
                mill_limit = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:216:39'), first)
                qualifying_limit = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:217:45'), continuation)
                retest_limit = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:218:41'), continuation)
                if not all((mill_limit, qualifying_limit, retest_limit)):
                    raise ValueError('Missing PL-3.7.1(b)(3) pressure limits')
                if _piping_reference_rc3('rc3:extraction.export_gr_material_index:221:19') not in continuation or not continuation.endswith(_piping_reference_rc3('rc3:extraction.export_gr_material_index:221:96')):
                    raise ValueError('Unexpected PL-3.7.1(b)(3) retest conditions')
                pressure_test_rule = {'clause_id': 'PL-3.7.1(b)(3)', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:225:32'), 'pdf_pages': _piping_reference('extraction.export_gr_material_index:236:33'), 'source_segments': [{'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:228:37'), 'raw_text': _piping_reference_rc3('rc3:extraction.export_gr_material_index:228:54') + first}, {'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:229:37'), 'raw_text': continuation}], 'maximum_mill_test_pressure_percent': int(mill_limit[_piping_reference_rc3('rc3:extraction.export_gr_material_index:231:73')]), 'retest_eligibility_operator': '<', 'retest_eligibility_pressure_at_smys_percent': int(qualifying_limit[_piping_reference_rc3('rc3:extraction.export_gr_material_index:233:88')]), 'maximum_retest_pressure_percent': int(retest_limit[_piping_reference_rc3('rc3:extraction.export_gr_material_index:234:72')]), 'installed_retest_above_mill_requires_liquid': True, 'formula_ceiling_clause': 'PL-3.7.1(a)'}
                split = text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:238:35'), start)
                end = text.index('(5) Additional Requirements', split)
                thermal = text[text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:240:42'), start):split].strip()
                measured = text[split:end].strip()
                compact = re.sub(_piping_reference_rc3('rc3:extraction.export_gr_material_index:242:33'), '', thermal)
                limits = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:244:20'), compact)
                if limits is None:
                    raise ValueError('Unexpected PL-3.7.1(b)(4)(-a) limits')
                high_f, high_c, low_f, low_c, hours, percent = map(int, limits.groups())
                basis_rules.extend(({'clause_id': 'PL-3.7.1(b)(4)(-a)', 'pdf_page': number, 'raw_text': thermal, 'temperature_operator': '>', 'any_duration_f': high_f, 'any_duration_c': high_c, 'extended_duration_f': low_f, 'extended_duration_c': low_c, 'duration_operator': '>', 'duration_hours': hours, 'maximum_formula_pressure_percent': percent}, {'clause_id': _piping_reference_rc3('rc3:extraction.export_gr_material_index:256:34'), 'pdf_page': number, 'raw_text': measured, 'higher_actual_allowed': False, 'lower_actual_requires_code_permission': True}))
                wall_start = text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:259:40'), end)
                wall_split = text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:260:40'), wall_start)
                wall_end = text.index('(6) Design Factors', wall_split)
                nominal = text[wall_start:wall_split].strip()
                remaining = text[wall_split:wall_end].strip()
                size = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:264:33'), nominal)
                floor = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:265:34'), nominal)
                fraction = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:266:37'), remaining)
                if not all((size, floor, fraction)):
                    raise ValueError('Unexpected PL-3.7.1(b)(5) wall thickness limits')
                wall_rules.extend(({'clause_id': 'PL-3.7.1(b)(5)(-a)', 'pdf_page': number, 'raw_text': nominal, 'standard_wall_maximum_nps': int(size[_piping_reference_rc3('rc3:extraction.export_gr_material_index:271:80')]), 'standard_wall_reference': _piping_reference_rc3('rc3:extraction.export_gr_material_index:272:48'), 'larger_pipe_minimum_wall_in': floor[_piping_reference_rc3('rc3:extraction.export_gr_material_index:272:101')]}, {'clause_id': _piping_reference_rc3('rc3:extraction.export_gr_material_index:273:34'), 'pdf_page': number, 'raw_text': remaining, 'minimum_remaining_wall_percent': fraction[_piping_reference_rc3('rc3:extraction.export_gr_material_index:274:87')], 'basis': 'pressure_required_nominal_wall'}))
                factor_start = text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:277:42'), wall_end)
                factor_split = text.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:278:42'), factor_start)
                factor_end = text.index('\nPL-3.7.2 ', factor_split)
                design_factor = text[wall_end:factor_start].strip()
                for option, basic, facility in (('A', 'PL-3.7.1-1', 'PL-3.7.1-5'), ('B', 'PL-3.7.1-2', 'PL-3.7.1-6')):
                    if any((f'Table {label}' not in design_factor for label in (basic, facility))):
                        raise ValueError(f'Missing Option {option} design factor tables')
                    factor_references.append({'clause_id': 'PL-3.7.1(b)(6)', 'pdf_page': number, 'symbol': 'F', 'option': option, 'table_label': basic, 'exception_table_label': facility, 'raw_text': design_factor})
                for item, symbol, table, raw in ((_piping_reference_rc3('rc3:extraction.export_gr_material_index:293:21'), 'E', 'IX-3B', text[factor_start:factor_split]), (_piping_reference_rc3('rc3:extraction.export_gr_material_index:294:21'), 'T', 'PL-3.7.1-3', text[factor_split:factor_end])):
                    if f"{_piping_reference_rc3('rc3:extraction.export_gr_material_index:296:25:f0')}{table}" not in raw:
                        raise ValueError(f'Missing factor table {table}')
                    factor_references.append({'clause_id': f'PL-3.7.1(b)({item})', 'pdf_page': number, 'symbol': symbol, 'table_label': table, 'raw_text': raw.strip()})
            if number == _piping_reference_rc3('rc3:extraction.export_gr_material_index:302:25'):
                general, numbered = page['text_stream'].split(_piping_reference_rc3('rc3:extraction.export_gr_material_index:303:62'), 1)[1].split('\nNOTES:\n', 1)
                yield_notes.append(('general', general.strip()))
                matches = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:305:43'), numbered))
                if [match[1] for match in matches] != _piping_reference('extraction.export_gr_material_index:316:54'):
                    raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_material_index:307:37'))
                for i, match in enumerate(matches):
                    stop = matches[i + 1].start() if i + 1 < len(matches) else numbered.rfind('\n')
                    yield_notes.append((match[_piping_reference_rc3('rc3:extraction.export_gr_material_index:310:46')], numbered[match.start():stop].strip()))
            if number not in _piping_reference('extraction.export_gr_material_index:321:29'):
                continue
            part = 'PL' if number == _piping_reference_rc3('rc3:extraction.export_gr_material_index:313:37') else 'IP'
            text = page['text_stream']
            sections = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:315:40'), text))
            for i, section in enumerate(sections):
                kind = 'general' if section[1] == _piping_reference_rc3('rc3:extraction.export_gr_material_index:317:50') else 'numbered'
                end = sections[i + 1].start() if i + 1 < len(sections) else text.rfind('\n')
                body = text[section.end():end]
                markers = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:320:43'), body))
                for j, marker in enumerate(markers):
                    stop = markers[j + 1].start() if j + 1 < len(markers) else len(body)
                    notes[part, kind, marker[_piping_reference_rc3('rc3:extraction.export_gr_material_index:323:45')]] = {'part': part, 'kind': kind, 'note_label': marker[_piping_reference_rc3('rc3:extraction.export_gr_material_index:324:73')], 'pdf_page': number, 'raw_text': body[marker.start():stop].strip()}
    if len(notes) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:327:21'):
        raise ValueError(f'Expected 12 material index notes, found {len(notes)}')
    for key, note in notes.items():
        condition = USE_CONDITIONS.get(key)
        if key in _piping_reference('extraction.export_gr_material_index:341:18'):
            nickel = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:332:31'), note['raw_text'])
            if nickel is None:
                raise ValueError(f'Unexpected nickel limit in {key}')
            condition = (nickel[_piping_reference_rc3('rc3:extraction.export_gr_material_index:335:32')], 'nickel_additions', '<=', nickel[_piping_reference_rc3('rc3:extraction.export_gr_material_index:335:69')], 'requirement')
        if condition:
            anchor, field, operator, value, strength = condition
            if anchor not in note['raw_text']:
                raise ValueError(f'Unexpected use condition in {key}')
            note['use_condition'] = {'evidence_field': field, 'operator': operator, 'value': value, 'strength': strength}
        match = PRESSURE_LIMIT.search(note['raw_text'])
        if match:
            quantity, comparison, value = match.groups()
            note['pressure_limit'] = {'quantity': 'design_pressure' if quantity == _piping_reference_rc3('rc3:extraction.export_gr_material_index:347:61') else 'maximum_operating_pressure', 'operator': '<=' if comparison == _piping_reference_rc3('rc3:extraction.export_gr_material_index:348:50') else '<', 'value_psi': int(value.replace(',', '')), 'qualifier': PRESSURE_QUALIFIERS.get(key)}
            if key in PRESSURE_QUALIFIERS:
                note['pressure_limit']['test_reference_example'] = {'organization': 'ASME', 'code': 'BPVC', 'section': 'VIII', 'division': _piping_reference_rc3('rc3:extraction.export_gr_material_index:355:32'), 'article': 'KD-10'}
    for row in rows:
        enrich_material_index_row(row, yield_rows)
        labels = row['numbered_note_labels']
        if any(((row['part'], 'numbered', label) not in notes for label in labels)):
            raise ValueError('Missing material index note')
    with (folder / 'gr_material_index_notes.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for note in notes.values():
            output.write(json.dumps(note, ensure_ascii=False) + '\n')
    if len(yield_rows) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:365:26'):
        raise ValueError(f'Expected 35 IX-1B rows, found {len(yield_rows)}')
    with (folder / 'ix_pipeline_yield_strengths.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in yield_rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    if len(yield_notes) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:370:27'):
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_material_index:371:25'))
    with (folder / 'ix_pipeline_yield_notes.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for label, raw_text in yield_notes:
            output.write(json.dumps({'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:375:28'), 'table_label': 'IX-1B', 'note_label': label, 'raw_text': raw_text}, ensure_ascii=False) + '\n')
    if len(basis_rules) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:377:27'):
        raise ValueError('Missing pipeline strength basis rules')
    if pressure_test_rule is None:
        raise ValueError('Missing pipeline pressure test rule')
    with (folder / 'pl_pipeline_pressure_test_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        output.write(json.dumps(pressure_test_rule, ensure_ascii=False) + '\n')
    with (folder / 'pl_pipeline_strength_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for rule in basis_rules:
            output.write(json.dumps(rule, ensure_ascii=False) + '\n')
    with (folder / 'pl_pipeline_wall_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for rule in wall_rules:
            output.write(json.dumps(rule, ensure_ascii=False) + '\n')
    if len(joint_rows) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:389:26') or any((row['factor'] not in _piping_reference('extraction.export_gr_material_index:399:57') for row in joint_rows)):
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_material_index:390:25'))
    with (folder / 'ix_pipeline_joint_factors.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in joint_rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    if len(factor_references) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:394:33'):
        raise ValueError('Missing PL-3.7.1 factor references')
    if len(option_b_rules) != _piping_reference_rc3('rc3:extraction.export_gr_material_index:396:30'):
        raise ValueError('Missing Option B fracture and strength rules')
    page_151, page_152 = (toughness_sources[page] for page in _piping_reference('extraction.export_gr_material_index:408:62'))
    fracture_start = page_151.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:399:36'))
    fracture_end = page_151.index('\n(1) Option A', fracture_start)
    fracture_text = page_151[fracture_start:fracture_end]
    trigger = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:402:24'), fracture_text)
    design_tables = re.findall(_piping_reference_rc3('rc3:extraction.export_gr_material_index:403:31'), fracture_text)
    if trigger is None or design_tables != ['PL-3.7.1-1', 'PL-3.7.1-2', 'PL-3.7.1-1']:
        raise ValueError(_piping_reference_rc3('rc3:extraction.export_gr_material_index:405:25'))
    purchasing = ' '.join(fracture_text.split())
    product = re.search(_piping_reference('extraction.export_gr_material_index:417:24'), purchasing)
    if product is None or _piping_reference('extraction.export_gr_material_index:418:26') not in purchasing:
        raise ValueError('Unexpected PL-3.7.1(b) material purchasing requirements')
    with (folder / 'pl_fracture_control_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        output.write(json.dumps({'clause_id': 'PL-3.7.1(b)', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:412:52'), 'raw_text': fracture_text, 'hoop_stress_operator': '>', 'hoop_stress_percent_of_smys': int(trigger[_piping_reference_rc3('rc3:extraction.export_gr_material_index:413:84')]), 'control_method_options': ['fracture_toughness_criterion', 'other_method'], 'design_factor_tables_by_option': {'A': design_tables[:_piping_reference_rc3('rc3:extraction.export_gr_material_index:415:67')], 'B': design_tables[_piping_reference_rc3('rc3:extraction.export_gr_material_index:415:90'):]}, 'material_purchase_requirements': {'tensile_requirements_in_purchase_specification': True, 'organization': 'API', 'specification': product[_piping_reference_rc3('rc3:extraction.export_gr_material_index:418:64')], 'product_specification_level': int(product[_piping_reference_rc3('rc3:extraction.export_gr_material_index:419:59')]), 'required_properties': ['chemical', 'tensile']}}, ensure_ascii=False) + '\n')
    qualification = page_152[page_152.index(_piping_reference('extraction.export_gr_material_index:434:23')):page_152.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:425:23'))]
    markers = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:427:31'), qualification))
    if [match[1] for match in markers] != list('a123456bc'):
        raise ValueError('Unexpected Option B qualification paragraphs')
    with (folder / 'pl_option_b_qualification_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for i, marker in enumerate(markers):
            stop = markers[i + 1].start() if i + 1 < len(markers) else len(qualification)
            label = marker[1]
            suffix = f'(-a)(-{label})' if label.isdigit() else f'(-{label})'
            raw_text = qualification[marker.start():stop].strip()
            row = {'clause_id': 'PL-3.7.1(b)(2)' + suffix, 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:437:68'), 'raw_text': raw_text}
            if label == 'a':
                normalized = ' '.join(raw_text.split())
                required_phrases = _piping_reference('extraction.export_gr_material_index:452:35')
                if any((phrase not in normalized for phrase in required_phrases)):
                    raise ValueError('Unexpected Option B fracture qualification conditions')
                row.update(material_scopes=['pipe', 'weld'], test_medium='hydrogen_gas', test_pressure_operator='>=', test_pressure_basis='design_pressure', test_temperature_condition='ambient', qualification_reference=_piping_reference_rc3('rc3:extraction.export_gr_material_index:451:44'))
            if label == '1':
                normalized = re.sub(_piping_reference_rc3('rc3:extraction.export_gr_material_index:454:36'), ' ', raw_text)
                normalized = ' '.join(normalized.split())
                required_phrases = _piping_reference('extraction.export_gr_material_index:469:35')
                if any((phrase not in normalized for phrase in required_phrases)):
                    raise ValueError('Unexpected Option B specimen sampling and orientation requirements')
                row.update(required_heat_count=_piping_reference_rc3('rc3:extraction.export_gr_material_index:460:40'), required_specimens_per_zone_per_heat=_piping_reference_rc3('rc3:extraction.export_gr_material_index:461:57'), specimen_zones=['base_metal', 'weld_metal', 'heat_affected_zone'], thickest_section_required=True, final_heat_treated_condition_required_when_applicable=True, production_wps_required=True, retest_on_wps_change_zones=['weld_metal', 'heat_affected_zone'], primary_orientation='TL', fallback_orientation='LT', fallback_if_primary_unobtainable_zones=['weld_metal', 'heat_affected_zone'], design_kih_basis='lowest_measured')
            if label == _piping_reference_rc3('rc3:extraction.export_gr_material_index:472:24'):
                factor, = (item for item in factor_references if item['symbol'] == 'Hf' and item['option'] == 'B')
                row.update(symbol=factor['symbol'], fixed_factor=factor['fixed_factor'], design_formula_clause='PL-3.7.1(a)')
            if label == _piping_reference_rc3('rc3:extraction.export_gr_material_index:476:24'):
                increase = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:477:37'), raw_text)
                chemistry_table = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:478:44'), raw_text)
                if not all((increase, chemistry_table, _piping_reference_rc3('rc3:extraction.export_gr_material_index:479:55') in raw_text, _piping_reference_rc3('rc3:extraction.export_gr_material_index:479:90') in raw_text)):
                    raise ValueError('Unexpected Option B qualification transfer conditions')
                row.update(material_match_options=['same_specification_and_grade', 'similar_specification_and_grade_with_matching_chemistry'], chemistry_table_label=chemistry_table[1], same_heat_treatment_required=True, qualified_wps_required=True, maximum_strength_increase_percent=int(increase[1]), strength_increase_operator='<=', strength_properties=['tensile', 'yield'])
            if label == _piping_reference_rc3('rc3:extraction.export_gr_material_index:490:24'):
                dimensions = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:491:39'), raw_text)
                if dimensions is None or _piping_reference_rc3('rc3:extraction.export_gr_material_index:492:41') not in raw_text:
                    raise ValueError('Unexpected Option B crack geometry or fatigue reference')
                row.update(crack_shape='elliptical_surface', depth_to_wall_ratio=str(Fraction(_piping_reference_rc3('rc3:extraction.export_gr_material_index:496:53'), int(dimensions[_piping_reference_rc3('rc3:extraction.export_gr_material_index:496:71')]))), length_to_wall_ratio=str(Fraction(dimensions[_piping_reference_rc3('rc3:extraction.export_gr_material_index:497:65')])), fatigue_design_reference=_piping_reference_rc3('rc3:extraction.export_gr_material_index:498:45'))
            if label == _piping_reference_rc3('rc3:extraction.export_gr_material_index:500:24'):
                if _piping_reference_rc3('rc3:extraction.export_gr_material_index:501:19') not in raw_text or _piping_reference_rc3('rc3:extraction.export_gr_material_index:501:51') not in raw_text:
                    raise ValueError('Unexpected Option B threshold test method')
                row.update(test_medium='hydrogen_gas', test_method_reference='KD-1040')
            if label == _piping_reference_rc3('rc3:extraction.export_gr_material_index:504:24'):
                minimum = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:505:36'), raw_text)
                if minimum is None or _piping_reference('extraction.export_gr_material_index:526:38') not in raw_text:
                    raise ValueError('Unexpected Option B stress intensity thresholds')
                row.update(minimum_kih_ksi_sqrt_in=int(minimum[1]), operator='>=', comparison_basis='maximum_calculated_kia')
            if label == 'b':
                phosphorus = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:511:39'), raw_text)
                if phosphorus is None or _piping_reference_rc3('rc3:extraction.export_gr_material_index:512:41') not in raw_text:
                    raise ValueError('Unexpected Option B pipe material chemistry rule')
                row.update(maximum_phosphorus_weight_percent=phosphorus[1], phosphorus_operator='<=', inclusion_shape_control_required=True)
            if label == 'c':
                specification = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:517:42'), raw_text)
                if specification is None or _piping_reference_rc3('rc3:extraction.export_gr_material_index:518:44') not in raw_text:
                    raise ValueError('Unexpected Option B pipe product specification')
                row.update(organization='API', specification=specification[1], product_specification_level=int(specification[_piping_reference_rc3('rc3:extraction.export_gr_material_index:521:73')]), all_applicable_rules_required=True)
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    brittle_start = page_151.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:524:35'))
    ductile_start = page_152.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:525:35'))
    ductile_end = page_152.index('\n(-c)', ductile_start)
    continuation_start = page_152.index('\n') + 1
    brittle = page_151[brittle_start:] + '\n' + page_152[continuation_start:ductile_start]
    ductile = page_152[ductile_start:ductile_end]
    weld_start = page_152.index(_piping_reference_rc3('rc3:extraction.export_gr_material_index:530:32'), ductile_end)
    strength_block = page_152[ductile_end:weld_start]
    strength_matches = list(re.finditer(_piping_reference_rc3('rc3:extraction.export_gr_material_index:532:40'), strength_block))
    if [match[1] for match in strength_matches] != list('cde'):
        raise ValueError('Unexpected Option A strength criteria')
    strength_rules = []
    for i, match in enumerate(strength_matches):
        stop = strength_matches[i + 1].start() if i + 1 < len(strength_matches) else len(strength_block)
        raw = strength_block[match.start():stop].strip()
        limit = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:539:26'), raw)
        if limit is None:
            raise ValueError('Missing Option A strength limit')
        strength_rules.append({'option': 'A', 'clause_id': f"PL-3.7.1(b)(1)(-{match[_piping_reference_rc3('rc3:extraction.export_gr_material_index:543:65')]})", 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:544:24'), 'raw_text': raw, 'operator': '<=', 'limit_ksi': int(limit[_piping_reference_rc3('rc3:extraction.export_gr_material_index:544:87')])})
    strength_rules.extend(({**rule, 'option': 'B'} for rule in option_b_rules if 'limit_ksi' in rule))
    with (folder / 'pl_fracture_strength_limits.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for rule in strength_rules:
            output.write(json.dumps(rule, ensure_ascii=False) + '\n')
    weld_end = page_152.index('(2) Option B', weld_start)
    weld = page_152[weld_start:weld_end].strip()
    weld_limits = re.search(_piping_reference_rc3('rc3:extraction.export_gr_material_index:553:8'), weld, re.S)
    if weld_limits is None or _piping_reference_rc3('rc3:extraction.export_gr_material_index:557:30') not in weld or _piping_reference('extraction.export_gr_material_index:577:79') not in weld:
        raise ValueError('Unexpected Option A weld Charpy criteria')
    full_small, sub_small, small_od, full_large, sub_large, large_od = map(int, weld_limits.groups())
    if small_od != large_od:
        raise ValueError('Inconsistent Option A weld Charpy diameter boundary')
    with (folder / 'pl_option_a_weld_charpy_rule.jsonl').open('w', encoding='utf8', newline='\n') as output:
        output.write(json.dumps({'clause_id': 'PL-3.7.1(b)(1)(-f)', 'pdf_page': _piping_reference_rc3('rc3:extraction.export_gr_material_index:564:59'), 'raw_text': weld, 'specimens_per_zone': _piping_reference('extraction.export_gr_material_index:585:34'), 'temperature_reference': _piping_reference_rc3('rc3:extraction.export_gr_material_index:566:37'), 'diameter_boundary_in': small_od, 'at_or_below': {'full_size_ft_lb': full_small, 'subsize_ft_lb_per_in2': sub_small}, 'above': {'full_size_ft_lb': full_large, 'subsize_ft_lb_per_in2': sub_large}}, ensure_ascii=False) + '\n')
    if not all((token in brittle for token in ('80%', '85%', '40%'))) or not all((_piping_reference_rc3('rc3:extraction.export_gr_material_index:572:23') in raw and _piping_reference_rc3('rc3:extraction.export_gr_material_index:572:44') in raw and (_piping_reference_rc3('rc3:extraction.export_gr_material_index:572:66') in raw) for raw in (brittle, ductile))) or _piping_reference_rc3('rc3:extraction.export_gr_material_index:574:15') not in ductile:
        raise ValueError('Unexpected PL-3.7.1 pipe toughness criteria')
    rules = ({'clause_id': 'PL-3.7.1(b)(1)(-a)', 'pdf_pages': _piping_reference('extraction.export_gr_material_index:597:57'), 'raw_text': brittle.strip(), 'small_pipe_exception_below_in': _piping_reference_rc3('rc3:extraction.export_gr_material_index:578:42'), 'small_pipe_exception_below_mm': _piping_reference_rc3('rc3:extraction.export_gr_material_index:578:82'), 'maximum_test_temperature_f': _piping_reference_rc3('rc3:extraction.export_gr_material_index:579:39'), 'maximum_test_temperature_c': _piping_reference_rc3('rc3:extraction.export_gr_material_index:579:73'), 'minimum_mean_shear_percent': _piping_reference('extraction.export_gr_material_index:600:39'), 'air_or_gas_pressure_test_temperature_applies': True}, {'clause_id': _piping_reference_rc3('rc3:extraction.export_gr_material_index:582:22'), 'pdf_pages': [_piping_reference_rc3('rc3:extraction.export_gr_material_index:582:58')], 'raw_text': ductile.strip(), 'small_pipe_exception_below_in': _piping_reference_rc3('rc3:extraction.export_gr_material_index:583:42'), 'small_pipe_exception_below_mm': _piping_reference_rc3('rc3:extraction.export_gr_material_index:583:82'), 'maximum_test_temperature_f': _piping_reference_rc3('rc3:extraction.export_gr_material_index:584:39'), 'maximum_test_temperature_c': _piping_reference_rc3('rc3:extraction.export_gr_material_index:584:73'), 'cvn_coefficient_us': _piping_reference_rc3('rc3:extraction.export_gr_material_index:585:31'), 'radius_wall_exponent': _piping_reference_rc3('rc3:extraction.export_gr_material_index:585:64'), 'hoop_stress_exponent': _piping_reference_rc3('rc3:extraction.export_gr_material_index:585:96')})
    with (folder / 'pl_pipe_toughness_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for rule in rules:
            output.write(json.dumps(rule, ensure_ascii=False) + '\n')
    with (folder / 'pl_option_b_fracture_strength_rules.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for rule in option_b_rules:
            output.write(json.dumps(rule, ensure_ascii=False) + '\n')
    with (folder / 'pl_pipeline_factor_references.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for reference in factor_references:
            output.write(json.dumps(reference, ensure_ascii=False) + '\n')
    with (folder / 'gr_material_index.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
