"""Index mathematical source regions, preserving original font glyphs and coordinates."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from pypdf import PdfReader
MATH_FONT = re.compile(_piping_reference_rc3('rc3:extraction.export_math_regions:14:23'), re.I)
GLYPH_MAP = _piping_reference('extraction.export_math_regions:13:12')
PDF_GLYPH_MAP = _piping_reference('extraction.export_math_regions:19:16')
REVIEWED_FRACTIONS = {_piping_reference('extraction.export_math_regions:51:4'): (_piping_reference('extraction.export_math_regions:51:20'), tuple(range(_piping_reference('extraction.export_math_regions:51:46'), _piping_reference('extraction.export_math_regions:51:52'))), _piping_reference('extraction.export_math_regions:51:60')), _piping_reference('extraction.export_math_regions:52:4'): (_piping_reference('extraction.export_math_regions:52:20'), tuple(range(_piping_reference('extraction.export_math_regions:52:46'), _piping_reference('extraction.export_math_regions:52:52'))), _piping_reference('extraction.export_math_regions:52:60')), _piping_reference('extraction.export_math_regions:53:4'): (_piping_reference('extraction.export_math_regions:53:20'), tuple(range(_piping_reference('extraction.export_math_regions:53:44'), _piping_reference('extraction.export_math_regions:53:49'))), _piping_reference('extraction.export_math_regions:53:56')), _piping_reference('extraction.export_math_regions:54:4'): (tuple(range(_piping_reference('extraction.export_math_regions:54:32'), _piping_reference('extraction.export_math_regions:54:37'))), tuple(range(_piping_reference('extraction.export_math_regions:54:56'), _piping_reference('extraction.export_math_regions:54:61'))), _piping_reference('extraction.export_math_regions:54:68')), _piping_reference('extraction.export_math_regions:55:4'): (tuple(range(_piping_reference('extraction.export_math_regions:55:32'), _piping_reference('extraction.export_math_regions:55:37'))), tuple(range(_piping_reference('extraction.export_math_regions:55:56'), _piping_reference('extraction.export_math_regions:55:61'))), _piping_reference('extraction.export_math_regions:55:68')), _piping_reference('extraction.export_math_regions:56:4'): (tuple(range(_piping_reference('extraction.export_math_regions:56:32'), _piping_reference('extraction.export_math_regions:56:38'))), _piping_reference('extraction.export_math_regions:56:46'), _piping_reference('extraction.export_math_regions:56:60')), _piping_reference('extraction.export_math_regions:57:4'): (_piping_reference('extraction.export_math_regions:57:20'), tuple(range(_piping_reference('extraction.export_math_regions:57:52'), _piping_reference('extraction.export_math_regions:57:58'))), _piping_reference('extraction.export_math_regions:57:66')), _piping_reference('extraction.export_math_regions:58:4'): (tuple(range(_piping_reference('extraction.export_math_regions:58:33'), _piping_reference('extraction.export_math_regions:58:39'))), _piping_reference('extraction.export_math_regions:58:47'), _piping_reference('extraction.export_math_regions:58:61')), _piping_reference('extraction.export_math_regions:59:4'): (tuple(range(_piping_reference('extraction.export_math_regions:59:33'), _piping_reference('extraction.export_math_regions:59:39'))), tuple(range(_piping_reference('extraction.export_math_regions:59:59'), _piping_reference('extraction.export_math_regions:59:65'))), _piping_reference('extraction.export_math_regions:60:20')), _piping_reference('extraction.export_math_regions:61:4'): (tuple(range(_piping_reference('extraction.export_math_regions:61:32'), _piping_reference('extraction.export_math_regions:61:37'))), _piping_reference('extraction.export_math_regions:61:44'), _piping_reference('extraction.export_math_regions:61:56')), _piping_reference('extraction.export_math_regions:62:4'): (_piping_reference('extraction.export_math_regions:62:20'), tuple(range(_piping_reference('extraction.export_math_regions:62:49'), _piping_reference('extraction.export_math_regions:62:54'))), _piping_reference('extraction.export_math_regions:62:61')), _piping_reference('extraction.export_math_regions:63:4'): ((_piping_reference('extraction.export_math_regions:63:20'),), tuple(range(_piping_reference('extraction.export_math_regions:63:40'), _piping_reference('extraction.export_math_regions:63:46'))), ()), _piping_reference('extraction.export_math_regions:64:4'): _piping_reference('extraction.export_math_regions:64:18'), _piping_reference('extraction.export_math_regions:65:4'): (_piping_reference('extraction.export_math_regions:65:21'), tuple(range(_piping_reference('extraction.export_math_regions:65:47'), _piping_reference('extraction.export_math_regions:65:53'))), _piping_reference('extraction.export_math_regions:65:61')), _piping_reference('extraction.export_math_regions:66:4'): (_piping_reference('extraction.export_math_regions:66:21'), tuple(range(_piping_reference('extraction.export_math_regions:66:47'), _piping_reference('extraction.export_math_regions:66:53'))), ()), _piping_reference('extraction.export_math_regions:67:4'): (tuple(range(_piping_reference('extraction.export_math_regions:67:33'), _piping_reference('extraction.export_math_regions:67:38'))), (_piping_reference('extraction.export_math_regions:67:46'),), _piping_reference('extraction.export_math_regions:67:53')), _piping_reference('extraction.export_math_regions:68:4'): (tuple(range(_piping_reference('extraction.export_math_regions:68:33'), _piping_reference('extraction.export_math_regions:68:38'))), (_piping_reference('extraction.export_math_regions:68:46'),), _piping_reference('extraction.export_math_regions:68:53')), _piping_reference('extraction.export_math_regions:69:4'): (tuple(range(_piping_reference('extraction.export_math_regions:69:33'), _piping_reference('extraction.export_math_regions:69:38'))), _piping_reference('extraction.export_math_regions:69:45'), _piping_reference('extraction.export_math_regions:70:20')), _piping_reference('extraction.export_math_regions:71:4'): _piping_reference('extraction.export_math_regions:71:20'), _piping_reference('extraction.export_math_regions:72:4'): _piping_reference('extraction.export_math_regions:72:20'), _piping_reference('extraction.export_math_regions:73:4'): (tuple(range(_piping_reference('extraction.export_math_regions:73:33'), _piping_reference('extraction.export_math_regions:73:38'))), tuple(range(_piping_reference('extraction.export_math_regions:73:57'), _piping_reference('extraction.export_math_regions:73:62'))), _piping_reference('extraction.export_math_regions:73:69'))}
REVIEWED_RADICALS = {_piping_reference('extraction.export_math_regions:76:4'): (_piping_reference('extraction.export_math_regions:76:20'), tuple(range(_piping_reference('extraction.export_math_regions:76:38'), _piping_reference('extraction.export_math_regions:76:44')))), _piping_reference('extraction.export_math_regions:77:4'): (_piping_reference('extraction.export_math_regions:77:20'), tuple(range(_piping_reference('extraction.export_math_regions:77:37'), _piping_reference('extraction.export_math_regions:77:42')))), _piping_reference('extraction.export_math_regions:78:4'): (_piping_reference('extraction.export_math_regions:78:21'), tuple(range(_piping_reference('extraction.export_math_regions:78:38'), _piping_reference('extraction.export_math_regions:78:43')))), _piping_reference('extraction.export_math_regions:79:4'): (_piping_reference('extraction.export_math_regions:79:21'), tuple(range(_piping_reference('extraction.export_math_regions:79:38'), _piping_reference('extraction.export_math_regions:79:43')))), _piping_reference('extraction.export_math_regions:80:4'): (_piping_reference('extraction.export_math_regions:80:21'), tuple(range(_piping_reference('extraction.export_math_regions:80:38'), _piping_reference('extraction.export_math_regions:80:43'))))}
REVIEWED_EXPONENTS = {_piping_reference('extraction.export_math_regions:83:4'): ((tuple(range(_piping_reference('extraction.export_math_regions:83:34'), _piping_reference('extraction.export_math_regions:83:40'))), _piping_reference('extraction.export_math_regions:83:48')),), _piping_reference('extraction.export_math_regions:84:4'): ((tuple(range(_piping_reference('extraction.export_math_regions:84:34'), _piping_reference('extraction.export_math_regions:84:39'))), _piping_reference('extraction.export_math_regions:84:46')), (tuple(range(_piping_reference('extraction.export_math_regions:84:65'), _piping_reference('extraction.export_math_regions:84:70'))), _piping_reference('extraction.export_math_regions:84:77'))), _piping_reference('extraction.export_math_regions:85:4'): ((tuple(range(_piping_reference('extraction.export_math_regions:85:34'), _piping_reference('extraction.export_math_regions:85:39'))), _piping_reference('extraction.export_math_regions:85:46')), (tuple(range(_piping_reference('extraction.export_math_regions:85:65'), _piping_reference('extraction.export_math_regions:85:70'))), _piping_reference('extraction.export_math_regions:85:77'))), _piping_reference('extraction.export_math_regions:86:4'): ((tuple(range(_piping_reference('extraction.export_math_regions:86:34'), _piping_reference('extraction.export_math_regions:86:39'))), _piping_reference('extraction.export_math_regions:86:46')), (tuple(range(_piping_reference('extraction.export_math_regions:86:65'), _piping_reference('extraction.export_math_regions:86:70'))), _piping_reference('extraction.export_math_regions:86:77')))}
EQ_NUMBER = '[A-Z]?\\d+[a-z]?'
EQ_LABEL = re.compile(f"{_piping_reference_rc3('rc3:extraction.export_math_regions:57:25:f0')}{EQ_NUMBER}{_piping_reference_rc3('rc3:extraction.export_math_regions:57:48:f2')}")
EQ_CITATION = re.compile(f"{_piping_reference_rc3('rc3:extraction.export_math_regions:59:4:f0')}{EQ_NUMBER}{_piping_reference_rc3('rc3:extraction.export_math_regions:60:32:f2')}{EQ_NUMBER}\\))*)", re.I)

def load(folder, name):
    with (folder / name).open(encoding='utf8') as stream:
        return [json.loads(line) for line in stream]

def collect_lines(folder):
    result = defaultdict(list)
    for filename in ('clause_spans.jsonl', 'supplement_spans.jsonl'):
        for section in load(folder, filename):
            for line in section['lines']:
                result[line['pdf_page']].append((line, section['module']))
    return result

def center(source):
    return (source['top'] + source['bottom']) / _piping_reference_rc3('rc3:extraction.export_math_regions:80:48')

def glyph_mapping(font, text, pdf_glyph_name=None):
    replacement = GLYPH_MAP.get((font.rsplit('+', _piping_reference_rc3('rc3:extraction.export_math_regions:84:50'))[-_piping_reference_rc3('rc3:extraction.export_math_regions:84:54')], text))
    if replacement is None and '+MathematicalPi-' in font:
        match = PDF_GLYPH_MAP.get(pdf_glyph_name)
        if match:
            symbol, page = match
            replacement = (symbol, f'Rendered PDF page {page}, glyph {pdf_glyph_name}')
    if replacement is None:
        return None
    symbol, evidence = replacement
    return {'symbol': symbol, 'evidence': evidence}

def gutter(page):
    return _piping_reference_rc3('rc3:extraction.export_math_regions:97:11') if page % _piping_reference_rc3('rc3:extraction.export_math_regions:97:25') else _piping_reference_rc3('rc3:extraction.export_math_regions:97:32')

def nearby_lines(index, page, column, y0, y1):
    return [(line, module) for line, module in index.get(page, ()) if line['column'] == column and y0 <= (line['bbox'][1] + line['bbox'][_piping_reference_rc3('rc3:extraction.export_math_regions:102:82')]) / _piping_reference_rc3('rc3:extraction.export_math_regions:102:88') <= y1]

def page_regions(db, index, page, encodings):
    chars = [dict(row) for row in db.execute("SELECT ordinal,x0,top,x1,bottom,json_extract(content_json,'$.text') AS text,\n                  json_extract(content_json,'$.fontname') AS font\n           FROM geometry WHERE pdf_page=? AND kind='char' AND top BETWEEN 55 AND 741\n           ORDER BY top,x0", (page,))]
    labels = [dict(row) for row in db.execute("SELECT ordinal,x0,top,x1,bottom,json_extract(content_json,'$.text') AS text\n           FROM geometry WHERE pdf_page=? AND kind='word'", (page,)) if EQ_LABEL.fullmatch(row['text'])]
    split = gutter(page)
    for column, boundary in enumerate(((_piping_reference_rc3('rc3:extraction.export_math_regions:117:40'), split), (split, _piping_reference_rc3('rc3:extraction.export_math_regions:117:59')))):
        x0, x1 = boundary
        lane = [ch for ch in chars if x0 <= ch['x0'] < x1]
        glyphs = [ch for ch in lane if MATH_FONT.search(ch['font'] or '') and ch['text'].strip()]
        for cluster in group(glyphs):
            top = min((ch['top'] for ch in cluster))
            bottom = max((ch['bottom'] for ch in cluster))
            local = [ch for ch in lane if top - _piping_reference_rc3('rc3:extraction.export_math_regions:124:48') <= center(ch) <= bottom + _piping_reference_rc3('rc3:extraction.export_math_regions:124:76')]
            if not local:
                continue
            bbox = [min((ch['x0'] for ch in local)), min((ch['top'] for ch in local)), max((ch['x1'] for ch in local)), max((ch['bottom'] for ch in local))]
            lines = nearby_lines(index, page, column, top - _piping_reference_rc3('rc3:extraction.export_math_regions:129:60'), bottom + _piping_reference_rc3('rc3:extraction.export_math_regions:129:72'))
            edge = (_piping_reference_rc3('rc3:extraction.export_math_regions:131:20') if page % _piping_reference_rc3('rc3:extraction.export_math_regions:131:34') else _piping_reference_rc3('rc3:extraction.export_math_regions:131:41')) + _piping_reference_rc3('rc3:extraction.export_math_regions:131:48') * column
            tagged = [w for w in labels if edge - _piping_reference_rc3('rc3:extraction.export_math_regions:132:50') <= w['x0'] <= edge + _piping_reference_rc3('rc3:extraction.export_math_regions:132:74') and top - _piping_reference_rc3('rc3:extraction.export_math_regions:133:32') <= center(w) <= bottom + _piping_reference_rc3('rc3:extraction.export_math_regions:133:59')]
            yield {'id': f"math:{page}:{column}:{cluster[_piping_reference_rc3('rc3:extraction.export_math_regions:135:54')]['ordinal']}", 'pdf_page': page, 'column': column, 'bbox': bbox, 'clause_candidates': list(dict.fromkeys((line['clause_label'] for line, _ in lines))), 'module_candidates': list(dict.fromkeys((module for _, module in lines))), 'equation_label_candidates': tagged, 'math_glyphs': [{**ch, 'mapping': glyph_mapping(ch['font'], ch['text'], encodings.get((page, ch['font']), {}).get(ch['text']))} for ch in cluster], 'context_char_ordinals': [ch['ordinal'] for ch in local], 'status': 'unreviewed'}

def group(glyphs):
    cluster = []
    previous = None
    for glyph in glyphs:
        if previous is not None and glyph['top'] - previous > _piping_reference_rc3('rc3:extraction.export_math_regions:153:62'):
            yield cluster
            cluster = []
        cluster.append(glyph)
        previous = glyph['top']
    if cluster:
        yield cluster

def equation_candidates(regions):
    labels = {}
    for region in regions:
        for word in region['equation_label_candidates']:
            match = EQ_LABEL.fullmatch(word['text'])
            candidate = labels.setdefault(word['ordinal'], {'pdf_page': region['pdf_page'], 'equation_label': match['label'], 'label_raw': word['text'], 'footnote_marker': match['footnote'], 'column': region['column'], 'label_word_ordinal': word['ordinal'], 'label_bbox': [word[k] for k in ('x0', 'top', 'x1', 'bottom')], 'region_ids': [], 'clause_candidates': [], 'status': 'unreviewed'})
            candidate['region_ids'].append(region['id'])
            for clause in region['clause_candidates']:
                if clause not in candidate['clause_candidates']:
                    candidate['clause_candidates'].append(clause)
    for candidate in labels.values():
        clauses = candidate['clause_candidates']
        candidate['clause_id'] = clauses[0] if len(clauses) == 1 else None
        yield candidate

def fraction_bars(db, page, regions):
    """Locate rules with vertically opposed characters inside an equation region."""
    rules = db.execute("SELECT kind,ordinal,x0,top,x1,bottom FROM geometry\n           WHERE pdf_page=? AND kind IN ('line','rect') AND bottom-top <= 1.5 AND x1-x0 >= 5\n           ORDER BY top,x0,ordinal", (page,)).fetchall()
    chars = db.execute("SELECT ordinal,x0,top,x1,bottom,json_extract(content_json,'$.text') AS text\n           FROM geometry WHERE pdf_page=? AND kind='char' ORDER BY top,x0,ordinal", (page,)).fetchall()
    for region in regions:
        x0, top, x1, bottom = region['bbox']
        local = [ch for ch in chars if top - _piping_reference_rc3('rc3:extraction.export_math_regions:199:45') <= center(ch) <= bottom + _piping_reference_rc3('rc3:extraction.export_math_regions:199:74') and ch['text'].strip()]
        for rule in rules:
            y = center(rule)
            if not (top <= y <= bottom and x0 - 1 <= rule['x0'] < rule['x1'] <= x1 + 1):
                continue
            sides = [[], []]
            for ch in local:
                if not rule['x0'] <= (ch['x0'] + ch['x1']) / _piping_reference_rc3('rc3:extraction.export_math_regions:206:61') <= rule['x1']:
                    continue
                delta = center(ch) - y
                if _piping_reference_rc3('rc3:extraction.export_math_regions:209:19') <= abs(delta) <= _piping_reference_rc3('rc3:extraction.export_math_regions:209:38'):
                    sides[delta > 0].append(ch['ordinal'])
            if all(sides):
                yield {'region_id': region['id'], 'geometry_kind': rule['kind'], 'geometry_ordinal': rule['ordinal'], 'bbox': [rule[k] for k in ('x0', 'top', 'x1', 'bottom')], 'above_char_ordinals': sides[_piping_reference_rc3('rc3:extraction.export_math_regions:216:49')], 'below_char_ordinals': sides[_piping_reference_rc3('rc3:extraction.export_math_regions:216:82')], 'status': 'unreviewed'}

def font_encodings(source):
    encodings = {}
    for page_number, page in enumerate(PdfReader(source).pages, 1):
        fonts = page['/Resources'].get('/Font')
        for ref in fonts.get_object().values() if fonts else ():
            font = ref.get_object()
            name = str(font.get('/BaseFont', '')).lstrip('/')
            if not MATH_FONT.search(name):
                continue
            encoding = font.get('/Encoding')
            if encoding is None or not hasattr(encoding.get_object(), 'get'):
                continue
            names = {}
            code = 0
            for item in encoding.get_object().get('/Differences', ()):
                if isinstance(item, int):
                    code = item
                else:
                    names[f'(cid:{code})'] = str(item).lstrip('/')
                    code += 1
            key = (page_number, name)
            if key in encodings and encodings[key] != names:
                raise ValueError(f'Conflicting encodings for {name} on page {page_number}')
            encodings[key] = names
    return encodings

def export(folder, source=None):
    index = collect_lines(folder)
    uri = (folder / 'staging.sqlite').resolve().as_uri() + '?mode=ro'
    counts = Counter()
    by_label = defaultdict(list)
    glyph_index = {}
    encodings = {}
    if source:
        with closing(sqlite3.connect(uri, uri=True)) as db:
            expected_hash, = db.execute('SELECT sha256 FROM document').fetchone()
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected_hash:
            raise ValueError('Source PDF does not match the extraction snapshot')
        encodings = font_encodings(source)
    with closing(sqlite3.connect(uri, uri=True)) as db, (folder / 'math_regions.jsonl').open('w', encoding='utf8', newline='\n') as output, (folder / 'equation_candidates.jsonl').open('w', encoding='utf8', newline='\n') as equations:
        db.row_factory = sqlite3.Row
        for page in range(1, _piping_reference_rc3('rc3:extraction.export_math_regions:267:29')):
            regions = list(page_regions(db, index, page, encodings))
            for region in regions:
                output.write(json.dumps(region, ensure_ascii=False) + '\n')
                counts[page] += 1
                for glyph in region['math_glyphs']:
                    glyph_name = encodings.get((page, glyph['font']), {}).get(glyph['text'])
                    key = (glyph['font'], glyph['text'], glyph_name or '', (glyph['mapping'] or {}).get('symbol', ''))
                    entry = glyph_index.setdefault(key, {'font': key[_piping_reference_rc3('rc3:extraction.export_math_regions:277:36')], 'raw_text': key[_piping_reference_rc3('rc3:extraction.export_math_regions:277:56')], 'mapping': glyph['mapping'], 'pdf_glyph_name': glyph_name, 'status': 'mapped' if glyph['mapping'] else 'unmapped_cid' if key[_piping_reference_rc3('rc3:extraction.export_math_regions:280:57')].startswith(_piping_reference_rc3('rc3:extraction.export_math_regions:280:71')) else 'extracted_symbol', 'occurrences': []})
                    entry['occurrences'].append({'pdf_page': page, 'region_id': region['id'], 'char_ordinal': glyph['ordinal'], 'bbox': [glyph[k] for k in ('x0', 'top', 'x1', 'bottom')]})
            page_equations = list(equation_candidates(regions))
            numbered_regions = {rid for candidate in page_equations for rid in candidate['region_ids']}
            bars_by_region = defaultdict(list)
            if numbered_regions:
                for bar in fraction_bars(db, page, [r for r in regions if r['id'] in numbered_regions]):
                    bars_by_region[bar['region_id']].append(bar)
            for candidate in page_equations:
                if page == _piping_reference_rc3('rc3:extraction.export_math_regions:295:27') and candidate['equation_label'] in {'B17a', 'B17b'}:
                    start = _piping_reference('extraction.export_math_regions:328:28')[candidate['equation_label']]
                    region_id, = candidate['region_ids']
                    candidate['reviewed_radicals'] = [{'region_id': region_id, 'symbol_char_ordinal': start, 'radicand_char_ordinals': list(range(start + _piping_reference_rc3('rc3:extraction.export_math_regions:301:69'), start + _piping_reference_rc3('rc3:extraction.export_math_regions:301:80'))), 'absolute_values': [{'delimiter_char_ordinals': [start + _piping_reference_rc3('rc3:extraction.export_math_regions:303:64'), start + _piping_reference_rc3('rc3:extraction.export_math_regions:303:75')], 'operand_char_ordinals': [start + _piping_reference_rc3('rc3:extraction.export_math_regions:304:62'), start + _piping_reference_rc3('rc3:extraction.export_math_regions:304:73')]}], 'subscripts': [{'base_char_ordinal': start + offset, 'subscript_char_ordinal': start + offset + _piping_reference_rc3('rc3:extraction.export_math_regions:308:72')} for offset in _piping_reference('extraction.export_math_regions:341:42')], 'exponents': [{'base_char_ordinals': list(range(start + _piping_reference_rc3('rc3:extraction.export_math_regions:312:70'), start + _piping_reference_rc3('rc3:extraction.export_math_regions:312:81'))), 'exponent_char_ordinal': start + _piping_reference_rc3('rc3:extraction.export_math_regions:313:62')}, {'base_char_ordinals': [start + _piping_reference_rc3('rc3:extraction.export_math_regions:314:60'), start + _piping_reference_rc3('rc3:extraction.export_math_regions:314:72')], 'exponent_char_ordinal': start + _piping_reference_rc3('rc3:extraction.export_math_regions:315:62')}]}]
                unique_bars = {}
                for rid in candidate['region_ids']:
                    for bar in bars_by_region[rid]:
                        identity = (bar['geometry_kind'], bar['geometry_ordinal'])
                        merged = unique_bars.setdefault(identity, {**bar, 'region_ids': []})
                        merged['region_ids'].append(rid)
                candidate['fraction_bar_candidates'] = list(unique_bars.values())
                for bar in candidate['fraction_bar_candidates']:
                    key = (page, candidate['equation_label'], bar['geometry_ordinal'])
                    if key == _piping_reference('extraction.export_math_regions:359:30') and bar['geometry_kind'] == 'line':
                        bar['status'] = 'radical_overbar'
                        radicand = list(range(_piping_reference_rc3('rc3:extraction.export_math_regions:329:46'), _piping_reference_rc3('rc3:extraction.export_math_regions:329:52')))
                        if set(radicand) == set(bar['below_char_ordinals']):
                            candidate['reviewed_radicals'] = [{'region_id': bar['region_id'], 'overbar_geometry_ordinal': bar['geometry_ordinal'], 'symbol_char_ordinal': _piping_reference_rc3('rc3:extraction.export_math_regions:334:55'), 'radicand_char_ordinals': radicand, 'subscripts': _piping_reference('extraction.export_math_regions:368:46'), 'exponents': _piping_reference('extraction.export_math_regions:372:45')}]
                        continue
                    reviewed = REVIEWED_FRACTIONS.get(key)
                    if reviewed and bar['geometry_kind'] == 'line':
                        numerator, denominator, subscripts = reviewed
                        if set(numerator) == set(bar['above_char_ordinals']) and set(denominator) == set(bar['below_char_ordinals']):
                            bar['status'] = 'layout_reviewed'
                            bar['reviewed_layout'] = {'numerator_char_ordinals': numerator, 'denominator_char_ordinals': denominator, 'subscripts': [{'base_char_ordinal': base, 'subscript_char_ordinal': subscript} for base, subscript in subscripts]}
                            if key in REVIEWED_RADICALS:
                                radical, radicand = REVIEWED_RADICALS[key]
                                bar['reviewed_layout']['radicals'] = [{'symbol_char_ordinal': radical, 'radicand_char_ordinals': radicand}]
                            if key in REVIEWED_EXPONENTS:
                                bar['reviewed_layout']['exponents'] = [{'base_char_ordinals': base, 'exponent_char_ordinal': exponent} for base, exponent in REVIEWED_EXPONENTS[key]]
                            if key == _piping_reference('extraction.export_math_regions:402:38'):
                                bar['reviewed_layout']['enclosed_by_radical'] = True
                equations.write(json.dumps(candidate, ensure_ascii=False) + '\n')
                by_label[candidate['equation_label'].lower()].append(candidate)
    with (folder / 'math_glyph_index.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for _, entry in sorted(glyph_index.items()):
            entry['occurrence_count'] = len(entry['occurrences'])
            output.write(json.dumps(entry, ensure_ascii=False) + '\n')
    with (folder / 'equation_references.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for page, lines in sorted(index.items()):
            for i, (line, _) in enumerate(lines):
                text = line['search_text']
                following = lines[i + 1][0] if i + 1 < len(lines) else None
                if following and following['column'] == line['column'] and (following['clause_label'] == line['clause_label']) and (0 <= following['bbox'][1] - line['bbox'][_piping_reference_rc3('rc3:extraction.export_math_regions:379:69')] <= _piping_reference_rc3('rc3:extraction.export_math_regions:379:75')):
                    text += ' ' + following['search_text']
                for match in EQ_CITATION.finditer(text):
                    if match.start() >= len(line['search_text']):
                        break
                    for number in EQ_LABEL.finditer(match['numbers']):
                        label = number['label']
                        candidates = by_label[label.lower()]
                        source = [line]
                        if match.start('numbers') + number.end() > len(line['search_text']):
                            source.append(following)
                        family = line['clause_label'] == 'E-6' and label == _piping_reference_rc3('rc3:extraction.export_math_regions:390:77') and (_piping_reference_rc3('rc3:extraction.export_math_regions:391:38') in text) and (not candidates)
                        if family:
                            candidates = [r for member in ('3a', '3b', '3c', '3d', '3e') for r in by_label[member] if r['clause_id'].startswith(_piping_reference_rc3('rc3:extraction.export_math_regions:394:97'))]
                        output.write(json.dumps({'pdf_page': page, 'clause_id': line['clause_label'], 'equation_label': label, 'citation_text': match[_piping_reference_rc3('rc3:extraction.export_math_regions:397:76')], 'source_bbox': line['bbox'], 'source_word_ordinals': line['word_ordinals'], 'source_lines': [{'bbox': item['bbox'], 'word_ordinals': item['word_ordinals']} for item in source], 'status': 'equation_family_candidate' if family and candidates else 'candidate_match' if len(candidates) == _piping_reference_rc3('rc3:extraction.export_math_regions:402:84') else 'ambiguous' if candidates else 'unresolved', 'targets': [{k: r[k] for k in _piping_reference('extraction.export_math_regions:442:58')} for r in candidates]}, ensure_ascii=False) + '\n')
    print(f'{sum(counts.values())} regions on {len(counts)} pages')
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--source', type=Path, help='PDF used to build this snapshot')
    args = parser.parse_args()
    export(args.folder, args.source)
