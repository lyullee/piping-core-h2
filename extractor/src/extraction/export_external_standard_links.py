"""Link extracted citations to the reference catalog in the supplied edition."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
ORGS = re.compile(_piping_reference_rc3('rc3:extraction.export_external_standard_links:11:18'))
POSITIONED_CITATIONS = _piping_reference('extraction.export_external_standard_links:10:23')
REPORT_PUBLICATIONS = _piping_reference('extraction.export_external_standard_links:19:22')
JOINED_STANDARDS = re.compile(_piping_reference_rc3('rc3:extraction.export_external_standard_links:15:4'))
BPVC_NAME = re.compile(_piping_reference_rc3('rc3:extraction.export_external_standard_links:25:23'), re.I)
BPVC = re.compile(_piping_reference_rc3('rc3:extraction.export_external_standard_links:26:18'), re.I)
DESIGNATION_SUFFIX = _piping_reference('extraction.export_external_standard_links:40:21')

def key(text):
    return re.sub(_piping_reference_rc3('rc3:extraction.export_external_standard_links:31:18'), '', text.upper())

def catalog_aliases(row):
    org = row['organization']
    designation = row['designation_candidate']
    yield (org, key(designation))
    if org == 'EJMA' and key(designation) == 'EJMASTANDARDS':
        yield (org, 'STANDARDS')
    if org == 'API' and designation.startswith(_piping_reference_rc3('rc3:extraction.export_external_standard_links:40:47')):
        yield (org, key(designation[_piping_reference_rc3('rc3:extraction.export_external_standard_links:41:35'):]))
    if designation == 'API579-1/ASMEFFS-1':
        yield ('API', key('579-1'))
        yield ('ASME', key('FFS-1'))
    if '/' in designation and org == 'ASTM':
        for alias in designation.split('/'):
            yield (org, key(alias))

def citation(text, label, occurrence=0):
    if label.startswith((_piping_reference_rc3('rc3:extraction.export_external_standard_links:51:25'), _piping_reference_rc3('rc3:extraction.export_external_standard_links:51:37'))):
        name = BPVC_NAME.search(text)
        tail = text[name.end():] if name else text.partition(_piping_reference_rc3('rc3:extraction.export_external_standard_links:53:61'))[_piping_reference_rc3('rc3:extraction.export_external_standard_links:53:69')]
        match = BPVC.match(tail)
        if match:
            return ('ASME BPVC', key('Section' + match[_piping_reference_rc3('rc3:extraction.export_external_standard_links:56:54')] + (match[_piping_reference_rc3('rc3:extraction.export_external_standard_links:56:66')] or '')), None)
        return ('ASME BPVC', None, None)
    match = ORGS.match(label)
    if not match:
        return (None, None, None)
    org = match[1]
    designation = label[match.end():].rstrip('.,)')
    suffix = DESIGNATION_SUFFIX.get((org, designation))
    if suffix:
        fragments = text.split(label)
        tail = fragments[occurrence + 1] if occurrence + 1 < len(fragments) else ''
        extra = re.match(suffix, tail)
        if extra:
            prefix = designation if (org, designation) in {('API', 'RP'), ('ASTM', 'A'), ('CSA', 'HGV'), ('ASME', 'PTC')} else ''
            designation = prefix + extra[1]
    if label == 'ASME S':
        section = BPVC.match(text.partition(_piping_reference_rc3('rc3:extraction.export_external_standard_links:74:44'))[_piping_reference_rc3('rc3:extraction.export_external_standard_links:74:52')])
        if section:
            return ('ASME BPVC', key('Section' + section[_piping_reference_rc3('rc3:extraction.export_external_standard_links:76:56')] + (section[_piping_reference_rc3('rc3:extraction.export_external_standard_links:76:70')] or '')), None)
    edition = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_external_standard_links:77:27'), designation)
    return (org, key(edition[_piping_reference_rc3('rc3:extraction.export_external_standard_links:78:28')] if edition else designation), edition[_piping_reference_rc3('rc3:extraction.export_external_standard_links:78:69')] if edition else None)

def reference_context(page, label, text):
    if page in _piping_reference('extraction.export_external_standard_links:103:15'):
        return 'publisher_directory'
    if label == 'ASTM U' and _piping_reference('extraction.export_external_standard_links:105:29') in text:
        return 'table_convention'
    if label == 'ASME B31' and (_piping_reference_rc3('rc3:extraction.export_external_standard_links:86:32') in text or _piping_reference_rc3('rc3:extraction.export_external_standard_links:86:55') in text):
        return 'committee_mention'
    if label == 'ASME B31' or (label == 'ASME B16' and _piping_reference_rc3('rc3:extraction.export_external_standard_links:88:55') in text):
        return 'standard_series'
    if page == _piping_reference_rc3('rc3:extraction.export_external_standard_links:90:15') and label == 'API 579':
        return 'superseded_designation'
    if page == _piping_reference_rc3('rc3:extraction.export_external_standard_links:92:15') and label.rstrip('.') == 'ANSI B31.3-1973' and (_piping_reference_rc3('rc3:extraction.export_external_standard_links:92:65') in text):
        return 'historical_edition'
    if page == _piping_reference_rc3('rc3:extraction.export_external_standard_links:94:15') and label == 'ASME S' and (_piping_reference_rc3('rc3:extraction.export_external_standard_links:94:44') in text):
        return 'revision_summary_heading'
    if page in _piping_reference('extraction.export_external_standard_links:117:16') and label in {'ASME C', 'ASME W', _piping_reference_rc3('rc3:extraction.export_external_standard_links:97:46'), 'ASME S', 'ASME P', _piping_reference_rc3('rc3:extraction.export_external_standard_links:98:26'), 'ASME 973-882-1717'}:
        return 'publisher_information'
    if page == _piping_reference_rc3('rc3:extraction.export_external_standard_links:100:15') and label in {'ASNT C', 'ASNT S'}:
        return 'organization_mention'
    return None
REVIEWED_CITATIONS = _piping_reference('extraction.export_external_standard_links:128:21')

def bpvc_context(db, row):
    """See the public API and extraction documentation."""
    page, top = (row['pdf_page'], row['top'])
    width, = db.execute('SELECT width FROM page WHERE pdf_page=?', (page,)).fetchone()
    words = list(db.execute("SELECT x0, top, json_extract(content_json, '$.text')\n           FROM geometry WHERE pdf_page=? AND kind='word' AND top BETWEEN ? AND ?\n           ORDER BY x0", (page, top - _piping_reference_rc3('rc3:extraction.export_external_standard_links:118:21'), top + _piping_reference_rc3('rc3:extraction.export_external_standard_links:118:32'))))
    column_words = defaultdict(list)
    for x, y, word in words:
        column_words[x >= width / _piping_reference_rc3('rc3:extraction.export_external_standard_links:122:34')].append((y, word))
    contexts = []
    for column in column_words.values():
        current = ' '.join((word for y, word in column if abs(y - top) <= _piping_reference_rc3('rc3:extraction.export_external_standard_links:125:73')))
        if not BPVC_NAME.search(current):
            continue
        next_top = min((y for y, _ in column if y >= top + _piping_reference_rc3('rc3:extraction.export_external_standard_links:128:59')), default=None)
        if next_top is not None:
            current += ' ' + ' '.join((word for y, word in column if abs(y - next_top) <= _piping_reference_rc3('rc3:extraction.export_external_standard_links:130:89')))
        contexts.append(current)
    if len(contexts) == 1 and len(BPVC_NAME.findall(contexts[0])) == 1:
        return contexts[0]
    return row['payload']['text']

def citation_candidates(db, source):
    for line in source:
        row = json.loads(line)
        if row['kind'] == 'external_reference':
            yield row
    for page, first, last, label, normalized, (start, end) in POSITIONED_CITATIONS:
        words = list(db.execute("SELECT x0, top, x1, bottom, json_extract(content_json, '$.text')\n               FROM geometry WHERE pdf_page=? AND kind='word' AND ordinal BETWEEN ? AND ?\n               ORDER BY ordinal", (page, first, last)))
        if len(words) != last - first + 1 or not (words[0][_piping_reference_rc3('rc3:extraction.export_external_standard_links:149:21')].startswith(start) and words[-1][_piping_reference_rc3('rc3:extraction.export_external_standard_links:149:56')].startswith(end)):
            raise ValueError(f'Positioned citation source changed: {label}')
        yield {'id': None, 'pdf_page': page, 'x0': min((word[_piping_reference_rc3('rc3:extraction.export_external_standard_links:153:57')] for word in words)), 'top': min((word[_piping_reference_rc3('rc3:extraction.export_external_standard_links:154:28')] for word in words)), 'x1': max((word[_piping_reference_rc3('rc3:extraction.export_external_standard_links:154:66')] for word in words)), 'bottom': max((word[_piping_reference_rc3('rc3:extraction.export_external_standard_links:155:31')] for word in words)), 'native_label': label, 'normalized_label': normalized, 'payload': {'text': label}, 'source_word': {'ordinal': first, 'offset': _piping_reference_rc3('rc3:extraction.export_external_standard_links:157:56')}}
    for page, ordinal, x0, top, x1, bottom, org, designation in db.execute("SELECT p.pdf_page, p.ordinal, p.x0, p.top, d.x1, max(p.bottom, d.bottom),\n                  json_extract(p.content_json, '$.text'),\n                  json_extract(d.content_json, '$.text')\n           FROM geometry p JOIN geometry d ON d.pdf_page=p.pdf_page AND d.kind='word'\n                AND d.ordinal=p.ordinal+1\n           WHERE p.kind='word' AND json_extract(p.content_json, '$.text') IN ('PFI', 'EJMA')\n             AND abs(p.top-d.top)<2 AND d.x0>=p.x1\n           ORDER BY p.pdf_page, p.ordinal"):
        if org == 'PFI' and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_external_standard_links:169:42'), designation) or (org == 'EJMA' and designation.lower().rstrip(':.,') == 'standards'):
            label = f"{org} {designation.rstrip(':.,')}"
            yield {'id': None, 'pdf_page': page, 'x0': x0, 'top': top, 'x1': x1, 'bottom': bottom, 'native_label': label, 'payload': {'text': label}, 'source_word': {'ordinal': ordinal, 'offset': _piping_reference_rc3('rc3:extraction.export_external_standard_links:175:62')}}
    for page, ordinal, x0, top, x1, bottom, word in db.execute("SELECT pdf_page, ordinal, x0, top, x1, bottom, json_extract(content_json, '$.text')\n           FROM geometry WHERE kind='word'\n           ORDER BY pdf_page, ordinal"):
        for match in JOINED_STANDARDS.finditer(word):
            org = match.lastgroup
            if org != 'ASTM' and _piping_reference_rc3('rc3:extraction.export_external_standard_links:184:33') <= page <= _piping_reference_rc3('rc3:extraction.export_external_standard_links:184:48'):
                continue
            if word in {'ASMEB31.12-2014', 'ASMEB31.12CASES'}:
                continue
            if re.match(_piping_reference_rc3('rc3:extraction.export_external_standard_links:188:24'), word[match.end():]):
                continue
            yield {'id': None, 'pdf_page': page, 'x0': x0, 'top': top, 'x1': x1, 'bottom': bottom, 'native_label': match[_piping_reference_rc3('rc3:extraction.export_external_standard_links:192:38')], 'payload': {'text': word}, 'source_word': {'ordinal': ordinal, 'offset': match.start()}, 'normalized_label': org + ' ' + match[_piping_reference_rc3('rc3:extraction.export_external_standard_links:194:54')][len(org):]}

def clause_lines(folder):
    by_page = defaultdict(list)
    for name in ('clause_spans', 'supplement_spans'):
        with (folder / f'{name}.jsonl').open(encoding='utf8') as stream:
            for raw in stream:
                span = json.loads(raw)
                for line in span['lines']:
                    by_page[line['pdf_page']].append(line)
    return by_page

def clause_source(row, lines):
    word = row.get('source_word')
    label = key(row['native_label'])
    matches = []
    for line in lines:
        if word:
            if word['ordinal'] not in line['word_ordinals']:
                continue
        else:
            x0, top, x1, bottom = line['bbox']
            if abs(top - row['top']) > _piping_reference_rc3('rc3:extraction.export_external_standard_links:219:39') or bottom <= row['top']:
                continue
            if min(x1, row['x1']) <= max(x0, row['x0']):
                continue
            if label not in key(line['raw_text']):
                continue
        matches.append(line)
    if len(matches) != 1:
        return (None, None)
    line = matches[0]
    return (line['clause_label'], {'pdf_page': line['pdf_page'], 'bbox': line['bbox'], 'word_ordinals': line['word_ordinals'], 'match_method': 'source_word' if word else 'positioned_line'})

def export(folder):
    catalog = json.loads((folder / 'appendix_ii_standards.json').read_text(encoding='utf-8-sig'))
    aliases = defaultdict(list)
    for i, row in enumerate(catalog, 1):
        for alias in set(catalog_aliases(row)):
            aliases[alias].append(i)
    counts = Counter()
    lines_by_page = clause_lines(folder)
    occurrences = Counter()
    with sqlite3.connect((folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro', uri=True) as db, (folder / 'candidates.jsonl').open(encoding='utf8') as source, (folder / 'external_standard_links.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in citation_candidates(db, source):
            clause_id, clause_evidence = clause_source(row, lines_by_page[row['pdf_page']])
            label, text = (row['native_label'], row['payload']['text'])
            reviewed = next((value for (page, source_label, anchor), value in REVIEWED_CITATIONS.items() if page == row['pdf_page'] and source_label == label and (anchor in text)), None)
            occurrence_key = (row['pdf_page'], row['top'], row['x0'], label)
            occurrence = occurrences[occurrence_key]
            occurrences[occurrence_key] += 1
            if label.startswith(_piping_reference_rc3('rc3:extraction.export_external_standard_links:261:32')) and row['pdf_page'] >= _piping_reference_rc3('rc3:extraction.export_external_standard_links:261:67'):
                text = bpvc_context(db, row)
            org, designation, cited_edition = citation(text, row.get('normalized_label', label), occurrence)
            if reviewed:
                org, designation, evidence_page = reviewed
            context = reference_context(row['pdf_page'], label, text)
            indexes = aliases.get((org, designation), [])
            targets = [{'catalog_row': i, 'pdf_page': catalog[i - _piping_reference_rc3('rc3:extraction.export_external_standard_links:271:56')]['pdf_page'], 'organization': catalog[i - _piping_reference_rc3('rc3:extraction.export_external_standard_links:272:42')]['organization'], 'raw_token': catalog[i - _piping_reference_rc3('rc3:extraction.export_external_standard_links:273:39')]['raw_token'], 'edition_token': catalog[i - _piping_reference_rc3('rc3:extraction.export_external_standard_links:274:43')]['edition_token_candidate'], 'edition_policy': catalog[i - _piping_reference_rc3('rc3:extraction.export_external_standard_links:275:44')]['edition_policy']} for i in indexes]
            status = 'catalog_match' if len(targets) == 1 else 'ambiguous' if targets else 'unresolved'
            edition_review_reason = None
            if len(targets) == 1 and cited_edition and (cited_edition != targets[0]['edition_token']):
                status = 'edition_review_required'
                edition_review_reason = 'appendix_edition_unprinted' if targets[0]['edition_token'] is None else 'printed_editions_differ'
            if context and (not targets):
                status = 'historical_reference' if context in {'superseded_designation', 'historical_edition'} else 'contextual_mention'
            elif org == 'ASME' and designation == 'B3112':
                status = 'source_standard_reference'
            elif reviewed and (not targets) and (org == 'ASME BPVC'):
                status = 'code_scope_reference'
            elif not targets and (not designation or org == 'ASME BPVC' or (not any((c.isdigit() for c in designation)))):
                status = 'incomplete_citation'
            counts[status] += 1
            record = {'source_candidate_id': row['id'], 'pdf_page': row['pdf_page'], 'source_word': row.get('source_word'), 'clause_id': clause_id, 'clause_evidence': clause_evidence, 'bbox': [row[k] for k in ('x0', 'top', 'x1', 'bottom')], 'native_label': label, 'organization': org, 'designation_key': designation, 'cited_edition': cited_edition, 'status': status, 'reference_context': context, 'edition_review_reason': edition_review_reason, 'reviewed_evidence_pages': sorted({row['pdf_page'], evidence_page}) if reviewed else [], 'targets': targets}
            if row['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_external_standard_links:310:34') and clause_id == 'A-2.2':
                if org == 'ASME' and designation in REPORT_PUBLICATIONS:
                    title, month, anchors = REPORT_PUBLICATIONS[designation]
                    publication_lines = [line for line in lines_by_page[_piping_reference_rc3('rc3:extraction.export_external_standard_links:314:55')] if set(anchors).intersection(line['word_ordinals'])]
                    if len(publication_lines) != _piping_reference_rc3('rc3:extraction.export_external_standard_links:317:49'):
                        raise ValueError(f'Missing publication evidence for {designation}')
                    record['cited_publication'] = {'title': title, 'publication_month': month, 'source_lines': publication_lines}
                counterpart = _piping_reference('extraction.export_external_standard_links:358:30').get((org, designation))
                if counterpart:
                    record['parallel_publication'] = {'organization': counterpart[_piping_reference_rc3('rc3:extraction.export_external_standard_links:325:52')], 'designation_key': counterpart[_piping_reference_rc3('rc3:extraction.export_external_standard_links:325:87')], 'pdf_page': _piping_reference_rc3('rc3:extraction.export_external_standard_links:326:36'), 'clause_id': 'A-2.2'}
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
    print(dict(counts))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
