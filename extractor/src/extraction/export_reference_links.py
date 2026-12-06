"""Resolve document reference candidates to typed, source-located targets."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
OBJECT = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:12:20'), re.M)
PREFIX = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:13:20'), re.I)
KINDS = {'표': 'table', '그림': 'figure'}
TABLE_FAMILIES = {'IX-1': ('IX-1A', 'IX-1B'), 'IX-3': ('IX-3A', 'IX-3B'), 'IX-5': ('IX-5A', 'IX-5B', 'IX-5C')}
APPENDIX_REFERENCE = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:20:32'))
JOINED_APPENDIX_REFERENCE = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:22:4'))
NUMBERED_APPENDIX_REFERENCE = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:23:41'))
EXTERNAL_APPENDIX_PAGES = _piping_reference('extraction.export_reference_links:23:26')
JOINED_REFERENCE = re.compile(_piping_reference_rc3('rc3:extraction.export_reference_links:27:4'), re.IGNORECASE)

def read(folder, name):
    with (folder / name).open(encoding='utf8') as stream:
        for line in stream:
            yield json.loads(line)

def target_index(folder, index):
    targets = defaultdict(dict)

    def add(label, kind, page, bbox=None):
        key = (kind, page)
        if key not in targets[label] or bbox is not None:
            targets[label][key] = {'kind': kind, 'native_label': label, 'pdf_page': page, 'bbox': bbox}
    for name in ('clause_spans.jsonl', 'supplement_spans.jsonl'):
        for section in read(folder, name):
            if name == 'supplement_spans.jsonl' and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_reference_links:50:65'), section['section']):
                add(f"Appendix {section['section']}", 'appendix', section['lines'][0]['pdf_page'])
            for line in section['lines']:
                if line['is_heading']:
                    add(line['clause_label'], 'clause', line['pdf_page'], line['bbox'])
    toc = index.read_text(encoding='utf-8-sig')
    for chapter, page in re.findall(_piping_reference_rc3('rc3:extraction.export_reference_links:56:36'), toc):
        add(chapter, 'chapter', int(page))
    for match in re.finditer(_piping_reference_rc3('rc3:extraction.export_reference_links:58:29'), toc):
        for label in match[_piping_reference_rc3('rc3:extraction.export_reference_links:59:27')].split(', '):
            if re.fullmatch(_piping_reference_rc3('rc3:extraction.export_reference_links:60:28'), label):
                if not targets.get(label):
                    add(label, 'clause', int(match[1]))
    for kind, label, page in OBJECT.findall(toc):
        add(label, KINDS[kind], int(page))
    table_fragments = defaultdict(list)
    for fragment in read(folder, 'tables_by_label.jsonl'):
        label = fragment['table_label']
        if not label.startswith((_piping_reference_rc3('rc3:extraction.export_reference_links:68:33'), _piping_reference_rc3('rc3:extraction.export_reference_links:68:45'))):
            table_fragments[label].append({key: fragment[key] for key in ('pdf_page', 'bbox', 'region_method', 'label_anchors')})
    for label, fragments in table_fragments.items():
        primary = min(fragments, key=lambda fragment: fragment['pdf_page'])
        if not any((kind == 'table' for kind, _ in targets[label])):
            add(label, 'table', primary['pdf_page'], primary['bbox'])
        for (kind, _), target in targets[label].items():
            if kind == 'table':
                target['table_label'] = label
                target['table_fragments'] = fragments
    for candidate in read(folder, 'candidates.jsonl'):
        label = candidate['native_label']
        if candidate['kind'] == 'figure_caption' and label and label[0].isalpha():
            if not any((k == 'figure' for k, _ in targets[label])):
                add(label, 'figure', candidate['pdf_page'], [candidate[k] for k in ('x0', 'top', 'x1', 'bottom')])
    for figure in read(folder, 'figure_index.jsonl'):
        label = figure['figure_id']
        if not any((kind == 'figure' for kind, _ in targets[label])):
            add(label, 'figure', figure['pdf_page'])
        for (kind, _), target in targets[label].items():
            if kind == 'figure':
                target['figure_id'] = label
                target['figure_occurrences'] = figure['occurrences']
    return targets

def classify(text, label):
    for match in re.finditer(f"{_piping_reference_rc3('rc3:extraction.export_reference_links:97:32:f0')}{re.escape(label)}{_piping_reference_rc3('rc3:extraction.export_reference_links:97:60:f2')}", text):
        prefix = PREFIX.search(text[:match.start()])
        if prefix:
            value = prefix['kind'].lower()
            if value.startswith(_piping_reference_rc3('rc3:extraction.export_reference_links:101:32')):
                return 'chapter'
            return 'table' if value.startswith(_piping_reference_rc3('rc3:extraction.export_reference_links:103:47')) else 'figure' if value.startswith(_piping_reference_rc3('rc3:extraction.export_reference_links:103:90')) else 'clause'
    return None

def reviewed_context(page, label, text):
    if page in _piping_reference('extraction.export_reference_links:125:15') and text.startswith(label + ' '):
        return ('figure' if page == _piping_reference_rc3('rc3:extraction.export_reference_links:109:36') else 'table', None)
    if page == _piping_reference_rc3('rc3:extraction.export_reference_links:110:15') and label in {'IX-2', 'IX-4'} and text.startswith(label + _piping_reference_rc3('rc3:extraction.export_reference_links:110:77')):
        return ('clause', None)
    if page in range(_piping_reference_rc3('rc3:extraction.export_reference_links:112:21'), _piping_reference_rc3('rc3:extraction.export_reference_links:112:26')) and text.strip() == f"C-{page - _piping_reference_rc3('rc3:extraction.export_reference_links:112:63')}" == label:
        return (None, 'printed_page_label')
    if page == _piping_reference_rc3('rc3:extraction.export_reference_links:114:15') and label == 'A-286':
        return (None, 'material_designation')
    if page == _piping_reference_rc3('rc3:extraction.export_reference_links:116:16') and label in {'B-1E', 'B-2B', 'B-3E'} or (page == _piping_reference_rc3('rc3:extraction.export_reference_links:117:23') and label in {'A-1T', 'B-1T', 'A-2A', 'A-3T', 'B-3T', 'A-4O'}):
        return (None, 'table_row_marker')
    return (None, None)

def source_role(page, inferred_kind):
    if inferred_kind in {'table', 'figure'} and _piping_reference_rc3('rc3:extraction.export_reference_links:123:48') <= page <= _piping_reference_rc3('rc3:extraction.export_reference_links:123:61'):
        return 'contents'
    if inferred_kind in {'table', 'figure'} and page == _piping_reference_rc3('rc3:extraction.export_reference_links:125:56'):
        return 'edition_changes'
    return None

def reference_candidates(folder):
    candidates = defaultdict(list)
    for candidate in read(folder, 'candidates.jsonl'):
        if candidate['kind'] in ('internal_reference', 'external_reference'):
            candidates[candidate['pdf_page']].append(candidate)
    uri = (folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        yield from appendix_candidates(folder, db)
        for page, items in candidates.items():
            occurrence_offsets = Counter()
            words = db.execute("SELECT ordinal, x0, top, x1, bottom, json_extract(content_json,'$.text')\n                   FROM geometry WHERE kind='word' AND pdf_page=? ORDER BY ordinal", (page,)).fetchall()
            for candidate in items:
                label = candidate['native_label']
                if candidate['kind'] == 'internal_reference':
                    pattern = re.compile(f"{_piping_reference_rc3('rc3:extraction.export_reference_links:149:44:f0')}{re.escape(label)}{_piping_reference_rc3('rc3:extraction.export_reference_links:149:72:f2')}")
                    matches = [(ordinal, [x0, top, x1, bottom], match.start()) for ordinal, x0, top, x1, bottom, text in words if candidate['top'] <= (top + bottom) / _piping_reference_rc3('rc3:extraction.export_reference_links:152:71') <= candidate['bottom'] and candidate['x0'] <= (x0 + x1) / _piping_reference_rc3('rc3:extraction.export_reference_links:153:66') <= candidate['x1'] for match in pattern.finditer(text)]
                    if page == _piping_reference_rc3('rc3:extraction.export_reference_links:155:31') and label == 'IX-3' and (len(matches) == _piping_reference_rc3('rc3:extraction.export_reference_links:155:75')):
                        if [match[0] for match in matches] != _piping_reference('extraction.export_reference_links:174:62'):
                            raise ValueError('Unexpected anchors for the IX-3 heading')
                        position = occurrence_offsets[label]
                        occurrence_offsets[label] += 1
                        matches = matches[position:position + 1]
                        if position == 0:
                            candidate['target_kind'] = 'clause'
                    if len(matches) == 1:
                        ordinal, bbox, offset = matches[0]
                        candidate['source_word'] = {'ordinal': ordinal, 'offset': offset}
                        candidate['source_word_bbox'] = bbox
                yield candidate
        for page, ordinal, x0, top, x1, bottom, text in db.execute("SELECT pdf_page, ordinal, x0, top, x1, bottom, json_extract(content_json,'$.text')\n               FROM geometry WHERE kind='word' ORDER BY pdf_page, ordinal"):
            for match in JOINED_REFERENCE.finditer(text):
                label = match['label'].upper()
                yield {'id': None, 'kind': 'internal_reference', 'native_label': label, 'pdf_page': page, 'x0': x0, 'top': top, 'x1': x1, 'bottom': bottom, 'payload': {'text': f"{match['prefix']} {label}"}, 'source_text': text, 'source_word': {'ordinal': ordinal, 'offset': match.start('label')}, 'source_word_bbox': [x0, top, x1, bottom]}

def appendix_candidates(folder, db):
    words = {}
    seen = set()
    for name in ('clause_spans.jsonl', 'supplement_spans.jsonl'):
        for section in read(folder, name):
            for line in section['lines']:
                if line['is_heading']:
                    continue
                text = line['search_text']
                page = line['pdf_page']
                matches = sorted([*APPENDIX_REFERENCE.finditer(text), *NUMBERED_APPENDIX_REFERENCE.finditer(text), *JOINED_APPENDIX_REFERENCE.finditer(text)], key=lambda match: match.start())
                for occurrence, match in enumerate(matches):
                    appendix = match[1]
                    key = (page, tuple(line['word_ordinals']), match.start())
                    if key in seen:
                        continue
                    seen.add(key)
                    if page not in words:
                        words[page] = dict(db.execute("SELECT ordinal, json_extract(content_json, '$.text') FROM geometry\n                               WHERE kind='word' AND pdf_page=?", (page,)))
                    anchors = [(ordinal, found.start()) for ordinal in line['word_ordinals'] for found in re.finditer(_piping_reference_rc3('rc3:extraction.export_reference_links:211:56'), words[page][ordinal])]
                    source_word = None
                    if len(anchors) == len(matches):
                        ordinal, offset = anchors[occurrence]
                        source_word = {'ordinal': ordinal, 'offset': offset}
                    external = EXTERNAL_APPENDIX_PAGES.get((page, appendix))
                    x0, top, x1, bottom = line['bbox']
                    yield {'id': None, 'kind': 'internal_reference', 'native_label': f'Appendix {appendix}', 'pdf_page': page, 'x0': x0, 'top': top, 'x1': x1, 'bottom': bottom, 'payload': {'text': text}, 'target_kind': 'appendix', 'source_word': source_word, 'appendix_external': external}

def source_line_index(folder):
    pages = defaultdict(list)
    for name in ('clause_spans.jsonl', 'supplement_spans.jsonl'):
        for section in read(folder, name):
            for line in section['lines']:
                label = line['clause_label'] or section.get('clause_id')
                if label and line['bbox']:
                    pages[line['pdf_page']].append((label, line['bbox']))
    return pages

def source_clause(lines, bbox):
    x0, top, x1, bottom = bbox
    x, y = ((x0 + x1) / _piping_reference_rc3('rc3:extraction.export_reference_links:239:23'), (top + bottom) / _piping_reference_rc3('rc3:extraction.export_reference_links:239:43'))
    labels = {label for label, (left, upper, right, lower) in lines if left <= x <= right and upper <= y <= lower}
    return next(iter(labels)) if len(labels) == 1 else None

def export(folder, index):
    targets = target_index(folder, index)
    source_lines = source_line_index(folder)
    records = []
    positioned = defaultdict(list)
    with (folder / 'reference_links.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for candidate in reference_candidates(folder):
            kind = candidate['kind']
            label = candidate['native_label']
            page = candidate['pdf_page']
            text = candidate['payload']['text']
            inferred_kind = classify(text, label) if kind == 'internal_reference' else None
            inferred_kind = candidate.get('target_kind', inferred_kind)
            reviewed_kind, context = reviewed_context(page, label, text) if kind == 'internal_reference' else (None, None)
            available = list(targets.get(label, {}).values())
            if reviewed_kind and any((v['kind'] == reviewed_kind for v in available)):
                inferred_kind = reviewed_kind
            if inferred_kind is None and len(available) > 1 and re.search(f"{_piping_reference_rc3('rc3:extraction.export_reference_links:263:19:f0')}{re.escape(label)}{_piping_reference_rc3('rc3:extraction.export_reference_links:263:47:f2')}", text, re.I) and any((v['kind'] == 'figure' for v in available)):
                inferred_kind = 'figure'
            choices = [v for v in available if inferred_kind is None or v['kind'] == inferred_kind]
            external_document = None
            if candidate.get('appendix_external'):
                organization, designation = candidate['appendix_external']
                external_document = {'organization': organization, 'designation': designation, 'appendix': label.removeprefix(_piping_reference_rc3('rc3:extraction.export_reference_links:271:68'))}
                choices = []
                status = 'external_document_target'
            elif kind == 'external_reference':
                status = 'source_edition_label' if label == 'ASME B31.12-2014' else 'external_candidate'
            elif context:
                status = 'contextual_mention'
            elif len(choices) == 1:
                status = 'label_match'
            elif choices:
                status = 'ambiguous'
            elif inferred_kind == 'table' and label in TABLE_FAMILIES:
                choices = [{**target, 'native_label': member} for member in TABLE_FAMILIES[label] for target in targets.get(member, {}).values() if target['kind'] == 'table']
                status = 'table_family_match' if {choice['native_label'] for choice in choices} == set(TABLE_FAMILIES[label]) else 'unresolved'
            elif inferred_kind == 'table' and label == 'E-1' and (page in _piping_reference('extraction.export_reference_links:310:73')):
                status = 'external_document_target'
                external_document = {'organization': 'ASME', 'designation': 'B31.8', 'appendix': 'E'}
            else:
                status = 'unresolved'
            review = None
            if status == 'unresolved' and page == _piping_reference_rc3('rc3:extraction.export_reference_links:299:50') and (label in {'IP-10.5.5', 'IP-10.5.10'}):
                review = {'reason': 'printed_clause_missing', 'related_labels': ['IP-10.4.5.6'] if label == 'IP-10.5.5' else ['IP-10.12'], 'evidence_pages': _piping_reference('extraction.export_reference_links:320:38') if label == 'IP-10.5.5' else _piping_reference('extraction.export_reference_links:320:78')}
            elif status == 'unresolved' and page in _piping_reference('extraction.export_reference_links:322:53') and (label == 'PL-3.7.1') and ('PL-3.7.1(e)(2)' in candidate.get('source_text', text)):
                review = {'reason': 'printed_table_label_missing', 'printed_label': 'PL-3.7.1(e)(2)', 'related_labels': ['PL-3.7.1-5', 'PL-3.7.1-6'], 'evidence_pages': [_piping_reference_rc3('rc3:extraction.export_reference_links:311:39'), page]}
            if review:
                status = 'printed_reference_review'
            bbox = [candidate[k] for k in ('x0', 'top', 'x1', 'bottom')]
            word_bbox = candidate.get('source_word_bbox')
            record = {'source_candidate_id': candidate['id'], 'pdf_page': page, 'native_label': label, 'clause_id': source_clause(source_lines[page], word_bbox or bbox), 'source_word_bbox': word_bbox, 'source_word': candidate.get('source_word'), 'inferred_target_kind': inferred_kind, 'status': status, 'targets': choices, 'external_document': external_document, 'reference_context': context, 'source_role': source_role(page, inferred_kind), 'review': review, 'source_bbox': bbox}
            word = record['source_word']
            if word:
                key = (page, word['ordinal'], word['offset'], label)
                for previous in positioned[key]:
                    if merge_reference_occurrence(previous, record):
                        break
                else:
                    positioned[key].append(record)
                    records.append(record)
            else:
                records.append(record)
        for record in records:
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
    counts = Counter((record['status'] for record in records))
    print(dict(counts))

def merge_reference_occurrence(previous, record):
    """Merge compatible evidence for one occurrence without discarding source provenance."""
    provenance_fields = {'source_candidate_id', 'source_bbox', 'inferred_target_kind'}
    if any((previous[key] != record[key] for key in record.keys() - provenance_fields)):
        return False
    old_kind = previous['inferred_target_kind']
    new_kind = record['inferred_target_kind']
    if old_kind is not None and new_kind is not None and (old_kind != new_kind):
        return False
    old_id = previous['source_candidate_id']
    new_id = record['source_candidate_id']
    if old_id is not None and new_id is not None and (old_id != new_id):
        return False
    if old_id is None and new_id is not None:
        previous['source_candidate_id'] = new_id
        previous['source_bbox'] = record['source_bbox']
    previous['inferred_target_kind'] = old_kind or new_kind
    return True
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('index', type=Path)
    args = parser.parse_args()
    export(args.folder, args.index)
