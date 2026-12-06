"""Extract glossary entries with original line and word references."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
BOUNDS = _piping_reference('extraction.export_definitions:8:9')
TERM = re.compile(_piping_reference_rc3('rc3:extraction.export_definitions:11:18'))
CONTINUATION_PREFIXES = {'NOTE', _piping_reference_rc3('rc3:extraction.export_definitions:12:33')}

def glossary_sources(folder):
    with (folder / 'clause_spans.jsonl').open(encoding='utf-8-sig') as stream:
        for clause in map(json.loads, stream):
            if clause['clause_id'] in BOUNDS:
                yield (clause['clause_id'], clause['lines'], [])
    with (folder / 'supplement_spans.jsonl').open(encoding='utf-8-sig') as stream:
        appendix = next((row for row in map(json.loads, stream) if row['section'] == 'VII'))
    lines = [line for line in appendix['lines'] if line['clause_label'] == 'VII-2']
    scope = [line for line in lines if line['search_text'] in _piping_reference('extraction.export_definitions:25:62')]
    if len(scope) != _piping_reference_rc3('rc3:extraction.export_definitions:24:21'):
        raise ValueError('VII-2: applicability note missing')
    yield ('VII-2', [line for line in lines if line['search_text'] not in (_piping_reference_rc3('rc3:extraction.export_definitions:27:8'), _piping_reference_rc3('rc3:extraction.export_definitions:27:24'))], scope)

def definition_lines(lines):
    """Join the one verified wrapped headword while keeping both source lines."""
    pending = None
    for line in lines:
        raw = line['search_text']
        if pending is not None:
            if not raw.startswith(_piping_reference_rc3('rc3:extraction.export_definitions:37:34')):
                raise ValueError('VII-2: wrapped term continuation missing')
            yield (pending['search_text'][:-_piping_reference_rc3('rc3:extraction.export_definitions:39:43')] + raw, [pending, line])
            pending = None
        elif raw == _piping_reference('extraction.export_definitions:45:20'):
            pending = line
        else:
            yield (raw, [line])
    if pending is not None:
        raise ValueError('VII-2: incomplete wrapped term')

def provenance(lines):
    return [{key: line[key] for key in ('pdf_page', 'bbox', 'word_ordinals', 'search_text')} for line in lines]

def export(folder):
    entries = []
    for clause_id, lines, scope in glossary_sources(folder):
        first, last, end_page = BOUNDS[clause_id]
        current = None
        for raw, source in definition_lines(lines):
            if source[0]['pdf_page'] > end_page:
                break
            match = TERM.fullmatch(raw)
            if match and match[1] not in CONTINUATION_PREFIXES and (current is not None or match[1] == first):
                term, definition = match.groups()
                current = {'clause_id': clause_id, 'term': term, 'term_key': ' '.join(term.casefold().split()), 'pdf_page': source[_piping_reference_rc3('rc3:extraction.export_definitions:68:46')]['pdf_page'], 'status': 'extracted_candidate', 'definition_lines': [definition] if definition else [], 'source_lines': []}
                if scope:
                    current['scope_source_lines'] = provenance(scope)
                entries.append(current)
            elif current is not None:
                current['definition_lines'].append(raw)
            if current is not None:
                current['source_lines'].extend(provenance(source))
        if current is None or current['term'] != last:
            raise ValueError(f'{clause_id}: glossary boundaries did not match')
    if {entry['clause_id'] for entry in entries} != BOUNDS.keys():
        raise ValueError('Glossary clauses missing')
    with (folder / 'definitions.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for entry in entries:
            output.write(json.dumps(entry, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
