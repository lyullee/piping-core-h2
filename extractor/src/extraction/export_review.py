"""Export source-linked candidates and page images for engineering review."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
import argparse
import json
import sqlite3
from pathlib import Path
from export_table_fragments import TABLE_PAGES

def export(folder):
    database = folder / 'staging.sqlite'
    with sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        document = dict(db.execute('SELECT * FROM document').fetchone())
        document['metadata'] = json.loads(document.pop('metadata_json'))
        counts = {}
        for table in ('page', 'geometry', 'candidate', 'table_cell'):
            counts[table] = db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        manifest = {'document': document, 'counts': counts, 'candidate_kinds': dict(db.execute('SELECT kind,COUNT(*) FROM candidate GROUP BY kind')), 'geometry_kinds': dict(db.execute('SELECT kind,COUNT(*) FROM geometry GROUP BY kind')), 'review_status': 'raw_extraction', 'coordinate_system': 'PDF points, x from left and y from top', 'page_images_dpi': _piping_reference_rc3('rc3:extraction.export_review:26:31'), 'table_fragment_pages': len({n for _, a, b in TABLE_PAGES for n in range(a, b + _piping_reference_rc3('rc3:extraction.export_review:27:92'))}), 'intentional_blank_pages': [row[_piping_reference_rc3('rc3:extraction.export_review:28:44')] for row in db.execute('SELECT pdf_page FROM page WHERE status=? ORDER BY pdf_page', ('intentional_blank',))], 'status_by_object': {'raw_capture': 'complete_by_page', 'semantic_verification': 'pending'}}
        (folder / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=_piping_reference_rc3('rc3:extraction.export_review:33:94')) + '\n', encoding='utf8')
        with (folder / 'pages.jsonl').open('w', encoding='utf8', newline='\n') as output:
            for row in db.execute('SELECT pdf_page,printed_label,status,image_path,image_sha256,text_stream,text_positioned FROM page ORDER BY pdf_page'):
                output.write(json.dumps(dict(row), ensure_ascii=False) + '\n')
        with (folder / 'candidates.jsonl').open('w', encoding='utf8', newline='\n') as output:
            for row in db.execute('SELECT * FROM candidate ORDER BY pdf_page,id'):
                item = dict(row)
                item['payload'] = json.loads(item.pop('payload_json'))
                output.write(json.dumps(item, ensure_ascii=False) + '\n')
        with (folder / 'detected_grid_cells.jsonl').open('w', encoding='utf8', newline='\n') as output:
            for row in db.execute('SELECT c.pdf_page,c.status,t.* FROM table_cell t\n                                     JOIN candidate c ON c.id=t.candidate_id\n                                     ORDER BY c.pdf_page,c.id,t.row_no,t.column_no'):
                item = dict(row)
                item['bbox'] = json.loads(item.pop('bbox_json'))
                output.write(json.dumps(item, ensure_ascii=False) + '\n')
        print(json.dumps(manifest, ensure_ascii=False))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
