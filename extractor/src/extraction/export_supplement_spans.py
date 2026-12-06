"""Export appendix and Code Case source spans and modal text candidates."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path
if __package__:
    from .export_clause_spans import SUBJECTS, line_ref, modal_terms, page_lines, sentences, spacing_index, text_of
else:
    from export_clause_spans import SUBJECTS, line_ref, modal_terms, page_lines, sentences, spacing_index, text_of
SECTIONS = _piping_reference('extraction.export_supplement_spans:15:11')
HEADING = re.compile(_piping_reference_rc3('rc3:extraction.export_supplement_spans:18:21'))

def section_lines(db, section, start, end, tables_by_page):
    active = section
    for page in range(start, end + 1):
        stream = db.execute('SELECT text_stream FROM page WHERE pdf_page=?', (page,)).fetchone()[0]
        spacing = spacing_index(stream)
        for column, words in page_lines(db, page):
            text = text_of(words)
            normalized = spacing.get(''.join(text.split()))
            label = None
            first = words[0]
            if len(words) > 1 and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_supplement_spans:31:47'), first['text']):
                first = words[1]
            match = HEADING.fullmatch(first['text'])
            margin = (_piping_reference_rc3('rc3:extraction.export_supplement_spans:34:22') if page % _piping_reference_rc3('rc3:extraction.export_supplement_spans:34:35') else _piping_reference_rc3('rc3:extraction.export_supplement_spans:34:42')) + _piping_reference_rc3('rc3:extraction.export_supplement_spans:34:48') * column
            if match and abs(first['x0'] - margin) <= _piping_reference_rc3('rc3:extraction.export_supplement_spans:35:55') and (match[1] == section or (section, first['text']) == ('VII', 'VIII-3.2.1')):
                label = first['text']
            elif section == 'Case 186' and re.match(_piping_reference_rc3('rc3:extraction.export_supplement_spans:38:52'), normalized or text):
                label = 'Case 186 ' + (normalized or text).split(':', 1)[0]
            if label is not None:
                active = label
            position = line_ref(page, words)
            x0, y0, x1, y1 = position['bbox']
            x, y = ((x0 + x1) / _piping_reference_rc3('rc3:extraction.export_supplement_spans:44:31'), (y0 + y1) / _piping_reference_rc3('rc3:extraction.export_supplement_spans:44:46'))
            table_labels = {table for table, (left, top, right, bottom) in tables_by_page.get(page, ()) if left <= x <= right and top <= y < bottom}
            yield {'clause_label': active, 'is_heading': label is not None, 'column': column, 'raw_text': text, 'search_text': normalized or text, 'spacing_method': 'matched_stream_line' if normalized else 'positioned_words', **position, **({'table_label': table_labels.pop()} if section == 'IX' and len(table_labels) == _piping_reference_rc3('rc3:extraction.export_supplement_spans:52:99') else {})}

def requirement(section, kind, module, group):
    raw = ' '.join((line['search_text'] for line in group))
    terms = modal_terms(raw)
    case186_rule = section == 'Case 186' and raw.startswith(_piping_reference('extraction.export_supplement_spans:66:60'))
    annealed_stress_rule = section == 'IX' and group[0].get('table_label') == 'IX-1A' and ''.join(raw.lower().split()).startswith(_piping_reference_rc3('rc3:extraction.export_supplement_spans:61:72'))
    appendix_i_rule = section == 'I' and group[0]['clause_label'] in {'I-2.1.2', 'I-3.3.1', 'I-3.5'}
    if not terms and (not case186_rule) and (not annealed_stress_rule) and (not appendix_i_rule):
        return None
    refs = [{k: item[k] for k in ('pdf_page', 'word_ordinals', 'bbox')} for item in group]
    key = f"{section}:{refs[0]['pdf_page']}:{refs[0]['word_ordinals'][0]}"
    table_labels = {line.get('table_label') for line in group}
    return {'id': hashlib.sha256(key.encode()).hexdigest()[:_piping_reference_rc3('rc3:extraction.export_supplement_spans:69:56')], 'section': section, 'section_kind': kind, 'clause_id': group[_piping_reference_rc3('rc3:extraction.export_supplement_spans:71:27')]['clause_label'], 'module': module, 'modal_terms': terms, 'subject_candidates': sorted({m[_piping_reference_rc3('rc3:extraction.export_supplement_spans:72:40')].lower() for m in SUBJECTS.finditer(raw)}), 'raw_text': raw, 'sources': refs, 'status': 'unreviewed', **({'table_label': table_labels.pop()} if len(table_labels) == _piping_reference_rc3('rc3:extraction.export_supplement_spans:74:71') and None not in table_labels else {})}

def export(folder):
    tables_by_page = {}
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        for row in map(json.loads, source):
            if row['table_label'].startswith(_piping_reference_rc3('rc3:extraction.export_supplement_spans:82:45')):
                tables_by_page.setdefault(row['pdf_page'], []).append((row['table_label'], row['bbox']))
    uri = (folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db, (folder / 'supplement_spans.jsonl').open('w', encoding='utf8', newline='\n') as document, (folder / 'supplement_requirements.jsonl').open('w', encoding='utf8', newline='\n') as requirements:
        db.row_factory = sqlite3.Row
        for section, start, end, module in SECTIONS:
            kind = 'code_case' if section == 'Case 186' else 'nonmandatory_appendix' if section in 'ABCDEF' else 'mandatory_appendix'
            lines = list(section_lines(db, section, start, end, tables_by_page))
            document.write(json.dumps({'section': section, 'section_kind': kind, 'module': module, 'pdf_page_start': start, 'pdf_page_end': end, 'publication_status': 'in_preparation' if section in {'V', 'VIII'} else 'included', 'lines': lines}, ensure_ascii=False) + '\n')
            requirement_lines = lines
            if section == 'I':
                positioned_clauses = ('I-2.1.2', 'I-3.3.1', 'I-3.5')
                for clause in positioned_clauses:
                    group = [line for line in lines if line['clause_label'] == clause]
                    if not group:
                        continue
                    entry = requirement(section, kind, module, group)
                    if entry:
                        requirements.write(json.dumps(entry, ensure_ascii=False) + '\n')
                requirement_lines = [line for line in lines if line['clause_label'] not in positioned_clauses]
            if section == 'Case 186':
                start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_supplement_spans:114:63'))))
                resume = next((i for i in range(start + _piping_reference_rc3('rc3:extraction.export_supplement_spans:115:55'), len(lines)) if lines[i]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_supplement_spans:116:68'))))
                requirement_lines = lines[:start + _piping_reference_rc3('rc3:extraction.export_supplement_spans:118:51')] + lines[resume:]
            for group in sentences(requirement_lines, include_inline_requirements=True):
                if section == 'Case 186' and group[0]['search_text'].startswith(_piping_reference_rc3('rc3:extraction.export_supplement_spans:120:80')):
                    route = requirement(section, kind, module, group[:1])
                    requirements.write(json.dumps(route, ensure_ascii=False) + '\n')
                    group = group[1:]
                if section == 'Case 186' and group[0]['search_text'].startswith(_piping_reference('extraction.export_supplement_spans:144:80')):
                    start = next((i for i, line in enumerate(lines) if line['search_text'].startswith(_piping_reference('extraction.export_supplement_spans:146:67'))))
                    group = [*lines[start:start + _piping_reference_rc3('rc3:extraction.export_supplement_spans:128:50')], *group]
                entry = requirement(section, kind, module, group)
                if entry:
                    requirements.write(json.dumps(entry, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
