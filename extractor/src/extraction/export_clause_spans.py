"""Export column-aware clause spans and requirement sentence candidates."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path
from contextlib import closing
CLAUSE = re.compile(_piping_reference_rc3('rc3:extraction.export_clause_spans:12:20'))
TOC = re.compile(_piping_reference_rc3('rc3:extraction.export_clause_spans:13:17'), re.M)
MODAL_TERMS = _piping_reference_rc3('rc3:extraction.export_clause_spans:14:14')
MODAL = re.compile(f"{_piping_reference_rc3('rc3:extraction.export_clause_spans:16:7:f0')}{MODAL_TERMS}{_piping_reference_rc3('rc3:extraction.export_clause_spans:16:23:f2')}", re.I)
JOINED_MODAL = re.compile(_piping_reference_rc3('rc3:extraction.export_clause_spans:19:26'))

def modal_terms(text):
    terms = [' '.join(match[1].lower().split()) for match in MODAL.finditer(text)]
    if JOINED_MODAL.search(text):
        terms.append('shall')
    return list(dict.fromkeys(terms))
LIST = re.compile(_piping_reference_rc3('rc3:extraction.export_clause_spans:27:18'), re.I)
SUBJECTS = re.compile(_piping_reference_rc3('rc3:extraction.export_clause_spans:29:22'), re.I)
INDENTED_HEADING_PAGES = _piping_reference('extraction.export_clause_spans:29:25')
INDENTED_HEADINGS = {(page, f'{parent}.{i}') for parent, pages in INDENTED_HEADING_PAGES.items() for i, page in enumerate(pages, 1)}

def group_lines(words):
    rows = []
    for word in sorted(words, key=lambda w: (w['top'], w['x0'])):
        if not rows or word['top'] - rows[-1][0]['top'] > _piping_reference_rc3('rc3:extraction.export_clause_spans:39:58'):
            rows.append([])
        rows[-1].append(word)
    return [sorted(row, key=lambda w: w['x0']) for row in rows]

def text_of(words):
    return ' '.join((w['text'] for w in words))

def line_ref(page, words):
    return {'pdf_page': page, 'word_ordinals': [w['id'] for w in words], 'bbox': [min((w['x0'] for w in words)), min((w['top'] for w in words)), max((w['x1'] for w in words)), max((w['bottom'] for w in words))]}

def page_lines(db, page):
    words = [dict(row) for row in db.execute("SELECT ordinal AS id,x0,top,x1,bottom,json_extract(content_json,'$.text') AS text\n           FROM geometry WHERE pdf_page=? AND kind='word' AND top BETWEEN 57 AND 740", (page,))]
    chars = db.execute("SELECT x0,top,x1,bottom,json_extract(content_json,'$.text') AS text\n           FROM geometry WHERE pdf_page=? AND kind='char' AND top BETWEEN 55 AND 742\n           ORDER BY x0", (page,)).fetchall()
    by_y = {}
    for char in chars:
        by_y.setdefault(round(char['top']), []).append(char)
    for word in words:
        glyphs = sorted((c for y in range(round(word['top']) - _piping_reference_rc3('rc3:extraction.export_clause_spans:73:51'), round(word['top']) + _piping_reference_rc3('rc3:extraction.export_clause_spans:73:75')) for c in by_y.get(y, ()) if c['x0'] >= word['x0'] - _piping_reference_rc3('rc3:extraction.export_clause_spans:74:65') and c['x1'] <= word['x1'] + _piping_reference_rc3('rc3:extraction.export_clause_spans:75:41') and (c['bottom'] <= word['bottom'] + _piping_reference_rc3('rc3:extraction.export_clause_spans:75:81'))), key=lambda c: c['x0'])
        rendered = ''.join((c['text'] for c in glyphs))
        if ''.join(rendered.split()) == ''.join(word['text'].split()):
            word['text'] = ' '.join(rendered.split())
    gutter = _piping_reference_rc3('rc3:extraction.export_clause_spans:81:13') if page % _piping_reference_rc3('rc3:extraction.export_clause_spans:81:27') else _piping_reference_rc3('rc3:extraction.export_clause_spans:81:34')
    for column, half in enumerate(([w for w in words if w['x0'] < gutter], [w for w in words if w['x0'] >= gutter])):
        for words in group_lines(half):
            yield (column, words)

def spacing_index(stream_text):
    index = {}
    for raw_line in stream_text.splitlines():
        line = ' '.join(raw_line.split())
        key = ''.join(line.split())
        if key:
            index.setdefault(key, set()).add(line)
    return {key: next(iter(lines)) for key, lines in index.items() if len(lines) == 1}

def heading(words, column, page, active, toc):
    margin = (_piping_reference_rc3('rc3:extraction.export_clause_spans:98:14') if page % _piping_reference_rc3('rc3:extraction.export_clause_spans:98:27') else _piping_reference_rc3('rc3:extraction.export_clause_spans:98:34')) + _piping_reference_rc3('rc3:extraction.export_clause_spans:98:40') * column
    for i, word in enumerate(words[:_piping_reference_rc3('rc3:extraction.export_clause_spans:99:36')]):
        label = word['text']
        if not CLAUSE.fullmatch(label):
            continue
        indent = word['x0'] - margin
        if abs(indent) > _piping_reference_rc3('rc3:extraction.export_clause_spans:104:25') and (not ((page, label) in INDENTED_HEADINGS and 0 < indent < _piping_reference_rc3('rc3:extraction.export_clause_spans:104:90'))):
            continue
        if label in toc and toc[label][0] == page:
            return label
        if active and label.startswith(active + '.') and (i + 1 < len(words)):
            if re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:109:24'), words[i + 1]['text']):
                return label
    return None

def sentences(lines, *, include_inline_requirements=False):
    pending = []
    for item in lines:
        if item['is_heading']:
            if pending:
                yield pending
                pending = []
            if not include_inline_requirements or not modal_terms(item['search_text']):
                continue
        if pending and (LIST.match(item['search_text']) or (item['clause_label'] == 'GR-2.1.3' and item['search_text'].startswith(_piping_reference('extraction.export_clause_spans:126:95'))) or (item['clause_label'] == 'GR-2.1.3' and item['search_text'].startswith(_piping_reference('extraction.export_clause_spans:130:28'))) or (item['clause_label'] == 'GR-3.7.1' and item['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:128:60'))) or (item.get('table_label') != pending[-1].get('table_label'))) and (not (item['clause_label'] == 'GR-4.10' and item['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:131:63')) or (item['clause_label'] == 'GR-2.1.2' and item['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:133:63'))) or (item['clause_label'] == 'GR-2.1.3' and pending[0]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:135:69')) and item['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:136:63'))))):
            if item['clause_label'] == 'IP-2.2.7' and pending[0]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:139:61')) and item['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:140:55')):
                pending.append(item)
                yield pending
                pending = []
                continue
            yield pending
            pending = []
        pending.append(item)
        if item['clause_label'] == 'GR-2.1.3' and item['search_text'].endswith(_piping_reference('extraction.export_clause_spans:153:49')):
            yield pending
            pending = []
            continue
        if re.search('[.!?][\\"”)]?$', item['search_text']) and (not re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:154:12'), item['raw_text'], re.I)) and (not (item['clause_label'] == 'PL-3.13.3' and item['search_text'].endswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:156:82')) or (item['clause_label'] == 'GR-3.7' and item['search_text'].endswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:157:82'))))):
            yield pending
            pending = []
    if pending:
        yield pending

def export(folder, index):
    toc = {m[1]: (int(m[_piping_reference_rc3('rc3:extraction.export_clause_spans:166:24')]), m[_piping_reference_rc3('rc3:extraction.export_clause_spans:166:31')], m[_piping_reference_rc3('rc3:extraction.export_clause_spans:166:37')].strip()) for m in TOC.finditer(index.read_text(encoding='utf-8-sig'))}
    active = None
    current = None
    found = {}
    spans = {}
    with closing(sqlite3.connect((folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        for page in range(_piping_reference_rc3('rc3:extraction.export_clause_spans:174:26'), _piping_reference_rc3('rc3:extraction.export_clause_spans:174:30')):
            stream = db.execute('SELECT text_stream FROM page WHERE pdf_page=?', (page,)).fetchone()[0]
            spacing = spacing_index(stream)
            for column, words in page_lines(db, page):
                label = heading(words, column, page, active, toc)
                if label and label in toc:
                    active = label
                    found[active] = {'pdf_page': page, 'column': column, **line_ref(page, words)}
                if not active:
                    continue
                if label:
                    current = label
                text = text_of(words)
                recovered = spacing.get(''.join(text.split()))
                table_label = _piping_reference('extraction.export_clause_spans:197:30')[column] if page == _piping_reference_rc3('rc3:extraction.export_clause_spans:190:108') else None
                spans.setdefault(active, []).append({'clause_label': 'IP-2.2.8' if table_label else current, 'is_heading': bool(label), 'column': column, **({'table_label': table_label} if table_label else {}), 'raw_text': text, 'search_text': recovered or text, 'spacing_method': 'matched_stream_line' if recovered else 'positioned_words', **line_ref(page, words)})
    missing = [label for label in toc if label not in found]
    if missing:
        raise ValueError(f'Source headings need explicit position matching: {missing}')
    with (folder / 'clause_spans.jsonl').open('w', encoding='utf8', newline='\n') as document, (folder / 'requirement_candidates.jsonl').open('w', encoding='utf8', newline='\n') as requirements:
        for label, (_, module, title) in toc.items():
            lines = spans[label]
            document.write(json.dumps({'clause_id': label, 'module': module, 'title': title, 'heading_source': found[label], 'lines': lines}, ensure_ascii=False) + '\n')
            requirement_lines = lines
            if label == 'IP-3.2':
                bend_figure_labels = _piping_reference('extraction.export_clause_spans:220:37')
                requirement_lines = [line for line in requirement_lines if not (line['clause_label'] == 'IP-3.2.2' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:216:87') and (line['search_text'] in bend_figure_labels))]
            if label == 'PL-1.3':
                requirement_lines = [line for line in lines if line['pdf_page'] == found[label]['pdf_page']]
            if label == 'GR-4.2':
                requirement_lines = [line for line in lines if not (line['clause_label'] == 'GR-4.2.3' and line['search_text'] in {_piping_reference_rc3('rc3:extraction.export_clause_spans:226:56'), _piping_reference_rc3('rc3:extraction.export_clause_spans:226:64')})]
            if label == 'GR-3.4':
                requirement_lines = [line for line in requirement_lines if not (line['clause_label'] == 'GR-3.4.9' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:232:87') and (line['search_text'] in _piping_reference('extraction.export_clause_spans:240:55')))]
            if label == 'GR-3.4':
                requirement_lines = [line for line in requirement_lines if not (line['clause_label'] == 'GR-3.4.6' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:239:87') and (not line['search_text'].startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:240:68'), _piping_reference_rc3('rc3:extraction.export_clause_spans:240:87')))))]
            if label == 'GR-3.4':
                requirement_lines = [line for line in requirement_lines if not (line['clause_label'] == 'GR-3.4.4' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:246:87') and (line['search_text'] in _piping_reference('extraction.export_clause_spans:258:55')))]
            if label == 'PL-3.7':
                requirement_lines = [line for line in lines if line['pdf_page'] != _piping_reference_rc3('rc3:extraction.export_clause_spans:251:83')]
            if label == 'GR-3.4':
                figure_labels = _piping_reference('extraction.export_clause_spans:270:32')
                requirement_lines = [line for line in requirement_lines if not (line['clause_label'] == 'GR-3.4.5' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:257:87') and (line['search_text'] in figure_labels))]
            if label == 'IP-10.4':
                procedure_lines = [line for line in lines if line['clause_label'] == 'IP-10.4.4']
                page_132 = [line for line in procedure_lines if line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:263:84')]
                insert_at = next((index for index, line in enumerate(lines) if line['clause_label'] == 'IP-10.4.4' and line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:265:96')))
                requirement_lines = lines[:insert_at] + page_132 + [line for line in lines[insert_at:] if line not in page_132]
            if label == 'GR-2.1':
                insert_at = next((i for i, line in enumerate(lines) if line['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:270:90')))
                resume_at = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('extraction.export_clause_spans:293:67'))))
                requirement_lines = lines[:insert_at] + lines[resume_at:resume_at + _piping_reference_rc3('rc3:extraction.export_clause_spans:273:85')] + lines[insert_at:resume_at] + lines[resume_at + _piping_reference_rc3('rc3:extraction.export_clause_spans:274:86'):]
                table_at = next((i for i, line in enumerate(requirement_lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:276:66'))))
                continuation = next((i for i in range(table_at, len(requirement_lines)) if requirement_lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:278:86'))))
                requirement_lines = requirement_lines[:table_at] + requirement_lines[continuation:continuation + _piping_reference_rc3('rc3:extraction.export_clause_spans:279:114')] + requirement_lines[table_at:continuation] + requirement_lines[continuation + _piping_reference_rc3('rc3:extraction.export_clause_spans:280:115'):]
                table_at = next((i for i, line in enumerate(requirement_lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:282:66'))))
                continuation = next((i for i in range(table_at, len(requirement_lines)) if requirement_lines[i]['search_text'].startswith(_piping_reference('extraction.export_clause_spans:305:86'))))
                requirement_lines = requirement_lines[:table_at] + requirement_lines[continuation:continuation + _piping_reference_rc3('rc3:extraction.export_clause_spans:285:114')] + requirement_lines[table_at:continuation] + requirement_lines[continuation + _piping_reference_rc3('rc3:extraction.export_clause_spans:286:115'):]
                weld_row_end = next((i for i, line in enumerate(requirement_lines) if line['search_text'].startswith(_piping_reference('extraction.export_clause_spans:309:70'))))
                displaced = next((i for i in range(weld_row_end, len(requirement_lines)) if requirement_lines[i]['search_text'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:291:75')))
                requirement_lines = requirement_lines[:weld_row_end] + requirement_lines[displaced:displaced + _piping_reference_rc3('rc3:extraction.export_clause_spans:292:112')] + requirement_lines[weld_row_end:displaced] + requirement_lines[displaced + _piping_reference_rc3('rc3:extraction.export_clause_spans:293:113'):]
                requirement_lines = [line for line in requirement_lines if line['search_text'] != _piping_reference_rc3('rc3:extraction.export_clause_spans:294:98') or line['clause_label'] != 'GR-2.1.3']
            if label == 'GR-2.1':
                start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('extraction.export_clause_spans:319:20'))))
                scope = lines[start:start + _piping_reference_rc3('rc3:extraction.export_clause_spans:300:44')]
                end = next((i for i, line in enumerate(lines) if line['search_text'] == _piping_reference('extraction.export_clause_spans:323:53')))
                additional_scopes = [(scope, _piping_reference_rc3('rc3:extraction.export_clause_spans:303:45')), (lines[end - _piping_reference_rc3('rc3:extraction.export_clause_spans:303:78'):end + _piping_reference_rc3('rc3:extraction.export_clause_spans:303:86')], _piping_reference_rc3('rc3:extraction.export_clause_spans:303:90'))]
            elif label == 'IP-6.1':
                end = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('extraction.export_clause_spans:327:61'))))
                additional_scopes = [(lines[end - _piping_reference_rc3('rc3:extraction.export_clause_spans:307:50'):end + _piping_reference_rc3('rc3:extraction.export_clause_spans:307:58')], _piping_reference_rc3('rc3:extraction.export_clause_spans:307:62'))]
            elif label == 'PL-3.7':
                end = next((i for i, line in enumerate(lines) if line['search_text'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:309:87')))
                additional_scopes = [(lines[end - _piping_reference_rc3('rc3:extraction.export_clause_spans:310:50'):end + _piping_reference_rc3('rc3:extraction.export_clause_spans:310:58')], _piping_reference_rc3('rc3:extraction.export_clause_spans:310:62'))]
            else:
                additional_scopes = []
            for scope, modal in additional_scopes:
                first = scope[0]
                key = f"{label}:{first['pdf_page']}:{first['word_ordinals'][0]}"
                requirements.write(json.dumps({'id': hashlib.sha256(key.encode()).hexdigest()[:_piping_reference_rc3('rc3:extraction.export_clause_spans:317:68')], 'clause_id': first['clause_label'], 'toc_clause_id': label, 'module': module, 'modal_terms': [modal], 'subject_candidates': [], 'raw_text': ' '.join((line['search_text'] for line in scope)), 'sources': [{k: line[k] for k in ('pdf_page', 'word_ordinals', 'bbox')} for line in scope], 'status': 'unreviewed'}, ensure_ascii=False) + '\n')
            in_process_joining = False
            in_brazement_acceptance = False
            for group in sentences(requirement_lines, include_inline_requirements=True):
                raw = ' '.join((line['search_text'] for line in group))
                terms = modal_terms(raw)
                clause = group[0]['clause_label']
                charpy_temperature_note = clause == 'GR-2.1.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:353:20'))
                charpy_erratic_retest = clause == 'GR-2.1.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:355:80'))
                charpy_table_notes = clause == 'GR-2.1.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:356:77'))
                serviceability_basis = clause == 'GR-2.1.2' and raw.startswith(_piping_reference('extraction.export_clause_spans:367:79'))
                allowable_tension = clause == 'IP-2.2.6' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:338:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:338:37'), _piping_reference_rc3('rc3:extraction.export_clause_spans:338:67')))
                creep_stress_basis = clause == 'IP-2.2.7' and re.match('^\\([4-7]\\) (100|67|80)%', raw)
                strength_stress_basis = clause == 'IP-2.2.7' and raw.startswith(_piping_reference('extraction.export_clause_spans:382:80'))
                design_condition_basis = clause == 'IP-2.1.2' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:345:60')) or (clause == 'IP-2.1.3' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:347:60')))
                test_record_responsibility = clause == 'IP-10.12' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:349:85'))
                ferrite_test = clause == 'IP-10.11' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:350:71'))
                qualification_method = clause == 'IP-3.8.2' and raw.startswith(_piping_reference('extraction.export_clause_spans:397:79'))
                closure_opening_referral = clause == 'IP-3.5' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:353:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:353:51')))
                direct_branch_size = clause == 'IP-3.4.4' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:355:77'))
                external_pressure_stress = clause == 'IP-3.2.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:357:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:357:54')))
                straight_pipe_special_design = clause == 'IP-3.2.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:359:87'))
                bend_geometry = clause == 'IP-3.3.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:360:72'))
                extruded_area = clause == 'IP-3.4.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:409:72'))
                welded_branch_area = clause == 'IP-3.4.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:363:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:363:56'), _piping_reference_rc3('rc3:extraction.export_clause_spans:364:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:364:67')))
                branch_route_rule = clause == 'IP-3.4' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:368:24'), _piping_reference_rc3('rc3:extraction.export_clause_spans:368:50'), _piping_reference_rc3('rc3:extraction.export_clause_spans:368:72'), _piping_reference_rc3('rc3:extraction.export_clause_spans:369:24'))) or (clause == 'IP-3.4.1' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:373:24'), _piping_reference_rc3('rc3:extraction.export_clause_spans:373:62'))))
                partial_heat_treatment = clause == 'GR-3.6.8' and raw.startswith(_piping_reference('extraction.export_clause_spans:431:20'))
                attachment_heat_treatment = clause == 'GR-3.6.2' and raw.startswith(_piping_reference('extraction.export_clause_spans:433:84'))
                governing_weld_thickness = clause == 'GR-3.6.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:381:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:381:40'), _piping_reference_rc3('rc3:extraction.export_clause_spans:382:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:382:53')))
                dissimilar_preheat = clause == 'GR-3.5' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:384:75'))
                permanent_attachment_condition = clause == 'GR-3.4.12' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:386:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:386:61'), _piping_reference_rc3('rc3:extraction.export_clause_spans:386:90')))
                mitered_joint_condition = clause == 'GR-3.4.10' and raw.startswith(_piping_reference('extraction.export_clause_spans:446:83'))
                socket_weld_dimensions = clause == 'GR-3.4.7' and raw.startswith(_piping_reference('extraction.export_clause_spans:450:20'))
                low_stress_diameter_transition = clause == 'GR-3.4.5' and raw.startswith(_piping_reference('extraction.export_clause_spans:453:20'))
                same_size_end_sizing = clause == 'GR-3.4.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:456:20'))
                material_service_rule = clause == 'GR-2.1.4' and (group[_piping_reference_rc3('rc3:extraction.export_clause_spans:400:31')]['pdf_page'], group[_piping_reference_rc3('rc3:extraction.export_clause_spans:400:53')]['word_ordinals'][_piping_reference_rc3('rc3:extraction.export_clause_spans:400:73')]) in {_piping_reference('extraction.export_clause_spans:461:24'), _piping_reference('extraction.export_clause_spans:461:35'), _piping_reference('extraction.export_clause_spans:461:46'), _piping_reference('extraction.export_clause_spans:461:57'), *((_piping_reference_rc3('rc3:extraction.export_clause_spans:402:27'), ordinal) for ordinal in _piping_reference('extraction.export_clause_spans:462:55'))}
                role_responsibility = clause in ('GR-1.2.2', 'GR-1.2.3', 'GR-1.2.4') and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:406:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:406:51'), _piping_reference_rc3('rc3:extraction.export_clause_spans:407:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:407:33')))
                role_referral = clause in ('IP-1.2.1', 'IP-1.2.2', 'IP-1.2.3', 'IP-1.2.4') and raw == _piping_reference_rc3('rc3:extraction.export_clause_spans:410:20')
                packaged_equipment_scope = clause == 'GR-1.4' and raw.startswith(_piping_reference('extraction.export_clause_spans:475:81'))
                location_class_rule = clause == 'PL-3.2.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:414:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:414:45'), _piping_reference_rc3('rc3:extraction.export_clause_spans:414:70'), _piping_reference_rc3('rc3:extraction.export_clause_spans:415:20')))
                pressure_substantiation_method = clause == 'PL-2.2.5' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:418:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:418:39'), _piping_reference_rc3('rc3:extraction.export_clause_spans:418:75')))
                extruded_outlet_scope = clause == 'PL-2.4.2' and raw.startswith(_piping_reference('extraction.export_clause_spans:485:80'))
                extruded_outlet_area = clause == 'PL-2.4.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:422:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:422:37'), _piping_reference_rc3('rc3:extraction.export_clause_spans:422:54')))
                if clause == 'PL-3.18.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:492:60')):
                    terms = [_piping_reference_rc3('rc3:extraction.export_clause_spans:425:29'), _piping_reference_rc3('rc3:extraction.export_clause_spans:425:47')]
                if clause == 'PL-3.18.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:494:60')):
                    terms = [_piping_reference_rc3('rc3:extraction.export_clause_spans:427:29')]
                if clause == 'PL-3.18.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:496:60')):
                    terms = [_piping_reference_rc3('rc3:extraction.export_clause_spans:429:29')]
                if clause != 'PL-3.19.3' or raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:430:60'), _piping_reference_rc3('rc3:extraction.export_clause_spans:430:67'))):
                    in_process_joining = False
                elif raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:432:36')):
                    in_process_joining = True
                joining_stage = in_process_joining and re.match('^\\((?:[1-9]|10|11)\\) ', raw)
                daily_weld_sample = clause == 'PL-3.19' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:436:20'), raw)
                hardness_sample = clause == 'PL-3.19.8' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:439:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:439:40'), _piping_reference_rc3('rc3:extraction.export_clause_spans:439:58')))
                valve_spacing = clause == 'PL-3.15.1' and re.fullmatch(_piping_reference('extraction.export_clause_spans:510:20'), raw)
                if hardness_sample:
                    hardness_sample_text, sample_percent, sample_conditions = _piping_reference('extraction.export_clause_spans:514:78')[raw.split()[0]]
                if clause != 'PL-3.19.3':
                    in_brazement_acceptance = False
                elif raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:449:36')):
                    in_brazement_acceptance = True
                brazement_defect = in_brazement_acceptance and re.match('^\\([1-8]\\) ', raw)
                referral = not terms and clause.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:453:52')) and re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:454:34'), raw, re.I)
                flange_referral = not terms and clause == 'IP-5.3.10' and re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:459:34'), raw, re.I)
                joint_rule = not terms and (clause == 'IP-5.7.2' and re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:462:56'), raw, re.I) or (clause == 'IP-5.5.1' and re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:463:59'), raw, re.I)))
                listed_valve = not terms and clause == 'IP-4.1.1' and re.search(_piping_reference('extraction.export_clause_spans:546:34'), raw, re.I)
                certification_referral = not terms and clause == 'IP-6.1.5' and re.search(_piping_reference_rc3('rc3:extraction.export_clause_spans:471:34'), raw, re.I)
                listed_component = not terms and (clause == 'IP-8.2.1' and _piping_reference_rc3('rc3:extraction.export_clause_spans:474:46') in raw or (clause == 'IP-8.3' and _piping_reference('extraction.export_clause_spans:554:47') in raw))
                stress_equation = not terms and (clause == 'PL-2.6.2' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:478:55'), raw) or (clause == 'PL-2.6.3' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:479:64'))) or (clause == 'PL-2.6.4' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:480:58'), raw)) or (clause == 'PL-2.6.5' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:481:58'), raw)) or (clause == 'PL-2.6.8' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:482:64'))))
                pressure_control_rule = clause == 'PL-3.13.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:485:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:485:55'), _piping_reference_rc3('rc3:extraction.export_clause_spans:486:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:486:41')))
                pressure_control_rule = pressure_control_rule or (clause == 'PL-3.13.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:568:61'))) or (clause == 'PL-3.13.4' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:490:63')))
                pressure_control_rule = pressure_control_rule or (clause == 'PL-3.13.5' and raw.startswith(_piping_reference('extraction.export_clause_spans:574:61')))
                pressure_control_rule = pressure_control_rule or (clause == 'PL-3.13.6' and raw.startswith(_piping_reference('extraction.export_clause_spans:582:61')))
                pressure_control_rule = pressure_control_rule or (clause == 'PL-3.14' and raw.startswith(_piping_reference('extraction.export_clause_spans:590:59')))
                pressure_control_rule = pressure_control_rule or (clause == 'PL-3.17' and raw.startswith(_piping_reference('extraction.export_clause_spans:595:59')))
                conversion_requirement = clause == 'PL-3.21' and raw.startswith(_piping_reference('extraction.export_clause_spans:597:80'))
                installation_stage = clause == 'PL-3.19.1' and re.match('^\\((?:[1-9]|10)\\) ', raw)
                quality_verification = clause == 'PL-3.19.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:602:80'))
                stress_applicability = clause == 'PL-2.6.4' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:507:20'))
                public_assembly_followup = clause == 'PL-3.6.5' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:510:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:511:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:512:20')))
                pneumatic_strength_test = clause == 'PL-3.10.5' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:515:20'), _piping_reference_rc3('rc3:extraction.export_clause_spans:515:51'), _piping_reference_rc3('rc3:extraction.export_clause_spans:515:79')))
                startup_requirement = clause == 'PL-3.11.4' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:518:56'), raw) or (clause == 'PL-3.11.5' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:519:59'), raw))
                holder_clearance = clause == 'PL-3.12.3' and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_clause_spans:522:20'), raw)
                composite_wrap_rule = clause == 'GR-5.6.2' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:524:78'))
                if not (terms or composite_wrap_rule or referral or flange_referral or joint_rule or listed_valve or certification_referral or listed_component or stress_equation or stress_applicability or public_assembly_followup or holder_clearance or pressure_control_rule or pneumatic_strength_test or conversion_requirement or installation_stage or quality_verification or joining_stage or startup_requirement or brazement_defect or daily_weld_sample or hardness_sample or valve_spacing or pressure_substantiation_method or extruded_outlet_scope or extruded_outlet_area or location_class_rule or packaged_equipment_scope or role_responsibility or role_referral or material_service_rule or same_size_end_sizing or low_stress_diameter_transition or socket_weld_dimensions or mitered_joint_condition or permanent_attachment_condition or dissimilar_preheat or partial_heat_treatment or attachment_heat_treatment or governing_weld_thickness or straight_pipe_special_design or external_pressure_stress or bend_geometry or branch_route_rule or welded_branch_area or extruded_area or direct_branch_size or closure_opening_referral or qualification_method or ferrite_test or test_record_responsibility or design_condition_basis or allowable_tension or creep_stress_basis or strength_stress_basis or serviceability_basis or charpy_temperature_note or charpy_erratic_retest or charpy_table_notes or (clause == 'PL-1.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:540:66'))) or (clause == 'PL-1.3' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:541:60'), raw)) or (clause == 'GR-6.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:643:66'))) or (clause == 'GR-6.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:543:66'))) or (clause == 'GR-5.23.3' and raw.startswith(_piping_reference('extraction.export_clause_spans:651:69'))) or (clause == 'GR-5.22.4' and re.match('^\\([1-4]\\) ', raw)) or (clause == 'GR-5.22.3' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:546:69'))) or (clause == 'GR-5.20.1' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:547:63'), raw)) or (clause == 'GR-5.17' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:548:67'))) or (clause == 'GR-5.17.3' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:549:70'), _piping_reference_rc3('rc3:extraction.export_clause_spans:549:93')))) or (clause == 'GR-5.16' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:550:61'), raw)) or (clause == 'GR-5.11.1' and re.match('^\\([1-4]\\) ', raw)) or (clause == 'GR-5.11.5' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:552:63'), raw)) or (clause == 'GR-5.3.1.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:664:70'))) or (clause == 'GR-5.3.1.3' and re.match('^\\([1-5]\\) ', raw)) or (clause == 'GR-5.5' and raw.startswith(_piping_reference('extraction.export_clause_spans:670:66'))) or (clause == 'GR-5.2.5' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:557:28'), _piping_reference_rc3('rc3:extraction.export_clause_spans:557:59')))) or (clause == 'GR-5.2.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:559:68'))) or (clause == 'GR-5.2.2' and raw.startswith(_piping_reference('extraction.export_clause_spans:677:68'))) or (clause == 'GR-5.2' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:561:60'), raw)) or (clause == 'GR-4.3.2' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:563:28'), _piping_reference_rc3('rc3:extraction.export_clause_spans:563:73')))) or (clause == 'GR-4.12' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:565:67'))) or (clause == 'GR-4.10' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:567:28'), _piping_reference_rc3('rc3:extraction.export_clause_spans:567:71')))) or (clause == 'GR-4.4' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:569:67'), _piping_reference_rc3('rc3:extraction.export_clause_spans:569:84')))) or (clause == 'GR-4.3' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:570:66'))) or (clause == 'GR-4.3.1' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:571:62'), raw)) or (clause == 'GR-4.2.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:572:68'))) or (clause == 'GR-4.2.3' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:573:68'))) or (clause == 'GR-3.10' and re.match(_piping_reference_rc3('rc3:extraction.export_clause_spans:574:61'), raw)) or (clause == 'GR-3.9.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:696:68'))) or (clause == 'GR-3.8.1' and raw.startswith(_piping_reference('extraction.export_clause_spans:700:68'))) or (clause == 'GR-3.8.6' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:578:28'), _piping_reference_rc3('rc3:extraction.export_clause_spans:578:54'), _piping_reference_rc3('rc3:extraction.export_clause_spans:578:82')))) or (clause == 'GR-3.8.7' and raw.startswith(_piping_reference('extraction.export_clause_spans:706:68'))) or (clause == 'GR-3.8.5' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:581:68'))) or (clause == 'GR-3.7.1' and raw.startswith((_piping_reference_rc3('rc3:extraction.export_clause_spans:583:28'), _piping_reference_rc3('rc3:extraction.export_clause_spans:583:68'))))):
                    continue
                refs = [{k: item[k] for k in ('pdf_page', 'word_ordinals', 'bbox')} for item in group]
                if clause == 'GR-5.2.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:587:59')) and raw.endswith(' ≤'):
                    raw = raw.removesuffix(' ≤')
                    refs = refs[:-1]
                if clause == 'GR-5.2.1' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:590:59')):
                    comparator = next((item for item in lines if item['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:592:84') and item['word_ordinals'] == [_piping_reference_rc3('rc3:extraction.export_clause_spans:593:68')] and (item['search_text'] == '≤')))
                    refs.insert(1, {k: comparator[k] for k in ('pdf_page', 'word_ordinals', 'bbox')})
                    raw = raw.replace('design pressures 15200', 'design pressures ≤ 15200', 1)
                if clause == 'GR-3.10' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:596:58')):
                    group = [item for item in group if item['pdf_page'] == group[0]['pdf_page']]
                    refs = [{k: item[k] for k in ('pdf_page', 'word_ordinals', 'bbox')} for item in group]
                    raw = ' '.join((item['search_text'] for item in group))
                key = f"{label}:{refs[0]['pdf_page']}:{refs[0]['word_ordinals'][0]}"
                if clause == 'IP-3.4.2' and raw.startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:601:59')):
                    start = next((i for i, line in enumerate(group) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_clause_spans:604:67'))))
                    refs = refs[start:]
                    raw = ' '.join((line['search_text'] for line in group[start:]))
                if clause == 'GR-5.22.3' and group[0]['search_text'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:607:72'):
                    refs = refs[1:]
                    raw = ' '.join((item['search_text'] for item in group[1:]))
                if clause == 'GR-4.10' and raw.startswith(_piping_reference('extraction.export_clause_spans:741:58')):
                    continuation = refs[1]
                    key = f"{label}:{continuation['pdf_page']}:{continuation['word_ordinals'][0]}"
                if clause == 'GR-4.9' and group[0]['search_text'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:615:69'):
                    refs = refs[1:]
                    raw = ' '.join((item['search_text'] for item in group[1:]))
                if clause == 'GR-3.7' and group[0]['search_text'] == _piping_reference_rc3('rc3:extraction.export_clause_spans:619:69'):
                    refs = refs[1:]
                    raw = ' '.join((item['search_text'] for item in group[1:]))
                if clause == 'GR-3.4.5' and raw.startswith(_piping_reference('extraction.export_clause_spans:753:59')):
                    key = f"{label}:52:{next((line['word_ordinals'][0] for line in lines if line['clause_label'] == clause and line['search_text'] == _piping_reference('extraction.export_clause_spans:755:149')))}"
                requirements.write(json.dumps({'id': hashlib.sha256(key.encode()).hexdigest()[:_piping_reference_rc3('rc3:extraction.export_clause_spans:627:68')], 'clause_id': group[_piping_reference_rc3('rc3:extraction.export_clause_spans:628:39')]['clause_label'], 'toc_clause_id': label, 'module': module, 'modal_terms': terms, 'subject_candidates': sorted(set((m[_piping_reference_rc3('rc3:extraction.export_clause_spans:629:77')].lower() for m in SUBJECTS.finditer(raw)))), 'raw_text': raw, 'sources': refs, 'status': 'unreviewed', **({'candidate_kind': 'scope_boundary'} if packaged_equipment_scope else {}), **({'candidate_kind': 'role_responsibility'} if role_responsibility else {}), **({'candidate_kind': 'role_referral'} if role_referral else {}), **({'candidate_kind': 'material_service_rule'} if material_service_rule and (not terms) else {}), **({'candidate_kind': 'conditional_requirement'} if same_size_end_sizing or low_stress_diameter_transition or socket_weld_dimensions else {}), **({'holder_fence_clearance_rule': {'paragraph': f"3(b)({holder_clearance[_piping_reference_rc3('rc3:extraction.export_clause_spans:638:62')]})", 'pressure_threshold_psi': int(holder_clearance[_piping_reference_rc3('rc3:extraction.export_clause_spans:639:71')].replace(',', '')), 'minimum_clearance_ft': int(holder_clearance[_piping_reference_rc3('rc3:extraction.export_clause_spans:640:69')])}} if holder_clearance else {}), **(_piping_reference('extraction.export_clause_spans:772:23') if clause == 'PL-3.19' and raw.startswith(_piping_reference('extraction.export_clause_spans:775:65')) else {}), **({'daily_weld_sample_rule': {'location_class': int(daily_weld_sample[_piping_reference_rc3('rc3:extraction.export_clause_spans:644:64')]), 'minimum_sample_percent': int(daily_weld_sample[_piping_reference_rc3('rc3:extraction.export_clause_spans:645:72')])}} if daily_weld_sample else {}), **({'valve_spacing_rule': {'predominant_location_class': int(valve_spacing[_piping_reference_rc3('rc3:extraction.export_clause_spans:648:72')]), 'nominal_maximum_miles': int(valve_spacing[_piping_reference_rc3('rc3:extraction.export_clause_spans:649:67')])}} if valve_spacing else {}), **({'normalized_text': hardness_sample_text, 'sampling_rule': {'minimum_sample_percent': sample_percent, 'any_of': sample_conditions}} if hardness_sample else {}), **({'candidate_kind': 'construction_referral'} if referral else {}), **({'candidate_kind': 'flange_joint_referral'} if flange_referral else {}), **({'candidate_kind': 'certification_referral'} if certification_referral else {}), **({'candidate_kind': 'stress_equation'} if stress_equation else {}), **({'candidate_kind': 'stress_applicability'} if stress_applicability else {}), **({'candidate_kind': 'conditional_requirement'} if public_assembly_followup or holder_clearance or pressure_control_rule or pneumatic_strength_test or conversion_requirement or installation_stage or quality_verification or joining_stage or startup_requirement or brazement_defect or daily_weld_sample or hardness_sample or pressure_substantiation_method or extruded_outlet_scope or extruded_outlet_area or location_class_rule else {})}, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('index', type=Path)
    args = parser.parse_args()
    export(args.folder, args.index)
