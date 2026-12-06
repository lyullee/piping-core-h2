"""Index and validate source coverage for body and appendix clauses."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

def read(folder, dataset):
    with (folder / f'{dataset}.jsonl').open(encoding='utf-8-sig') as source:
        yield from map(json.loads, source)

def location_key(line):
    return (line['pdf_page'], tuple(line['word_ordinals']), tuple(line['bbox']))

def verify_requirements(folder, dataset, spans, rows, *, appendix=False):

    def scope(record):
        return record['section'] if appendix else record.get('toc_clause_id', record['clause_id'])
    locations = defaultdict(set)
    for span in read(folder, spans):
        for line in span['lines']:
            locations[scope(span), line['clause_label']].add(location_key(line))
    expected = Counter()
    for candidate in read(folder, dataset):
        label = candidate['clause_id']
        identity = (scope(candidate), label, candidate['id'])
        if expected[identity]:
            raise ValueError(f'{dataset}: duplicate requirement candidate {identity}')
        expected[identity] += 1
        if not candidate['sources'] or any((location_key(line) not in locations[identity[:_piping_reference_rc3('rc3:extraction.export_clause_review:33:89')]] for line in candidate['sources'])):
            raise ValueError(f'{dataset}: source lines outside the declared clause for {identity}')
    actual = Counter(((scope(row), row['clause_id'], candidate_id) for row in rows for candidate_id in row['requirement_candidate_ids']))
    if expected != actual:
        raise ValueError(f"{dataset}: missing links {list((expected - actual).elements())[:_piping_reference_rc3('rc3:extraction.export_clause_review:40:91')]}, extra links {list((actual - expected).elements())[:_piping_reference_rc3('rc3:extraction.export_clause_review:41:78')]}")

def citation_counts(folder):
    references = defaultdict(Counter)
    for row in read(folder, 'reference_links'):
        kind = row['inferred_target_kind']
        if kind in {'table', 'figure'}:
            references[row['clause_id']][kind] += 1
    for row in read(folder, 'equation_references'):
        references[row['clause_id']]['equation'] += 1
    return references

def review_rows(folder, references):
    requirements = defaultdict(list)
    for row in read(folder, 'requirement_candidates'):
        requirements[row['clause_id']].append(row['id'])
    seen = set()
    for section in read(folder, 'clause_spans'):
        lines_by_clause = defaultdict(list)
        for line in section['lines']:
            lines_by_clause[line['clause_label']].append(line)
        for heading in section['lines']:
            if not heading['is_heading']:
                continue
            label = heading['clause_label']
            if label in seen:
                raise ValueError(f'Duplicate body clause heading: {label}')
            seen.add(label)
            lines = lines_by_clause[label]
            yield {'clause_id': label, 'toc_clause_id': section['clause_id'], 'module': section['module'], 'pdf_page': heading['pdf_page'], 'heading_bbox': heading['bbox'], 'pdf_pages': sorted({line['pdf_page'] for line in lines}), 'source_line_count': len(lines), 'requirement_candidate_ids': requirements[label], 'citation_counts': {kind: references[label][kind] for kind in ('table', 'figure', 'equation')}}

def appendix_review_rows(folder, references):
    requirements = defaultdict(list)
    for row in read(folder, 'supplement_requirements'):
        requirements[row['section'], row['clause_id']].append(row['id'])
    for section in read(folder, 'supplement_spans'):
        name = section['section']
        headings = {line['clause_label']: line for line in section['lines'] if line['is_heading']}
        lines_by_clause = defaultdict(list)
        for line in section['lines']:
            label = line['clause_label']
            lines_by_clause[label if label in headings else name].append(line)
        for label in (name, *headings):
            lines = lines_by_clause[label]
            heading = headings.get(label)
            yield {'section': name, 'section_kind': section['section_kind'], 'publication_status': section['publication_status'], 'clause_id': label, 'module': section['module'], 'pdf_page': heading['pdf_page'] if heading else section['pdf_page_start'], 'heading_bbox': heading['bbox'] if heading else None, 'pdf_pages': sorted({line['pdf_page'] for line in lines}), 'source_line_count': len(lines), 'requirement_candidate_ids': requirements[name, label], 'citation_counts': {kind: references[label][kind] for kind in ('table', 'figure', 'equation')}}

def validated_indexes(folder):
    references = citation_counts(folder)
    body = list(review_rows(folder, references))
    appendices = list(appendix_review_rows(folder, references))
    verify_requirements(folder, 'requirement_candidates', 'clause_spans', body)
    verify_requirements(folder, 'supplement_requirements', 'supplement_spans', appendices, appendix=True)
    return {'clause_review_index': body, 'appendix_review_index': appendices}

def export(folder):
    for dataset, rows in validated_indexes(folder).items():
        with (folder / f'{dataset}.jsonl').open('w', encoding='utf-8', newline='\n') as output:
            for row in rows:
                output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
