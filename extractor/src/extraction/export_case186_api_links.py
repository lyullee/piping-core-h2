"""Publish the source-to-Python entry points for Code Case 186."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
import re
LINKS = _piping_reference('extraction.export_case186_api_links:8:8')
WRAPPER_BRANCHES = {'(a)': '(a)–(h)', '(d)': '(d)–(e)', '(e)': '(d)–(e)', '(f)': '(f)–(h)', '(g)': '(f)–(h)', '(h)': '(f)–(h)', '(i)(3)': '(i)(3)–(4)', '(i)(4)': '(i)(3)–(4)', '(i)(4)(-b)': '(a)–(j)'}
PARAGRAPHS = _piping_reference('extraction.export_case186_api_links:50:13')
CHILD_HEADING = re.compile(_piping_reference_rc3('rc3:extraction.export_case186_api_links:30:27'))
ADDITIONAL_SOURCES = _piping_reference('extraction.export_case186_api_links:65:21')

def child_paragraphs(clause_id, lines):
    """Keep the complete source span of each child, including its descendants."""
    headings = []
    path = []
    for index, line in enumerate(lines):
        match = CHILD_HEADING.match(line['search_text'])
        if match is None:
            continue
        label = match[1]
        depth = 1 if not label.startswith('-') else _piping_reference_rc3('rc3:extraction.export_case186_api_links:44:52') if label[1:].isalpha() else _piping_reference_rc3('rc3:extraction.export_case186_api_links:44:82')
        if depth > len(path) + 1:
            raise ValueError(f'{clause_id}: missing parent for ({label})')
        path[depth - 1:] = [label]
        child_id = clause_id + ''.join((f'({part})' for part in path))
        headings.append((index, depth, child_id))
    for position, (start, depth, child_id) in enumerate(headings):
        end = next((index for index, other_depth, _ in headings[position + 1:] if other_depth <= depth), len(lines))
        yield paragraph_record(child_id, lines[start:end])

def paragraph_record(clause_id, lines):
    pages = sorted({line['pdf_page'] for line in lines})
    if not pages or set(pages) - _piping_reference('extraction.export_case186_api_links:98:33'):
        raise ValueError(f'{clause_id}: unexpected page range')
    return {'clause_id': clause_id, 'pdf_page': pages[_piping_reference_rc3('rc3:extraction.export_case186_api_links:60:54')], 'pdf_pages': pages, 'lines': lines}

def wrapper_index(paragraphs):
    links = {label: (pages, entry) for label, pages, entry in LINKS}
    for paragraph in paragraphs:
        clause_id = paragraph['clause_id']
        branch = clause_id.removeprefix(_piping_reference_rc3('rc3:extraction.export_case186_api_links:67:40'))
        while branch:
            wrapper_scope = WRAPPER_BRANCHES.get(branch, branch)
            if wrapper_scope in links:
                break
            branch = branch.rsplit('(', 1)[0]
        else:
            raise ValueError(f'{clause_id}: no published wrapper')
        pages, entry = links[wrapper_scope]
        yield {'clause_id': clause_id, 'pdf_page': paragraph['pdf_page'], 'pdf_pages': paragraph['pdf_pages'], 'wrapper_scope': 'Case 186 ' + wrapper_scope, 'wrapper_pdf_pages': pages, 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': entry}

def requirement_index(folder, paragraphs):
    """Associate requirement candidates with each intersecting positioned clause."""
    by_line = {}
    for paragraph in paragraphs:
        for line in paragraph['lines']:
            key = (line['pdf_page'], tuple(line['bbox']))
            by_line.setdefault(key, set()).add(paragraph['clause_id'])
    with (folder / 'supplement_requirements.jsonl').open(encoding='utf-8-sig') as source:
        for row in map(json.loads, source):
            if row['section'] != 'Case 186':
                continue
            matching_sources = {}
            for location in row['sources']:
                key = (location['pdf_page'], tuple(location['bbox']))
                for clause_id in by_line.get(key, ()):
                    matching_sources.setdefault(clause_id, []).append(location)
            for clause_id, locations in sorted(matching_sources.items()):
                yield {**row, 'clause_id': clause_id, 'source_clause_id': row['clause_id'], 'matching_sources': locations}

def export(folder):
    with (folder / 'supplement_spans.jsonl').open(encoding='utf-8-sig') as source:
        lines = next((row['lines'] for row in map(json.loads, source) if row['section'] == 'Case 186'))
    paragraphs = []
    children = []
    for label, prefix, ranges in PARAGRAPHS:
        selected = [line for start, end in ranges for line in lines[start:end]]
        if not selected[0]['search_text'].startswith(prefix):
            raise ValueError(f'Case 186 ({label}): positioned heading no longer matches')
        clause_id = f'Case 186 ({label})'
        paragraphs.append(paragraph_record(clause_id, selected))
        children.extend(child_paragraphs(clause_id, selected))
    additional = [paragraph_record(label, [line for start, end in ranges for line in lines[start:end]]) for label, ranges in ADDITIONAL_SOURCES]
    for dataset, rows in (('case186_paragraphs', paragraphs), ('case186_child_paragraphs', children), ('case186_additional_sources', additional), ('case186_clause_wrappers', wrapper_index(paragraphs + children)), ('case186_clause_requirements', requirement_index(folder, paragraphs + children + additional))):
        with (folder / f'{dataset}.jsonl').open('w', encoding='utf-8', newline='\n') as output:
            for row in rows:
                output.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (folder / 'case186_api_links.jsonl').open('w', encoding='utf-8', newline='\n') as output:
        for clause, pages, entry in LINKS:
            row = {'clause_id': 'Case 186 ' + clause, 'pdf_page': min(pages), 'pdf_pages': pages, 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': entry, 'wrapper': entry}
            if clause in {'Table 1', 'Table 2'}:
                row['table_label'] = row['clause_id']
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
