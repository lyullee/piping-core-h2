"""Normalize IX stress-table temperature cells from source-linked row candidates."""
from b3112._reference_data import reference_literal as _piping_reference_rc3
from b3112._reference_data import reference_literal as _piping_reference
import argparse
import json
import re
from collections import Counter
from fractions import Fraction
from pathlib import Path
CARBON_LEFT = _piping_reference('extraction.export_ix_stress_cells:9:14')
CARBON_RIGHT = _piping_reference('extraction.export_ix_stress_cells:10:15')
ALUMINUM = _piping_reference('extraction.export_ix_stress_cells:12:11')
AXES = {**{n: CARBON_LEFT if n % _piping_reference('extraction.export_ix_stress_cells:15:29') == _piping_reference('extraction.export_ix_stress_cells:15:34') else CARBON_RIGHT for n in range(_piping_reference('extraction.export_ix_stress_cells:15:69'), _piping_reference('extraction.export_ix_stress_cells:15:74'))}, _piping_reference('extraction.export_ix_stress_cells:16:4'): (tuple(range(_piping_reference('extraction.export_ix_stress_cells:16:22'), _piping_reference('extraction.export_ix_stress_cells:16:27'), _piping_reference('extraction.export_ix_stress_cells:16:32'))), _piping_reference('extraction.export_ix_stress_cells:17:10')), _piping_reference('extraction.export_ix_stress_cells:18:4'): _piping_reference('extraction.export_ix_stress_cells:18:9'), _piping_reference('extraction.export_ix_stress_cells:20:4'): _piping_reference('extraction.export_ix_stress_cells:20:9'), _piping_reference('extraction.export_ix_stress_cells:22:4'): ALUMINUM, _piping_reference('extraction.export_ix_stress_cells:23:4'): (ALUMINUM[_piping_reference('extraction.export_ix_stress_cells:23:19')], tuple((x + _piping_reference('extraction.export_ix_stress_cells:23:33') for x in ALUMINUM[_piping_reference('extraction.export_ix_stress_cells:23:56')]))), _piping_reference('extraction.export_ix_stress_cells:24:4'): ALUMINUM, _piping_reference('extraction.export_ix_stress_cells:25:4'): (ALUMINUM[_piping_reference('extraction.export_ix_stress_cells:25:19')], tuple((x + _piping_reference('extraction.export_ix_stress_cells:25:33') for x in ALUMINUM[_piping_reference('extraction.export_ix_stress_cells:25:58')]))), **{n: _piping_reference('extraction.export_ix_stress_cells:26:10') for n in _piping_reference('extraction.export_ix_stress_cells:27:16')}, **{n: _piping_reference('extraction.export_ix_stress_cells:28:10') for n in _piping_reference('extraction.export_ix_stress_cells:29:77')}}
CELL = re.compile(_piping_reference('extraction.export_ix_stress_cells:31:18'))
MARK = re.compile(_piping_reference('extraction.export_ix_stress_cells:32:18'))
GRADE_COLUMNS = {**dict.fromkeys(range(_piping_reference('extraction.export_ix_stress_cells:34:26'), _piping_reference('extraction.export_ix_stress_cells:34:31'), _piping_reference('extraction.export_ix_stress_cells:34:36')), _piping_reference('extraction.export_ix_stress_cells:34:40')), _piping_reference('extraction.export_ix_stress_cells:35:4'): _piping_reference('extraction.export_ix_stress_cells:35:9'), _piping_reference('extraction.export_ix_stress_cells:35:21'): _piping_reference('extraction.export_ix_stress_cells:35:26'), _piping_reference('extraction.export_ix_stress_cells:36:4'): _piping_reference('extraction.export_ix_stress_cells:36:9'), _piping_reference('extraction.export_ix_stress_cells:36:20'): _piping_reference('extraction.export_ix_stress_cells:36:25'), _piping_reference('extraction.export_ix_stress_cells:36:37'): _piping_reference('extraction.export_ix_stress_cells:36:42'), _piping_reference('extraction.export_ix_stress_cells:36:53'): _piping_reference('extraction.export_ix_stress_cells:36:58'), _piping_reference('extraction.export_ix_stress_cells:37:4'): _piping_reference('extraction.export_ix_stress_cells:37:9'), _piping_reference('extraction.export_ix_stress_cells:37:21'): _piping_reference('extraction.export_ix_stress_cells:37:26'), _piping_reference('extraction.export_ix_stress_cells:37:38'): _piping_reference('extraction.export_ix_stress_cells:37:43')}
IX1A_TEMPER_AND_SIZE_COLUMNS = _piping_reference('extraction.export_ix_stress_cells:39:31')

