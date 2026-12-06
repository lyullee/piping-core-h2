"""Build a local, lossless-source-linked extraction staging database."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import hashlib
import json
import re
import sqlite3
from pathlib import Path
import pdfplumber
from pypdf import PdfReader
SCHEMA = "\nPRAGMA foreign_keys=ON;\nCREATE TABLE document (\n  id INTEGER PRIMARY KEY CHECK (id=1), filename TEXT NOT NULL,\n  sha256 TEXT NOT NULL, edition TEXT NOT NULL, page_count INTEGER NOT NULL,\n  metadata_json TEXT NOT NULL\n);\nCREATE TABLE page (\n  pdf_page INTEGER PRIMARY KEY, printed_label TEXT, status TEXT NOT NULL,\n  width REAL NOT NULL, height REAL NOT NULL, rotation INTEGER NOT NULL,\n  image_path TEXT NOT NULL, image_sha256 TEXT NOT NULL,\n  text_stream TEXT NOT NULL, text_positioned TEXT NOT NULL,\n  search_text TEXT NOT NULL\n);\nCREATE TABLE geometry (\n  pdf_page INTEGER NOT NULL REFERENCES page, kind TEXT NOT NULL,\n  ordinal INTEGER NOT NULL, x0 REAL, top REAL, x1 REAL, bottom REAL,\n  content_json TEXT NOT NULL, PRIMARY KEY(pdf_page,kind,ordinal)\n);\nCREATE TABLE candidate (\n  id INTEGER PRIMARY KEY, pdf_page INTEGER NOT NULL REFERENCES page,\n  kind TEXT NOT NULL, native_label TEXT, x0 REAL, top REAL, x1 REAL, bottom REAL,\n  payload_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'unreviewed'\n);\nCREATE INDEX candidate_lookup ON candidate(kind,native_label,pdf_page);\nCREATE TABLE table_cell (\n  candidate_id INTEGER NOT NULL REFERENCES candidate, row_no INTEGER NOT NULL,\n  column_no INTEGER NOT NULL, raw_text TEXT, bbox_json TEXT,\n  PRIMARY KEY(candidate_id,row_no,column_no)\n);\nCREATE VIRTUAL TABLE page_search USING fts5(search_text, content='page', content_rowid='pdf_page');\n"
HEADER = re.compile(_piping_reference_rc3('rc3:extraction.build_staging:48:20'))
REFERENCE = re.compile('\\b(?:ASME|ASTM|API|CSA|ANSI|AWS|MSS|NFPA|CGA|ISO|NACE|AGA|ASNT)\\s+[A-Z0-9][A-Z0-9.-]*(?:\\s+(?:Section|Division|Article)\\s+[A-Z0-9.-]+)?')
INTERNAL = re.compile(_piping_reference_rc3('rc3:extraction.build_staging:50:22'))
NOTE = re.compile(_piping_reference_rc3('rc3:extraction.build_staging:51:18'))
GLYPH = re.compile(_piping_reference('extraction.build_staging:50:19'))
MATH = re.compile('[=≤≥±√∑]|\\s[pP]\\s(?=\\d|[A-Z])|\\b(?:eq\\.|eqs\\.)|/H\\d{4,}')
BLANKS = _piping_reference('extraction.build_staging:52:9')
PUBLISHED_SOURCE_IDENTITY = _piping_reference('extraction.build_staging:53:28')

def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), default=str)

def print_label(number):
    roman = 'i ii iii iv v vi vii viii ix x xi xii xiii xiv'.split()
    if 3 <= number <= 16:
        return roman[number - 3]
    if 17 <= number <= 258:
        return str(number - 16)
    if 259 <= number <= 268:
        return f'C-{number - 258}'
    return None

def bbox(value):
    return tuple((value.get(k) for k in ('x0', 'top', 'x1', 'bottom')))

def insert_candidate(db, number, kind, label, coords, payload):
    return db.execute('INSERT INTO candidate(pdf_page,kind,native_label,x0,top,x1,bottom,payload_json)\n           VALUES (?,?,?,?,?,?,?,?)', (number, kind, label, *coords, encode(payload))).lastrowid

def extract_page(db, output, number, positioned, stream):
    image = output / 'pages' / f'{number:03d}.png'
    positioned.to_image(resolution=150).save(image, quantize=False)
    lines = positioned.extract_text_lines(layout=False, strip=True, return_chars=False)
    words = positioned.extract_words(return_chars=False)
    source_text = positioned.extract_text(layout=True) or ''
    search_text = stream + '\n' + '\n'.join((line['text'] for line in lines))
    db.execute('INSERT INTO page VALUES (?,?,?,?,?,?,?,?,?,?,?)', (number, print_label(number), 'intentional_blank' if number in BLANKS else 'extracted', positioned.width, positioned.height, positioned.rotation, image.relative_to(output).as_posix(), hashlib.sha256(image.read_bytes()).hexdigest(), stream, source_text, search_text))
    db.execute('INSERT INTO page_search(rowid,search_text) VALUES (?,?)', (number, search_text))
    geometries = {**positioned.objects, 'word': words, 'text_line': lines, 'annotation': positioned.annots or []}
    for kind, items in geometries.items():
        db.executemany('INSERT INTO geometry VALUES (?,?,?,?,?,?,?,?)', ((number, kind, i, *bbox(item), encode(item)) for i, item in enumerate(items, 1)))
    for line in lines:
        text = line['text']
        coords = bbox(line)
        heading = HEADER.match(text)
        if heading:
            kind = {'Table': 'table_caption', 'Fig.': 'figure_caption'}.get(heading['caption'], 'clause_heading')
            insert_candidate(db, number, kind, heading['object'] or heading['clause'], coords, line)
        for match in INTERNAL.finditer(text):
            insert_candidate(db, number, 'internal_reference', match.group(), coords, line)
        for match in REFERENCE.finditer(text):
            insert_candidate(db, number, 'external_reference', match.group(), coords, line)
        if NOTE.match(text):
            insert_candidate(db, number, 'note_or_list', None, coords, line)
        if MATH.search(text):
            insert_candidate(db, number, 'formula_or_comparison', None, coords, line)
        if GLYPH.search(text):
            insert_candidate(db, number, 'unmapped_glyph', None, coords, line)
    if GLYPH.search(stream):
        insert_candidate(db, number, 'stream_glyph_review', None, (None,) * 4, {'matched_count': len(GLYPH.findall(stream))})
    if 17 <= number <= 267:
        for table in positioned.find_tables():
            table_id = insert_candidate(db, number, 'detected_grid', None, table.bbox, {'method': 'pdfplumber.lines'})
            values = table.extract()
            db.executemany('INSERT INTO table_cell VALUES (?,?,?,?,?)', ((table_id, i, j, text, encode(coords)) for i, (row, texts) in enumerate(zip(table.rows, values, strict=True)) for j, (coords, text) in enumerate(zip(row.cells, texts, strict=True))))
    positioned.close()

def validate_source(source, manifest=None):
    """Validate a supplied PDF against an explicit trusted source identity.

    The default is the project's published source identity. A different source
    needs an explicit manifest with edition, document_sha256 and page_count.
    """
    source = Path(source)
    published = PUBLISHED_SOURCE_IDENTITY
    if manifest is None:
        manifest = Path(__file__).resolve().parents[1] / 'docs/current/release_manifest.json'
    if isinstance(manifest, (str, Path)):
        manifest = json.loads(Path(manifest).read_text(encoding='utf-8-sig'))
    edition = manifest.get('edition')
    expected = manifest.get('document_sha256')
    count = manifest.get('page_count')
    if not isinstance(edition, str) or not edition.strip() or (not isinstance(expected, str)) or (re.fullmatch('[0-9a-f]{64}', expected) is None) or (type(count) is not int) or (count < 1):
        raise ValueError('Invalid trusted source identity manifest')
    if edition == published['edition'] or expected == published['document_sha256']:
        if (edition, expected, count) != (published['edition'], published['document_sha256'], published['page_count']):
            raise ValueError('Source edition/hash/page count conflicts with the published source identity')
    with source.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError(_piping_reference_rc3('rc3:extraction.build_staging:173:25'))
    reader = PdfReader(source)
    if len(reader.pages) != count:
        raise ValueError('Source PDF page count differs from the source manifest')
    return (dict(edition=edition, document_sha256=actual, page_count=count), reader)

def build(source, output, *, source_manifest=None):
    source, output = (Path(source), Path(output))
    identity, reader = validate_source(source, source_manifest)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'pages').mkdir(exist_ok=True)
    pending = output / 'staging.incomplete.sqlite'
    final = output / 'staging.sqlite'
    if pending.exists() or final.exists():
        raise FileExistsError('Choose a fresh output directory to build another snapshot')
    import logging
    logging.getLogger('pypdf').setLevel(logging.ERROR)
    with sqlite3.connect(pending) as db, pdfplumber.open(source) as pdf:
        db.executescript(SCHEMA)
        db.execute('INSERT INTO document VALUES (1,?,?,?,?,?)', (source.name, identity['document_sha256'], identity['edition'], len(pdf.pages), encode(reader.metadata)))
        for number, positioned in enumerate(pdf.pages, 1):
            extract_page(db, output, number, positioned, reader.pages[number - 1].extract_text())
            if number % 20 == 0:
                db.commit()
                print(f'{number}/{len(pdf.pages)}', flush=True)
        assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert not db.execute('PRAGMA foreign_key_check').fetchone()
        assert db.execute('SELECT COUNT(*) FROM page').fetchone() == (len(pdf.pages),)
    db.close()
    with source.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != identity['document_sha256']:
            raise ValueError('Source PDF changed during extraction; incomplete output was retained')
    pending.rename(final)
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source-manifest', type=Path)
    args = parser.parse_args()
    build(args.source, args.output, source_manifest=args.source_manifest)
