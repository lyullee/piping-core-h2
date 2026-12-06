"""Export clause-to-API links for the implemented Appendix VII reviews."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
from pathlib import Path
LINKS = (('VII-1', 'leak_grades', 'review_leak_control_scope', 'review_appendix_vii_scope', {}), ('VII-3.1', 'leak_tests', 'review_survey_method_selection', 'review_appendix_vii_method_selection', {}), *((clause, 'leak_tests', entry, 'review_appendix_vii_leak_test', {'method': method}) for clause, entry, method in _piping_reference('extraction.export_appendix_vii_api_links:11:35')), ('VII-4', 'instruments', 'review_detection_instrument', 'review_appendix_vii_detection_instrument', {}), ('VII-5.1', 'leak_grades', 'review_initial_leak_classification', 'review_appendix_vii_initial_classification', {}), ('VII-5.2', 'leak_grades', 'review_initial_leak_classification', 'review_appendix_vii_initial_classification', {}), ('VII-5.3', 'leak_grades', 'review_initial_leak_classification', 'review_appendix_vii_initial_classification', {}), ('VII-5.4', 'leak_grades', 'review_leak_reevaluation', 'review_appendix_vii_reevaluation', {}), ('VII-6.2', 'leak_location', 'review_leak_location', 'review_appendix_vii_leak_location', {}), ('VII-6.1', 'leak_location', 'review_leak_location', 'review_appendix_vii_leak_location', {}), ('VII-6.3', 'leak_location', 'review_leak_location', 'review_appendix_vii_leak_location', {}))
TABLE_LINKS = _piping_reference('extraction.export_appendix_vii_api_links:30:14')

def export(folder):
    with (folder / 'appendix_review_index.jsonl').open(encoding='utf-8-sig') as source:
        clauses = [row for row in map(json.loads, source) if row['section'] == 'VII']
    rows = [{'clause_id': row['clause_id'], 'pdf_page': row['pdf_page'], 'python_module': 'extraction.api', 'class_name': 'Snapshot', 'entry_point': 'review_appendix_vii_detector_reading', 'wrapper': 'review_appendix_vii_detector_reading', 'wrapper_inputs': {}} for row in clauses if row['clause_id'] == 'VII-2']
    for root, module, entry, wrapper, inputs in LINKS:
        matching = [row for row in clauses if row['clause_id'] == root or row['clause_id'].startswith(root + '.')]
        if not matching:
            raise ValueError(f'Appendix VII source clause missing: {root}')
        for row in matching:
            rows.append({'clause_id': row['clause_id'], 'pdf_page': row['pdf_page'], 'python_module': f'b3112.app_vii_{module}', 'entry_point': entry, 'wrapper': wrapper, 'wrapper_inputs': inputs})
    with (folder / 'tables_by_label.jsonl').open(encoding='utf-8-sig') as source:
        table_pages = {}
        for row in map(json.loads, source):
            table_pages.setdefault(row['table_label'], set()).add(row['pdf_page'])
    for entry, wrapper, grades, takes_grade in TABLE_LINKS:
        for grade in grades:
            label = f'VII-5.3-{grade}'
            pages = sorted(table_pages[label])
            rows.append({'table_label': label, 'pdf_page': pages[_piping_reference_rc3('rc3:extraction.export_appendix_vii_api_links:55:56')], 'pdf_pages': pages, 'python_module': 'b3112.app_vii_leak_grades', 'entry_point': entry, 'wrapper': wrapper, 'wrapper_inputs': {'grade': grade} if takes_grade else {}})
    with (folder / 'appendix_vii_api_links.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