def cells_for(side, glyphs_by_page):
    page = side['pdf_page']
    if page not in AXES:
        return []
    temperatures, centers = AXES[page]
    groups = [[] for _ in temperatures]
    max_offset = min((b - a for a, b in zip(centers, centers[1:]))) / _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:45:68')
    for word in side['words']:
        center = (word['x0'] + word['x1']) / _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:47:45')
        index = min(range(len(centers)), key=lambda i: abs(center - centers[i]))
        if abs(center - centers[index]) < max_offset:
            groups[index].append(word)
    result = []
    for temp, words in zip(temperatures, groups, strict=True):
        primary = [w for w in words if not MARK.fullmatch(w['text'])]
        match = CELL.fullmatch(primary[0]['text']) if len(primary) == 1 else None
        marks = [mark for word in words for mark in MARK.findall(word['text'])]
        double_bars = []
        for word in words:
            if _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:58:15') not in word['text']:
                continue
            for glyph in glyphs_by_page.get(page, ()):
                x0, top, x1, bottom = glyph['bbox']
                if word['x0'] - _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:62:33') <= x0 <= x1 <= word['x1'] + _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:62:65') and word['top'] - _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:63:42') <= top <= bottom <= word['bottom'] + _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:63:83'):
                    double_bars.append({**glyph, 'word_ordinal': word['ordinal'], 'position': 'before_value' if word['text'].startswith(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:66:79')) else 'after_value'})
        token = match['value'] if match else None
        result.append({'pdf_page': page, 'temperature_f': temp, 'temperature_relation': 'up_to_from_minimum' if temp == _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:72:68') else 'at', 'value_ksi': token if token and token != '...' else None, 'status': 'unresolved' if token is None else 'marked_candidate' if marks else 'printed_ellipsis' if token == '...' else 'numeric_candidate', 'printed_token': token, 'marks': marks, 'source_words': words, 'double_bar_evidence': double_bars})
    return result

def verify_axes(folder):
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        checked = set()
        for line in stream:
            fragment = json.loads(line)
            page = fragment['pdf_page']
            if page not in AXES or fragment['table_label'] not in {'IX-1A', 'IX-4'}:
                continue
            temperatures, centers = AXES[page]
            for row in fragment['rows']:
                words = {w['text']: (w['x0'] + w['x1']) / _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:92:58') for w in row}
                if all((any((abs(words.get(token, -_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:93:49')) - center) < _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:93:67') for token in (f'{temp:,}', str(temp), 'to100' if temp == _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:94:63') else ''))) for temp, center in zip(temperatures, centers, strict=True))):
                    checked.add(page)
                    break
    if checked != set(AXES):
        raise ValueError(f'Temperature headers need review on pages {sorted(set(AXES) - checked)}')
IX_MINIMUM_COLUMN_X = _piping_reference('extraction.export_ix_stress_cells:108:22')

def ix_minimum_cell(side):
    page = side['pdf_page']
    tolerance = _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:107:16') if page in _piping_reference('extraction.export_ix_stress_cells:117:29') else 1
    words = [word for word in side['words'] if abs(word['x0'] - IX_MINIMUM_COLUMN_X[page]) < tolerance]
    if len(words) != 1:
        return None
    word, = words
    token = word['text'].replace('−', '-').strip('|').removeprefix(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:112:69'))
    temperature = int(token) if re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:113:45'), token) else None
    curve = token if token in {'A', 'B', 'C', 'D'} else None
    return {'pdf_page': page, 'source_word': word, 'minimum_temperature_f': temperature, 'curve': curve}

def export(folder):
    verify_axes(folder)
    strength_headers = {}
    product_heading_pages = {}
    bolting_words = {}
    with (folder / 'tables_by_label.jsonl').open(encoding='utf8') as stream:
        for fragment in map(json.loads, stream):
            page = fragment['pdf_page']
            if fragment['table_label'] == 'IX-1A' and page in IX1A_PRODUCT_HEADING_PAGES:
                product_heading_pages[page] = [word for line in fragment['rows'] for word in line]
            if fragment['table_label'] == 'IX-4' and fragment['pdf_page'] in _piping_reference('extraction.export_ix_stress_cells:138:77'):
                bolting_words[fragment['pdf_page']] = [word for line in fragment['rows'] for word in line]
            if fragment['table_label'] in {'IX-1A', 'IX-4'}:
                strength_headers[fragment['pdf_page']] = [word for row in fragment['rows'] for word in row if word['top'] < _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:133:37') and word['text'] in {_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:133:62'), _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:133:73')}]
    glyphs_by_page = {}
    with (folder / 'math_glyph_index.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            glyph = json.loads(line)
            if glyph['pdf_glyph_name'] == 'H20648':
                for occurrence in glyph['occurrences']:
                    glyphs_by_page.setdefault(occurrence['pdf_page'], []).append(occurrence)
    counts = Counter()
    with (folder / 'ix_stress_rows.jsonl').open(encoding='utf8') as stream, (folder / 'ix_stress_cells.jsonl').open('w', encoding='utf8', newline='\n') as output:
        for line in stream:
            block = json.loads(line)
            for i, row in enumerate(block['rows'], 1):
                sides = [side for side in (row['left'], row['right']) if side]
                cells = [cell for side in sides for cell in cells_for(side, glyphs_by_page)]
                minimum_temperature_bars = []
                for side in sides:
                    page = side['pdf_page']
                    marker_x = _piping_reference('extraction.export_ix_stress_cells:164:31').get(page)
                    if marker_x is None:
                        continue
                    for j, word in enumerate(side['words']):
                        if _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:158:27') not in word['text']:
                            continue
                        for glyph in glyphs_by_page.get(page, ()):
                            x0, top, x1, bottom = glyph['bbox']
                            if abs(x0 - marker_x) < _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:162:53') and word['x0'] - _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:163:53') <= x0 <= x1 <= word['x1'] + _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:163:85') and (word['top'] - _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:164:54') <= top <= bottom <= word['bottom'] + _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:164:95')):
                                token = word['text'].removeprefix(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:165:66'))
                                value_word = word
                                if not token:
                                    value_word = side['words'][j + 1]
                                    token = value_word['text']
                                normalized = token.replace('−', '-')
                                numeric = re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:171:55'), normalized)
                                minimum_temperature_bars.append({**glyph, 'word_ordinal': word['ordinal'], 'position': 'before_minimum_temperature', 'interpretation_source_page': _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:175:66') if page == _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:175:81') else _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:175:90'), 'minimum_temperature_raw': token, 'minimum_temperature_word_ordinal': value_word['ordinal'], 'minimum_temperature_f': int(normalized) if numeric else None, 'curve_reference': {'curve': token, 'figure_id': 'GR-2.1.2-1', 'clause_id': 'GR-2.1.2(b)(2)'} if page == _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:182:49') and token in {'A', 'B', 'C', 'D'} else None})
                counts.update((cell['status'] for cell in cells))
                result = {'table_label': block['table_label'], 'pdf_pages': block['pdf_pages'], 'row_in_block': i, 'row_match_status': row['status'], 'spec_token': row['spec_token'], 'source_anchors': [side['anchor'] for side in sides], 'review_status': 'unreviewed', 'cells': cells, 'minimum_temperature_bar_evidence': minimum_temperature_bars}
                if block['table_label'] in {'IX-1A', 'IX-4'} and row['left']:
                    result['minimum_temperature_cell'] = ix_minimum_cell(row['left'])
                if block['table_label'] in {'IX-1A', 'IX-4'} and row['left']:
                    side = row['left']
                    result['strength_cells'] = strength_cells(side['words'], strength_headers[side['pdf_page']])
                    low, high = GRADE_COLUMNS[side['pdf_page']]
                    words = [word for word in side['words'] if low <= word['x0'] < high]
                    result['grade_cell'] = {'printed_grade': ' '.join((word['text'] for word in words)) or None, 'source_words': words}
                    if block['table_label'] == 'IX-1A' and side['pdf_page'] in IX1A_TEMPER_AND_SIZE_COLUMNS:
                        for field, x in zip(('temper', 'size'), IX1A_TEMPER_AND_SIZE_COLUMNS[side['pdf_page']], strict=True):
                            words = [word for word in side['words'] if abs(word['x0'] - x) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:206:94')]
                            result[f'{field}_cell'] = {f'printed_{field}': ' '.join((word['text'] for word in words)) or None, 'source_words': words}
                    if side['pdf_page'] in product_heading_pages:
                        headings = product_heading_pages[side['pdf_page']]
                        result['product_group'] = ix1a_product_group(side, headings)
                        result['material_family'] = ix_material_family(side, headings)
                    if block['table_label'] == 'IX-4':
                        result['material_family'] = ix_material_family(side, bolting_words[side['pdf_page']])
                        result['diameter_cell'] = ix4_diameter_cell(side, bolting_words[side['pdf_page']])
                        if side['pdf_page'] == _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:220:47'):
                            words = [word for word in side['words'] if _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:221:71') <= word['x0'] < _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:221:91')]
                            result['temper_cell'] = {'printed_temper': ' '.join((word['text'] for word in words)) or None, 'source_words': words}
                output.write(json.dumps(result, ensure_ascii=False) + '\n')
    print(dict(counts))
IX1A_PRODUCT_HEADING_PAGES = {*range(_piping_reference('extraction.export_ix_stress_cells:240:37'), _piping_reference('extraction.export_ix_stress_cells:240:42'), _piping_reference('extraction.export_ix_stress_cells:240:47')), _piping_reference('extraction.export_ix_stress_cells:240:51'), _piping_reference('extraction.export_ix_stress_cells:240:56'), _piping_reference('extraction.export_ix_stress_cells:240:61')}

def ix_material_family(side, page_words):
    headings = _piping_reference('extraction.export_ix_stress_cells:244:15')
    x = _piping_reference('extraction.export_ix_stress_cells:250:8').get(side['pdf_page'], _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:235:91'))
    candidates = [(word, family) for word in page_words if abs(word['x0'] - x) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:237:44') and word['top'] < side['anchor']['top'] for prefix, family in headings.items() if word['text'].startswith(prefix)]
    if not candidates:
        return None
    word, family = max(candidates, key=lambda item: item[0]['top'])
    return {'family': family, 'pdf_page': side['pdf_page'], 'source_heading': word}

def ix1a_product_group(side, page_words):
    headings = _piping_reference('extraction.export_ix_stress_cells:261:15')
    x = _piping_reference('extraction.export_ix_stress_cells:268:8').get(side['pdf_page'], _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:247:91'))
    candidates = [(word, group) for word in page_words if abs(word['x0'] - x) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:249:44') and word['top'] < side['anchor']['top'] for prefix, group in headings.items() if word['text'].startswith(prefix)]
    if not candidates:
        return None
    word, group = max(candidates, key=lambda item: (item[_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:253:57')]['top'], item[_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:253:73')].startswith(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:253:87'))))
    return {'group': group, 'pdf_page': side['pdf_page'], 'source_heading': word}

def ix4_diameter_cell(side, page_words):
    """Preserve the positioned diameter entry and any split fraction fragments."""
    low, high = _piping_reference('extraction.export_ix_stress_cells:280:16') if side['pdf_page'] < _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:259:100') else _piping_reference('extraction.export_ix_stress_cells:280:58')
    primary = [word for word in side['words'] if low <= word['x0'] < high]
    fragments = []
    for word in primary:
        if '⁄' not in word['text']:
            continue
        fragments.extend((item for item in page_words if word['x0'] < item['x0'] <= word['x1'] + 1 and _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:267:29') < item['top'] - word['top'] <= _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:267:65') and re.fullmatch('[1-9],?', item['text'])))
    tokens = [word['text'] for word in primary]
    printed = ''.join(tokens)
    bounds = {}
    status = 'unresolved'
    if not printed or printed == '...':
        status = 'not_tabulated'
    elif 'hex.' in printed:
        status = 'requires_product_geometry'
        if [word['text'] for word in fragments] == [_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:277:52')]:
            if printed == '21⁄≤hex.≤4':
                bounds['hex_size_condition'] = _piping_reference('extraction.export_ix_stress_cells:300:47')
            elif printed == 'Allexcepthex.>21⁄':
                bounds['excluded_hex_size_condition'] = {'lower_exclusive_in': _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:281:79')}
    elif printed.count('⁄') == len(fragments):
        denominators = iter(sorted(fragments, key=lambda word: word['x0']))
        parts = re.findall(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:284:27'), printed)
        if parts and ''.join((op + value for op, value in parts)) == printed.replace(',', ''):
            for op, value in parts:
                if value.endswith('⁄'):
                    digits = value[:-1]
                    denominator = int(next(denominators)['text'].rstrip(','))
                    limit = int(digits[:-1] or 0) + Fraction(int(digits[-_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:290:73')]), denominator)
                else:
                    limit = Fraction(value)
                key = _piping_reference('extraction.export_ix_stress_cells:314:22')[op]
                bounds[key] = str(limit)
            status = 'resolved'
    return {'unit': 'in', 'printed_tokens': tokens, 'status': status, **bounds, 'source_words': primary, 'fraction_fragment_words': fragments}

def strength_cells(words, headers):
    """Locate the two printed strength cells by the corresponding header centers."""
    strengths = {}
    for label in ('Tensile', 'Yield'):
        matched_headers = [word for word in headers if word['text'] == label]
        cells = []
        if len(matched_headers) == 1:
            header, = matched_headers
            x = (header['x0'] + header['x1']) / _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:308:48')
            cells = [word for word in words if abs((word['x0'] + word['x1']) / _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:309:79') - x) <= _piping_reference_rc3('rc3:extraction.export_ix_stress_cells:309:89') and re.fullmatch(_piping_reference_rc3('rc3:extraction.export_ix_stress_cells:310:38'), word['text'])]
        token = cells[0]['text'] if len(cells) == 1 else None
        strengths[label.lower()] = {'value_ksi': token if token not in (None, '...') else None, 'status': 'not_tabulated' if token == '...' else 'resolved' if token is not None else 'unresolved', 'source_header_words': matched_headers, 'source_words': cells}
    return strengths
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    export(parser.parse_args().folder)
