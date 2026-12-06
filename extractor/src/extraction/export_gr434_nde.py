"""Extract method-specific examination references from GR-4.3.4."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from pathlib import Path
from .export_clause_review import read
METHODS = dict(zip('abcdef', ('VT', 'RT', 'UT', 'PT', 'MT', 'ET')))
ARTICLE_SUBJECTS = _piping_reference('extraction.export_gr434_nde:10:19')

def extracted_methods(folder):
    span, = (row for row in read(folder, 'clause_spans') if row['clause_id'] == 'GR-4.3')
    paragraphs = {}
    for line in span['lines']:
        if line['clause_label'] != 'GR-4.3.4':
            continue
        if (match := re.match(_piping_reference_rc3('rc3:extraction.export_gr434_nde:21:29'), line['search_text'])):
            letter = match[1]
            if letter in paragraphs:
                raise ValueError(f'Duplicate GR-4.3.4({letter})')
            paragraphs[letter] = []
        if paragraphs:
            paragraphs[next(reversed(paragraphs))].append(line)
    if tuple(paragraphs) != tuple(METHODS):
        raise ValueError('GR-4.3.4 method paragraphs are incomplete or out of order')
    records = []
    for letter, lines in paragraphs.items():
        text = ' '.join((line['search_text'] for line in lines))
        articles = re.findall(_piping_reference_rc3('rc3:extraction.export_gr434_nde:34:30'), text)
        if len(articles) != 1:
            raise ValueError(f"GR-4.3.4({letter}{_piping_reference_rc3('rc3:extraction.export_gr434_nde:36:48:f2')}")
        method = METHODS[letter]
        records.append({'method': method, 'clause_id': f'GR-4.3.4({letter})', 'pdf_page': lines[_piping_reference_rc3('rc3:extraction.export_gr434_nde:39:84')]['pdf_page'], 'standard': _piping_reference_rc3('rc3:extraction.export_gr434_nde:40:24'), 'article': int(articles[_piping_reference_rc3('rc3:extraction.export_gr434_nde:40:75')]), 'castings_clause': 'IP-2.2.8' if _piping_reference_rc3('rc3:extraction.export_gr434_nde:41:45') in text else None, 'article_subjects': list(ARTICLE_SUBJECTS[method]), 'article_role': 'general_guidelines' if method == 'ET' else 'requirements', 'individual_visual_records_required': method == 'VT', 'source_lines': lines})
    return records
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    folder = parser.parse_args().folder
    (folder / 'gr434_nde_methods.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in extracted_methods(folder))), encoding='utf-8', newline='\n')
