"""Publish the GR-3.10 test routes and their positioned evidence."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
from b3112.gr310_testing import TEST_REQUIREMENTS, RELATED_TEST_APIS
from .export_clause_review import read
STANDARD_KEYS = _piping_reference('extraction.export_gr310_testing:10:16')
PART_REFERENCES = _piping_reference('extraction.export_gr310_testing:18:18')

def extracted_test_routes(folder):
    catalog = json.loads((folder / 'appendix_ii_standards.json').read_text(encoding='utf-8-sig'))
    span, = (row for row in read(folder, 'clause_spans') if row['clause_id'] == 'GR-3.10')
    paragraphs = {}
    preamble = []
    current = None
    for line in span['lines']:
        if line['pdf_page'] != span['heading_source']['pdf_page']:
            continue
        if (match := re.match(_piping_reference_rc3('rc3:extraction.export_gr310_testing:29:29'), line['search_text'])):
            current = match[1]
            if current in paragraphs:
                raise ValueError(f'Duplicate GR-3.10 paragraph ({current})')
            paragraphs[current] = []
        if current is not None:
            paragraphs[current].append(line)
        else:
            preamble.append(line)
    if set(paragraphs) != {letter for letter, _ in TEST_REQUIREMENTS.values()}:
        raise ValueError('GR-3.10 test routes differ from source paragraphs')
    records = []
    wanted = {label for labels in PART_REFERENCES.values() for label in labels}
    headings = {}
    for section in read(folder, 'clause_spans'):
        for line in section['lines']:
            label = line['clause_label']
            if label in wanted and line['is_heading']:
                if label in headings:
                    raise ValueError(f'Duplicate heading for related test clause {label}')
                headings[label] = line
    if headings.keys() != wanted:
        raise ValueError(f'Missing related test clauses: {sorted(wanted - headings.keys())}')
    for kind, (letter, fields) in TEST_REQUIREMENTS.items():
        lines = paragraphs[letter]
        text = ' '.join((line['search_text'] for line in lines))
        standards = list(dict.fromkeys(re.findall('|'.join(map(re.escape, STANDARD_KEYS)), text)))
        standard_evidence = []
        for citation in standards:
            organization, designation = STANDARD_KEYS[citation]
            matches = [row for row in catalog if row['organization'] == organization and ''.join(row['designation_candidate'].split()).upper() == designation]
            standard_evidence.append({'citation': citation, 'organization': organization, 'designation_key': designation, 'status': 'catalog_match' if matches else 'unresolved', 'appendix_ii_records': matches})
        records.append({'test_kind': kind, 'clause_id': f'GR-3.10({letter})', 'pdf_page': lines[_piping_reference_rc3('rc3:extraction.export_gr310_testing:66:42')]['pdf_page'], 'evidence_fields': list(fields), 'cited_standards': standards, 'standard_evidence': standard_evidence, 'part_reference_evidence': {'parts': ['IP', 'PL'], 'engineering_design_referenced': True, 'source_lines': preamble if kind in {'qualification_mechanical', 'qualification_metallurgical'} else lines, 'specific_clause_mapping_status': 'related_clauses_linked' if kind in PART_REFERENCES else 'no_specific_clause_mapped'}, 'related_part_clauses': [{'clause_id': label, 'pdf_page': headings[label]['pdf_page'], 'heading_source': headings[label]} for label in PART_REFERENCES.get(kind, ())], 'related_python_apis': [{'clause_id': label, 'module': f'b3112.{module}', 'entry_point': function} for label, module, function in RELATED_TEST_APIS.get(kind, ())], 'source_lines': lines})
    return records
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    (folder / 'gr310_test_routes.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in extracted_test_routes(folder))), encoding='utf-8', newline='\n')
